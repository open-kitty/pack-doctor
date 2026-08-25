from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import write_artifact
from typer.testing import CliRunner

from pack_doctor.cli import app
from pack_doctor.freshness import compute_pack_freshness
from pack_doctor.models import FreshnessState
from pack_doctor.sidecar_io import (
    expected_sidecar_filename,
    legacy_sidecar_path,
    sidecar_path,
)

runner = CliRunner()


def _directive_pack(tmp_path: Path) -> tuple[Path, Path]:
    pack = tmp_path / "pack"
    artifact = write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    source = tmp_path / "upstream.md"
    source.write_text("# runbook\n", encoding="utf-8", newline="\n")
    return pack, artifact


def _freshness_for(pack: Path, artifact_id: str) -> FreshnessState:
    summary = compute_pack_freshness(pack)
    match = next(item for item in summary.artifacts if item.id == artifact_id)
    return match.state


def test_malformed_legacy_sidecar_sidecar_invalid_exit_1(tmp_path: Path) -> None:
    pack, artifact = _directive_pack(tmp_path)
    legacy = legacy_sidecar_path(pack, "directive", "SAMPLE_DIRECTIVE")
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_text("artifact: [\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 1
    assert _freshness_for(pack, "SAMPLE_DIRECTIVE") == FreshnessState.SIDECAR_INVALID
    assert "Traceback" not in result.stdout + result.stderr


def _write_canonical_sources_sidecar(
    artifact: Path,
    artifact_id: str,
    sources_yaml: str,
) -> Path:
    path = sidecar_path(artifact, artifact_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = (
        f"artifact_id: {artifact_id}\n"
        "pack_doctor:\n"
        "  artifact_content_hash: abc\n"
        f"  sources:\n{sources_yaml}"
    )
    path.write_text(
        body,
        encoding="utf-8",
        newline="\n",
    )
    return path


def test_canonical_missing_path_sidecar_invalid(tmp_path: Path) -> None:
    pack, artifact = _directive_pack(tmp_path)
    _write_canonical_sources_sidecar(
        artifact,
        "SAMPLE_DIRECTIVE",
        "    - content_sha256: def\n      declared_at: '2026-08-22T00:00:00Z'\n",
    )
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 1
    assert _freshness_for(pack, "SAMPLE_DIRECTIVE") == FreshnessState.SIDECAR_INVALID
    assert "KeyError" not in result.stdout + result.stderr


def test_canonical_missing_content_sha256_sidecar_invalid(tmp_path: Path) -> None:
    pack, artifact = _directive_pack(tmp_path)
    _write_canonical_sources_sidecar(
        artifact,
        "SAMPLE_DIRECTIVE",
        "    - path: upstream.md\n      declared_at: '2026-08-22T00:00:00Z'\n",
    )
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 1
    assert _freshness_for(pack, "SAMPLE_DIRECTIVE") == FreshnessState.SIDECAR_INVALID
    assert "KeyError" not in result.stdout + result.stderr


def test_canonical_missing_declared_at_sidecar_invalid(tmp_path: Path) -> None:
    pack, artifact = _directive_pack(tmp_path)
    _write_canonical_sources_sidecar(
        artifact,
        "SAMPLE_DIRECTIVE",
        "    - path: upstream.md\n      content_sha256: def\n",
    )
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 1
    assert _freshness_for(pack, "SAMPLE_DIRECTIVE") == FreshnessState.SIDECAR_INVALID
    assert "KeyError" not in result.stdout + result.stderr


def test_declare_on_malformed_sidecar_exits_2(tmp_path: Path) -> None:
    pack, artifact = _directive_pack(tmp_path)
    source = tmp_path / "upstream.md"
    sidecar = sidecar_path(artifact, "SAMPLE_DIRECTIVE")
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text("artifact: [\n", encoding="utf-8")
    result = runner.invoke(
        app,
        [
            "declare",
            str(pack),
            "--kind",
            "directive",
            "--id",
            "SAMPLE_DIRECTIVE",
            "--source",
            str(source),
        ],
    )
    assert result.exit_code == 2
    assert result.stderr
    assert "Traceback" not in result.stdout + result.stderr


def test_empty_pack_exits_0(tmp_path: Path) -> None:
    pack = tmp_path / "empty"
    pack.mkdir()
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 0
    summary = compute_pack_freshness(pack)
    assert summary.artifact_count == 0


def test_sidecar_id_mismatch_not_attributed_to_filename_stem(tmp_path: Path) -> None:
    pack, artifact = _directive_pack(tmp_path)
    filename = expected_sidecar_filename("SAMPLE_DIRECTIVE")
    path = artifact.parent / ".provenance" / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "artifact_id: OTHER_DIRECTIVE\npack_doctor:\n"
        "  artifact_content_hash: abc\n  sources: []\n",
        encoding="utf-8",
        newline="\n",
    )
    state = _freshness_for(pack, "SAMPLE_DIRECTIVE")
    assert state == FreshnessState.AUTHORED


def test_sidecar_wrong_directory_not_attributed(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    wrong_dir = pack / "tactics" / ".provenance"
    wrong_dir.mkdir(parents=True, exist_ok=True)
    wrong_dir.joinpath("sample.directive.yaml").write_text(
        "artifact_id: SAMPLE_DIRECTIVE\npack_doctor:\n"
        "  artifact_content_hash: abc\n  sources: []\n",
        encoding="utf-8",
        newline="\n",
    )
    state = _freshness_for(pack, "SAMPLE_DIRECTIVE")
    assert state == FreshnessState.AUTHORED


def test_malformed_legacy_via_json_envelope(tmp_path: Path) -> None:
    pack, _ = _directive_pack(tmp_path)
    legacy = legacy_sidecar_path(pack, "directive", "SAMPLE_DIRECTIVE")
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_text("not: valid: yaml: [\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(pack), "--json"])
    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    assert payload["ok"] is False
    assert payload["schema_version"] == "1"
    artifact = next(item for item in payload["artifacts"] if item["id"] == "SAMPLE_DIRECTIVE")
    assert artifact["state"] == "sidecar_invalid"
