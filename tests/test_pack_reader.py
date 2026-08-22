from __future__ import annotations

from pathlib import Path

import pytest
from tests.conftest import write_artifact

from pack_doctor.pack_reader import MissingArtifactIdError, discover_artifacts


def test_internal_pack_has_two_artifacts_without_manifest(internal_pack: Path) -> None:
    assert not (internal_pack / "pack-manifest.yaml").is_file()
    found = discover_artifacts(internal_pack)
    assert len(found) == 2
    kinds = sorted(item.kind for item in found)
    assert kinds == ["glossary_pack", "procedure"]


def test_rglob_finds_nested_tactic(tmp_path: Path) -> None:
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
        kind_plural="directives",
        filename="top.directive.yaml",
        body="id: TOP_DIRECTIVE\n",
    )
    found = {item.id: item for item in discover_artifacts(pack)}
    assert found["NESTED_TACTIC"].path == "tactics/security/nested.tactic.yaml"
    assert found["TOP_DIRECTIVE"].kind == "directive"


def test_agent_profile_id_uses_profile_id(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="agent_profiles",
        filename="annie.agent.yaml",
        body="profile-id: analyst-annie\nname: Annie\n",
    )
    found = discover_artifacts(pack)
    assert found == [
        found[0],
    ]
    assert found[0].kind == "agent_profile"
    assert found[0].id == "analyst-annie"


def test_missing_id_fails_closed(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="broken.directive.yaml",
        body="text: no id here\n",
    )
    with pytest.raises(MissingArtifactIdError, match="no silent drop"):
        discover_artifacts(pack)


def test_invalid_yaml_artifact_fails_closed(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="broken.directive.yaml",
        body="id: [unclosed\n",
    )
    with pytest.raises(ValueError, match="not valid YAML"):
        discover_artifacts(pack)


def test_missing_kind_directory_is_empty(tmp_path: Path) -> None:
    pack = tmp_path / "empty"
    pack.mkdir()
    assert discover_artifacts(pack) == []
