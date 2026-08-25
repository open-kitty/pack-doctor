from __future__ import annotations

from pathlib import Path

import pytest
from tests.conftest import write_artifact

from pack_doctor.freshness import claims_derivation
from pack_doctor.pack_reader import (
    MissingArtifactIdError,
    discover_artifacts,
    load_artifact_mapping,
)


def test_internal_pack_has_three_artifacts_without_manifest(internal_pack: Path) -> None:
    assert not (internal_pack / "pack-manifest.yaml").is_file()
    found = discover_artifacts(internal_pack)
    assert len(found) == 3
    kinds = sorted(item.kind for item in found)
    assert kinds == ["directive", "glossary_pack", "procedure"]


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


def test_provenance_trap_not_discovered(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="glossary_packs",
        filename="core.glossary-pack.yaml",
        body="id: spec-kitty-core\n",
    )
    trap = pack / "glossary_packs" / ".provenance" / "trap.glossary-pack.yaml"
    trap.parent.mkdir(parents=True, exist_ok=True)
    trap.write_text("id: TRAP_GLOSSARY\n", encoding="utf-8", newline="\n")
    found = discover_artifacts(pack)
    assert len(found) == 1
    assert found[0].id == "spec-kitty-core"
    assert all(".provenance" not in item.path for item in found)


def test_provenance_skip_negative_control(tmp_path: Path) -> None:
    """Fails if the .provenance guard in pack_reader.discover_artifacts is removed."""
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="glossary_packs",
        filename="core.glossary-pack.yaml",
        body="id: spec-kitty-core\n",
    )
    trap = pack / "glossary_packs" / ".provenance" / "trap.glossary-pack.yaml"
    trap.parent.mkdir(parents=True, exist_ok=True)
    trap.write_text("id: TRAP_GLOSSARY\n", encoding="utf-8", newline="\n")
    found = discover_artifacts(pack)
    ids = {item.id for item in found}
    paths = {item.path for item in found}
    assert ids == {"spec-kitty-core"}
    assert "TRAP_GLOSSARY" not in ids
    assert not any(".provenance" in path for path in paths)


def test_nested_provenance_under_tactics_not_discovered(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="tactics",
        filename="nested.tactic.yaml",
        body="id: NESTED_TACTIC\n",
        nested="security",
    )
    trap = pack / "tactics" / "security" / ".provenance" / "trap.tactic.yaml"
    trap.parent.mkdir(parents=True, exist_ok=True)
    trap.write_text("id: TRAP_TACTIC\n", encoding="utf-8", newline="\n")
    found = discover_artifacts(pack)
    assert len(found) == 1
    assert found[0].id == "NESTED_TACTIC"


def test_claims_derivation_mapping() -> None:
    assert claims_derivation({"derived_from": "upstream.md"}) is True
    assert claims_derivation({"derived_from": ""}) is False
    assert claims_derivation({"derived_from": []}) is False
    assert claims_derivation({"text": "hello"}) is False


def test_comment_only_body_not_derivation(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    artifact = write_artifact(
        pack,
        kind_plural="glossary_packs",
        filename="core.glossary-pack.yaml",
        body="# GENERATED (migrated) from upstream\nid: spec-kitty-core\n",
    )
    mapping = load_artifact_mapping(artifact)
    assert claims_derivation(mapping) is False
