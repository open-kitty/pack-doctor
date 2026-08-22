from __future__ import annotations

from pathlib import Path

from pack_doctor.declare import declare_provenance
from pack_doctor.hashing import sha256_of_bytes, sha256_of_file
from pack_doctor.sidecar_io import read_sidecar, sidecar_path

from tests.conftest import write_artifact


def test_sidecar_round_trip(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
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
    expected = sidecar_path(pack, "directives", "SAMPLE_DIRECTIVE")
    assert written == expected
    sidecar = read_sidecar(written)
    assert sidecar.schema_version == "1"
    assert sidecar.artifact.kind == "directive"
    assert sidecar.artifact.id == "SAMPLE_DIRECTIVE"
    assert sidecar.artifact.path == "directives/sample.directive.yaml"
    assert sidecar.artifact_content_hash == sha256_of_file(
        pack / "directives" / "sample.directive.yaml"
    )
    assert len(sidecar.sources) == 1
    assert sidecar.sources[0].path == str(source.resolve())
    assert sidecar.sources[0].content_sha256 == sha256_of_file(source)
    assert sidecar.sources[0].declared_at == "2026-08-22T00:00:00Z"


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
    declare_provenance(
        pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[first]
    )
    written = declare_provenance(
        pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[second]
    )
    sidecar = read_sidecar(written)
    assert sidecar.sources[0].path == str(second.resolve())
