from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import write_artifact
from typer.testing import CliRunner

from pack_doctor.cli import app
from pack_doctor.declare import declare_provenance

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


def test_check_exit_0_on_undeclared_pack(tmp_path: Path) -> None:
    pack, _ = _pack(tmp_path)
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
    assert len(payload) == 1
    entry = payload[0]
    assert entry["kind"] == "directive"
    assert entry["id"] == "SAMPLE_DIRECTIVE"
    assert entry["path"] == "directives/sample.directive.yaml"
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
    assert json.loads(checked.stdout)[0]["state"] == "fresh"


def test_check_invalid_yaml_sidecar_exits_2(tmp_path: Path) -> None:
    pack, _ = _pack(tmp_path)
    sidecar_dir = pack / "provenance" / "directives"
    sidecar_dir.mkdir(parents=True)
    (sidecar_dir / "SAMPLE_DIRECTIVE.provenance.yaml").write_text(
        "artifact: [\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["check", str(pack)])
    assert result.exit_code == 2
    assert "not valid YAML" in result.stderr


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
    states = {entry["id"]: entry["state"] for entry in json.loads(checked.stdout)}
    assert states["NESTED_TACTIC"] == "fresh"
    assert states["spec-kitty-core"] == "fresh"
