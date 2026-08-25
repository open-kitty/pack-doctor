from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import write_artifact
from typer.testing import CliRunner

from pack_doctor.cli import LEGACY_WARNING, app
from pack_doctor.declare import declare_provenance
from pack_doctor.sidecar_io import legacy_sidecar_path, sidecar_path

runner = CliRunner()


def _pack(tmp_path: Path) -> tuple[Path, Path]:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    source = tmp_path / "upstream.md"
    source.write_text("# runbook\n", encoding="utf-8", newline="\n")
    return pack, source


def test_check_exit_0_on_authored_pack(tmp_path: Path) -> None:
    pack, _ = _pack(tmp_path)
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 0


def test_check_exit_1_on_undeclared_derivation(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="derived.directive.yaml",
        body="id: DERIVED\nderived_from: upstream.md\ntext: hello\n",
    )
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 1


def test_check_exit_0_on_pointer_only(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    artifact = write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    sidecar = sidecar_path(artifact, "SAMPLE_DIRECTIVE")
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(
        "artifact_id: SAMPLE_DIRECTIVE\nsource: retrospective\n",
        encoding="utf-8",
        newline="\n",
    )
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 0


def test_check_exit_1_after_source_mutation(tmp_path: Path) -> None:
    pack, source = _pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    source.write_text("mutated\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 1


def test_check_json_parses(tmp_path: Path) -> None:
    pack, source = _pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    result = runner.invoke(app, ["check", str(pack), "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["schema_version"] == "1"
    assert len(payload["artifacts"]) == 1
    entry = payload["artifacts"][0]
    assert entry["kind"] == "directive"
    assert entry["id"] == "SAMPLE_DIRECTIVE"
    assert entry["path"] == "directives/sample.directive.yaml"
    assert entry["provenance_status"] == "declared"
    assert entry["state"] == "fresh"
    assert "reasons" in entry


def test_declare_then_fresh(tmp_path: Path) -> None:
    pack, source = _pack(tmp_path)
    declared = runner.invoke(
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
    assert declared.exit_code == 0
    checked = runner.invoke(app, ["check", str(pack), "--json"])
    payload = json.loads(checked.stdout)
    assert payload["schema_version"] == "1"
    assert payload["artifacts"][0]["state"] == "fresh"


def test_check_invalid_attributed_sidecar_exits_1(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    artifact = write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    sidecar = sidecar_path(artifact, "SAMPLE_DIRECTIVE")
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text("artifact: [\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 1
    assert "sidecar_invalid" in result.stdout or "sidecar file unreadable" in result.stdout


def test_check_invalid_yaml_artifact_exits_2(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="broken.directive.yaml",
        body="id: [unclosed\n",
    )
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 2
    assert "not valid YAML" in result.stderr


def test_legacy_sidecar_warning_and_exit_0_when_fresh(tmp_path: Path) -> None:
    from pack_doctor.hashing import sha256_of_file

    pack, source = _pack(tmp_path)
    artifact_path = pack / "directives" / "sample.directive.yaml"
    legacy = legacy_sidecar_path(pack, "directive", "SAMPLE_DIRECTIVE")
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_text(
        "\n".join(
            [
                "schema_version: '1'",
                "artifact:",
                "  kind: directive",
                "  id: SAMPLE_DIRECTIVE",
                "  path: directives/sample.directive.yaml",
                f"artifact_content_hash: {sha256_of_file(artifact_path)}",
                "sources:",
                f"  - path: {source.resolve()}",
                f"    content_sha256: {sha256_of_file(source)}",
                "    declared_at: '2026-08-22T00:00:00Z'",
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 0
    assert LEGACY_WARNING in result.stderr


def test_nested_tactic_and_glossary_declare(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="tactics",
        filename="nested.tactic.yaml",
        body="id: NESTED_TACTIC\n",
        nested="security",
    )
    write_artifact(
        pack,
        kind_plural="glossary_packs",
        filename="core.glossary-pack.yaml",
        body="id: spec-kitty-core\n",
    )
    source = tmp_path / "upstream.md"
    source.write_text("src\n", encoding="utf-8")
    for kind, artifact_id in (("tactic", "NESTED_TACTIC"), ("glossary_pack", "spec-kitty-core")):
        result = runner.invoke(
            app,
            ["declare", str(pack), "--kind", kind, "--id", artifact_id, "--source", str(source)],
        )
        assert result.exit_code == 0, result.stdout + result.stderr
    checked = runner.invoke(app, ["check", str(pack), "--json"])
    payload = json.loads(checked.stdout)
    states = {entry["id"]: entry["state"] for entry in payload["artifacts"]}
    assert payload["ok"] is True
    assert states["NESTED_TACTIC"] == "fresh"
    assert states["spec-kitty-core"] == "fresh"
