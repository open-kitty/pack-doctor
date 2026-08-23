"""Discover doctrine pack artifacts.

Mirrors ``specify_cli.doctrine.builtin_manifest.enumerate_constituents``,
not ``pack_validator._artifact_schema_registry``. Copied from
``doctrine.artifact_kinds`` ``_PLURALS`` / ``_PATTERNS`` /
``_HAS_BUILT_IN_CONTENT_DIR`` (the 9 content-dir kinds). Do not import
spec-kitty internals.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from pack_doctor.kinds import (
    CONTENT_KINDS,
    KIND_GLOB,
    KIND_PLURAL,
    id_field_for,
    normalize_kind,
)
from pack_doctor.models import DiscoveredArtifact
from pack_doctor.sidecar_io import PROVENANCE_DIRNAME

__all__ = [
    "CONTENT_KINDS",
    "KIND_PLURAL",
    "MissingArtifactIdError",
    "discover_artifacts",
    "find_artifact",
    "id_field_for",
    "load_artifact_mapping",
    "normalize_kind",
]


class MissingArtifactIdError(ValueError):
    """Artifact YAML has no resolvable id — fail closed, no silent drop."""


def _read_artifact_id(path: Path, *, id_key: str) -> str:
    yaml = YAML(typ="safe")
    try:
        data = yaml.load(path.read_text(encoding="utf-8"))
    except YAMLError as exc:
        raise ValueError(f"artifact file {path} is not valid YAML: {exc}") from exc
    artifact_id = "" if not isinstance(data, dict) else str(data.get(id_key, "")).strip()
    if not artifact_id:
        raise MissingArtifactIdError(
            f"artifact file {path} is missing its {id_key!r} id field; "
            "cannot enumerate it as a pack constituent (fail-closed, no silent drop)"
        )
    return artifact_id


def load_artifact_mapping(path: Path) -> dict[str, Any]:
    yaml = YAML(typ="safe")
    try:
        data = yaml.load(path.read_text(encoding="utf-8"))
    except YAMLError as exc:
        raise ValueError(f"artifact file {path} is not valid YAML: {exc}") from exc
    return data if isinstance(data, dict) else {}


def _enumerate_kind(pack_root: Path, kind: str) -> list[DiscoveredArtifact]:
    kind_dir = pack_root / KIND_PLURAL[kind]
    if not kind_dir.is_dir():
        return []
    id_key = id_field_for(kind)
    found: list[DiscoveredArtifact] = []
    for path in kind_dir.rglob(KIND_GLOB[kind]):
        if not path.is_file():
            continue
        # Lynn scanner bug: .provenance/ must never be ingested as pack content.
        if PROVENANCE_DIRNAME in path.parts:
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
    matches = [item for item in _enumerate_kind(pack_root, kind) if item.id == artifact_id]
    if not matches:
        raise KeyError(f"no {kind} artifact with id {artifact_id!r} under {pack_root}")
    if len(matches) > 1:
        paths = ", ".join(item.path for item in matches)
        raise ValueError(f"duplicate {kind} id {artifact_id!r}: {paths}")
    return matches[0]
