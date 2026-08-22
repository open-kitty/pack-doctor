"""Discover doctrine pack artifacts.

Mirrors ``specify_cli.doctrine.builtin_manifest.enumerate_constituents``,
not ``pack_validator._artifact_schema_registry``. Copied from
``doctrine.artifact_kinds`` ``_PLURALS`` / ``_PATTERNS`` /
``_HAS_BUILT_IN_CONTENT_DIR`` (the 9 content-dir kinds). Do not import
spec-kitty internals.
"""

from __future__ import annotations

from pathlib import Path

from ruamel.yaml import YAML

from pack_doctor.models import DiscoveredArtifact

# Copied from spec-kitty src/doctrine/artifact_kinds.py — kinds with
# has_built_in_content_dir = True. Graph-only kinds (mission_step_contract,
# template, anti_pattern) are excluded on purpose.
KIND_PLURAL: dict[str, str] = {
    "directive": "directives",
    "tactic": "tactics",
    "styleguide": "styleguides",
    "toolguide": "toolguides",
    "paradigm": "paradigms",
    "procedure": "procedures",
    "agent_profile": "agent_profiles",
    "asset": "assets",
    "glossary_pack": "glossary_packs",
}

KIND_GLOB: dict[str, str] = {
    "directive": "*.directive.yaml",
    "tactic": "*.tactic.yaml",
    "styleguide": "*.styleguide.yaml",
    "toolguide": "*.toolguide.yaml",
    "paradigm": "*.paradigm.yaml",
    "procedure": "*.procedure.yaml",
    "agent_profile": "*.agent.yaml",
    "asset": "*.asset.yaml",
    "glossary_pack": "*.glossary-pack.yaml",
}

KIND_ID_FIELD: dict[str, str] = {
    "agent_profile": "profile-id",
}

CONTENT_KINDS: tuple[str, ...] = tuple(KIND_PLURAL)


class MissingArtifactIdError(ValueError):
    """Artifact YAML has no resolvable id — fail closed, no silent drop."""


def normalize_kind(token: str) -> str:
    normalized = token.strip().lower().replace("-", "_")
    if normalized not in KIND_PLURAL:
        valid = ", ".join(CONTENT_KINDS)
        raise ValueError(f"Unknown artifact kind {token!r}. Valid kinds: {valid}.")
    return normalized


def id_field_for(kind: str) -> str:
    return KIND_ID_FIELD.get(kind, "id")


def _read_artifact_id(path: Path, *, id_key: str) -> str:
    yaml = YAML(typ="safe")
    data = yaml.load(path.read_text(encoding="utf-8"))
    artifact_id = "" if not isinstance(data, dict) else str(data.get(id_key, "")).strip()
    if not artifact_id:
        raise MissingArtifactIdError(
            f"artifact file {path} is missing its {id_key!r} id field; "
            "cannot enumerate it as a pack constituent (fail-closed, no silent drop)"
        )
    return artifact_id


def _enumerate_kind(pack_root: Path, kind: str) -> list[DiscoveredArtifact]:
    kind_dir = pack_root / KIND_PLURAL[kind]
    if not kind_dir.is_dir():
        return []
    id_key = id_field_for(kind)
    found: list[DiscoveredArtifact] = []
    for path in kind_dir.rglob(KIND_GLOB[kind]):
        if not path.is_file():
            continue
        artifact_id = _read_artifact_id(path, id_key=id_key)
        found.append(
            DiscoveredArtifact(
                kind=kind,
                id=artifact_id,
                path=path.relative_to(pack_root).as_posix(),
                absolute_path=str(path.resolve()),
            )
        )
    return found


def discover_artifacts(pack_root: Path) -> list[DiscoveredArtifact]:
    """Return every content-dir artifact under *pack_root* (unsorted)."""
    artifacts: list[DiscoveredArtifact] = []
    for kind in CONTENT_KINDS:
        artifacts.extend(_enumerate_kind(pack_root, kind))
    return artifacts


def find_artifact(pack_root: Path, *, kind: str, artifact_id: str) -> DiscoveredArtifact:
    kind = normalize_kind(kind)
    matches = [
        item
        for item in _enumerate_kind(pack_root, kind)
        if item.id == artifact_id
    ]
    if not matches:
        raise KeyError(f"no {kind} artifact with id {artifact_id!r} under {pack_root}")
    if len(matches) > 1:
        paths = ", ".join(item.path for item in matches)
        raise ValueError(f"duplicate {kind} id {artifact_id!r}: {paths}")
    return matches[0]
