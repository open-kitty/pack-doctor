from __future__ import annotations

from pathlib import Path

import pytest
from tests.conftest import write_artifact

from pack_doctor.declare import declare_provenance
from pack_doctor.hashing import sha256_of_bytes, sha256_of_file
from pack_doctor.models import PackDoctorOverlay, ProvenanceSidecar, SourceRef
from pack_doctor.sidecar_io import (
    SidecarError,
    expected_sidecar_filename,
    read_sidecar,
    safe_path_component,
    sidecar_path,
    write_sidecar,
)


def test_sidecar_round_trip(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    artifact = write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    source = tmp_path / "upstream.md"
    source.write_text("# runbook\n", encoding="utf-8", newline="\n")
    written = declare_provenance(
        pack,
        kind="directive",
        artifact_id="SAMPLE_DIRECTIVE",
        sources=[source],
        declared_at="2026-08-22T00:00:00Z",
    )
    expected = sidecar_path(artifact, "SAMPLE_DIRECTIVE")
    assert written == expected
    sidecar = read_sidecar(written)
    assert sidecar.artifact_id == "SAMPLE_DIRECTIVE"
    assert sidecar.pack_doctor is not None
    assert sidecar.pack_doctor.artifact_content_hash == sha256_of_file(artifact)
    assert len(sidecar.pack_doctor.sources) == 1
    assert sidecar.pack_doctor.sources[0].path == str(source.resolve())
    assert sidecar.pack_doctor.sources[0].content_sha256 == sha256_of_file(source)
    assert sidecar.pack_doctor.sources[0].declared_at == "2026-08-22T00:00:00Z"


def test_crlf_and_lf_hash_identically() -> None:
    lf = b"id: SAMPLE\ntext: hello\n"
    crlf = b"id: SAMPLE\r\ntext: hello\r\n"
    cr = b"id: SAMPLE\rtext: hello\r"
    assert sha256_of_bytes(lf) == sha256_of_bytes(crlf) == sha256_of_bytes(cr)


def test_redeclare_overwrites_sidecar(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    first = tmp_path / "a.md"
    first.write_text("one\n", encoding="utf-8")
    second = tmp_path / "b.md"
    second.write_text("two\n", encoding="utf-8")
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[first])
    written = declare_provenance(
        pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[second]
    )
    sidecar = read_sidecar(written)
    assert sidecar.pack_doctor is not None
    assert sidecar.pack_doctor.sources[0].path == str(second.resolve())


def test_in_pack_source_stored_as_relative_posix(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    source_dir = pack / "sources"
    source_dir.mkdir(parents=True)
    source = source_dir / "upstream.md"
    source.write_text("# runbook\n", encoding="utf-8", newline="\n")
    written = declare_provenance(
        pack,
        kind="directive",
        artifact_id="SAMPLE_DIRECTIVE",
        sources=[source],
    )
    sidecar = read_sidecar(written)
    assert sidecar.pack_doctor is not None
    assert sidecar.pack_doctor.sources[0].path == "sources/upstream.md"


def test_read_sidecar_invalid_yaml_raises_sidecar_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.yaml"
    path.write_text("artifact: [\n", encoding="utf-8")
    with pytest.raises(SidecarError, match="not valid YAML"):
        read_sidecar(path)


def test_safe_path_component_colon_id() -> None:
    raw = "urn:spec-kitty:directive:COLON_ID"
    cleaned = safe_path_component(raw)
    assert cleaned != raw
    assert ":" not in cleaned
    assert expected_sidecar_filename(raw) == f"{cleaned}.yaml"


def test_safe_path_component_plain_id() -> None:
    assert safe_path_component("SAMPLE_DIRECTIVE") == "SAMPLE_DIRECTIVE"


def test_merge_preserves_spec_kitty_source(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    artifact = write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    path = sidecar_path(artifact, "SAMPLE_DIRECTIVE")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "artifact_id: SAMPLE_DIRECTIVE\nsource: retrospective\n",
        encoding="utf-8",
        newline="\n",
    )
    source = tmp_path / "upstream.md"
    source.write_text("# runbook\n", encoding="utf-8", newline="\n")
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    text = path.read_text(encoding="utf-8")
    assert "source: retrospective" in text
    assert "pack_doctor:" in text


def test_sidecar_without_artifact_id_not_indexed(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    artifact = write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    orphan = artifact.parent / ".provenance" / "no-id.yaml"
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_text("source: retrospective\n", encoding="utf-8", newline="\n")
    from pack_doctor.sidecar_io import build_canonical_index

    parsed, _ = build_canonical_index(pack)
    assert parsed == {}


def test_write_sidecar_merge(tmp_path: Path) -> None:
    path = tmp_path / "sidecar.yaml"
    existing = {"artifact_id": "X", "source": "retrospective", "schema_version": "1"}
    sidecar = ProvenanceSidecar(
        artifact_id="X",
        pack_doctor=PackDoctorOverlay(
            artifact_content_hash="abc",
            sources=(
                SourceRef(
                    path="upstream.md",
                    content_sha256="def",
                    declared_at="2026-08-22T00:00:00Z",
                ),
            ),
        ),
    )
    write_sidecar(path, sidecar, existing=existing)
    text = path.read_text(encoding="utf-8")
    assert "source: retrospective" in text
    assert "schema_version: '1'" in text or "schema_version: 1" in text
    assert "pack_doctor:" in text
