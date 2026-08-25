"""Read and write canonical ``.provenance/*.yaml`` sidecars."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from pack_doctor.kinds import PLURAL_TO_KIND, plural_for
from pack_doctor.models import (
    ArtifactRef,
    PackDoctorOverlay,
    ProvenanceSidecar,
    SourceRef,
)

SCHEMA_VERSION = "1"
PROVENANCE_DIRNAME = ".provenance"
LEGACY_PROVENANCE_DIRNAME = "provenance"

# Copied from spec-kitty specify_cli/doctrine_synthesizer/provenance.py
_UNSAFE_PATH_COMPONENT_RE = re.compile(r"[^A-Za-z0-9._-]+")


class SidecarError(ValueError):
    """Raised when a sidecar file is missing required fields or is malformed."""


@dataclass(frozen=True)
class ResolvedSidecar:
    sidecar: ProvenanceSidecar | None
    legacy_used: bool = False
    malformed: bool = False


def safe_path_component(value: str) -> str:
    """Return a deterministic, traversal-safe filename stem for an artifact id."""
    cleaned = _UNSAFE_PATH_COMPONENT_RE.sub("_", value).strip("._")
    while ".." in cleaned:
        cleaned = cleaned.replace("..", "__")
    if not cleaned:
        cleaned = "artifact"
    if cleaned != value or len(cleaned) > 128:
        digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]
        cleaned = f"{cleaned[:115]}-{digest}"
    return cleaned


def expected_sidecar_filename(artifact_id: str) -> str:
    return f"{safe_path_component(artifact_id)}.yaml"


def sidecar_path(artifact_file: Path, artifact_id: str) -> Path:
    return artifact_file.parent / PROVENANCE_DIRNAME / expected_sidecar_filename(artifact_id)


def legacy_sidecar_path(pack_root: Path, artifact_kind: str, artifact_id: str) -> Path:
    return (
        pack_root
        / LEGACY_PROVENANCE_DIRNAME
        / plural_for(artifact_kind)
        / f"{artifact_id}.provenance.yaml"
    )


def store_source_path(pack_root: Path, source: Path) -> str:
    """Relative POSIX path when *source* is inside the pack, else absolute."""
    resolved = source.resolve()
    pack = pack_root.resolve()
    try:
        return resolved.relative_to(pack).as_posix()
    except ValueError:
        return str(resolved)


def resolve_source_path(pack_root: Path, stored: str) -> Path:
    path = Path(stored)
    if path.is_absolute():
        return path
    return pack_root / path


def _yaml() -> YAML:
    parser = YAML(typ="safe")
    parser.default_flow_style = False
    return parser


def _parse_sources(raw: list[Any], *, context: str) -> tuple[SourceRef, ...]:
    sources: list[SourceRef] = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise SidecarError(f"{context} has a non-mapping source entry")
        sources.append(
            SourceRef(
                path=str(entry["path"]),
                content_sha256=str(entry["content_sha256"]),
                declared_at=str(entry["declared_at"]),
            )
        )
    return tuple(sources)


def _artifact_id_from_mapping(data: dict[str, Any]) -> str | None:
    raw_id = data.get("artifact_id")
    if isinstance(raw_id, str) and raw_id.strip():
        return raw_id.strip()
    artifact_raw = data.get("artifact")
    if isinstance(artifact_raw, dict):
        legacy_id = artifact_raw.get("id")
        if isinstance(legacy_id, str) and legacy_id.strip():
            return legacy_id.strip()
    return None


def _parse_sidecar_mapping(data: dict[str, Any], *, path: Path) -> ProvenanceSidecar | None:
    artifact_id = _artifact_id_from_mapping(data)
    if artifact_id is None:
        return None

    extra = dict(data)
    pack_doctor_raw = extra.pop("pack_doctor", None)
    extra.pop("artifact_id", None)
    extra.pop("artifact", None)
    extra.pop("artifact_content_hash", None)
    extra.pop("sources", None)

    pack_doctor: PackDoctorOverlay | None = None
    legacy_artifact: ArtifactRef | None = None
    legacy_content_hash: str | None = None
    legacy_sources: tuple[SourceRef, ...] = ()

    if isinstance(pack_doctor_raw, dict):
        sources_raw = pack_doctor_raw.get("sources", [])
        if not isinstance(sources_raw, list):
            raise SidecarError(f"sidecar {path} pack_doctor.sources is not a list")
        pack_doctor = PackDoctorOverlay(
            artifact_content_hash=str(pack_doctor_raw.get("artifact_content_hash", "")),
            sources=_parse_sources(sources_raw, context=f"sidecar {path} pack_doctor"),
        )
    else:
        artifact_raw = data.get("artifact")
        if isinstance(artifact_raw, dict):
            legacy_artifact = ArtifactRef(
                kind=str(artifact_raw["kind"]),
                id=str(artifact_raw["id"]),
                path=str(artifact_raw["path"]),
            )
        if "artifact_content_hash" in data:
            legacy_content_hash = str(data["artifact_content_hash"])
        sources_raw = data.get("sources")
        if isinstance(sources_raw, list) and sources_raw:
            legacy_sources = _parse_sources(sources_raw, context=f"sidecar {path}")

    return ProvenanceSidecar(
        artifact_id=artifact_id,
        extra=extra,
        pack_doctor=pack_doctor,
        legacy_artifact=legacy_artifact,
        legacy_content_hash=legacy_content_hash,
        legacy_sources=legacy_sources,
    )


def load_sidecar_raw(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return _load_mapping(path)


def _load_mapping(path: Path) -> dict[str, Any]:
    try:
        data = _yaml().load(path.read_text(encoding="utf-8"))
    except YAMLError as exc:
        raise SidecarError(f"sidecar {path} is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise SidecarError(f"sidecar {path} is not a YAML mapping")
    return data


def read_sidecar(path: Path) -> ProvenanceSidecar:
    data = _load_mapping(path)
    sidecar = _parse_sidecar_mapping(data, path=path)
    if sidecar is None:
        raise SidecarError(f"sidecar {path} is missing artifact_id")
    return sidecar


def try_read_sidecar(path: Path) -> ProvenanceSidecar | None:
    try:
        data = _load_mapping(path)
    except SidecarError:
        return None
    return _parse_sidecar_mapping(data, path=path)


def write_sidecar(
    path: Path,
    sidecar: ProvenanceSidecar,
    existing: dict[str, Any] | None = None,
) -> Path:
    merged: dict[str, Any] = dict(existing or sidecar.extra)
    merged["artifact_id"] = sidecar.artifact_id
    if sidecar.pack_doctor is not None:
        merged["pack_doctor"] = {
            "artifact_content_hash": sidecar.pack_doctor.artifact_content_hash,
            "sources": [asdict_source(source) for source in sidecar.pack_doctor.sources],
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        _yaml().dump(merged, handle)
    return path


def asdict_source(source: SourceRef) -> dict[str, str]:
    return {
        "path": source.path,
        "content_sha256": source.content_sha256,
        "declared_at": source.declared_at,
    }


def build_canonical_index(
    pack_root: Path,
) -> tuple[dict[tuple[Path, str], ProvenanceSidecar], dict[Path, list[Path]]]:
    parsed: dict[tuple[Path, str], ProvenanceSidecar] = {}
    malformed: dict[Path, list[Path]] = {}

    for prov_dir in sorted(pack_root.rglob(PROVENANCE_DIRNAME)):
        if not prov_dir.is_dir() or prov_dir.name != PROVENANCE_DIRNAME:
            continue
        artifact_dir = prov_dir.parent.resolve()
        for path in sorted(prov_dir.glob("*.yaml")):
            if not path.is_file():
                continue
            try:
                data = _load_mapping(path)
            except SidecarError:
                malformed.setdefault(artifact_dir, []).append(path)
                continue
            try:
                sidecar = _parse_sidecar_mapping(data, path=path)
            except (SidecarError, KeyError):
                malformed.setdefault(artifact_dir, []).append(path)
                continue
            if sidecar is None:
                continue
            parsed[(artifact_dir, sidecar.artifact_id)] = sidecar

    return parsed, malformed


def _legacy_key_from_path(path: Path) -> tuple[str, str] | None:
    plural = path.parent.name
    kind = PLURAL_TO_KIND.get(plural)
    if kind is None:
        return None
    name = path.name
    if not name.endswith(".provenance.yaml"):
        return None
    artifact_id = name[:-len(".provenance.yaml")]
    if not artifact_id:
        return None
    return kind, artifact_id


def build_legacy_index(
    pack_root: Path,
) -> tuple[dict[tuple[str, str], ProvenanceSidecar], dict[tuple[str, str], Path]]:
    root = pack_root / LEGACY_PROVENANCE_DIRNAME
    if not root.is_dir():
        return {}, {}
    found: dict[tuple[str, str], ProvenanceSidecar] = {}
    malformed: dict[tuple[str, str], Path] = {}
    for path in sorted(root.rglob("*.provenance.yaml")):
        if not path.is_file():
            continue
        try:
            sidecar = read_sidecar(path)
        except (SidecarError, KeyError):
            key = _legacy_key_from_path(path)
            if key is not None:
                malformed[key] = path
            continue
        kind = sidecar.legacy_artifact.kind if sidecar.legacy_artifact else ""
        found[(kind, sidecar.artifact_id)] = sidecar
    return found, malformed


def resolve_sidecar_for_artifact(
    pack_root: Path,
    artifact_dir: Path,
    artifact_kind: str,
    artifact_id: str,
    canonical_index: dict[tuple[Path, str], ProvenanceSidecar],
    legacy_index: dict[tuple[str, str], ProvenanceSidecar],
    malformed_by_dir: dict[Path, list[Path]],
    malformed_legacy: dict[tuple[str, str], Path] | None = None,
) -> ResolvedSidecar:
    resolved_dir = artifact_dir.resolve()
    canonical = canonical_index.get((resolved_dir, artifact_id))
    if canonical is not None:
        legacy = legacy_index.get((artifact_kind, artifact_id))
        return ResolvedSidecar(sidecar=canonical, legacy_used=legacy is not None)

    expected_name = expected_sidecar_filename(artifact_id)
    for path in malformed_by_dir.get(resolved_dir, []):
        if path.name == expected_name:
            return ResolvedSidecar(sidecar=None, malformed=True)

    legacy_key = (artifact_kind, artifact_id)
    if malformed_legacy and legacy_key in malformed_legacy:
        return ResolvedSidecar(sidecar=None, malformed=True)

    legacy = legacy_index.get(legacy_key)
    if legacy is not None:
        return ResolvedSidecar(sidecar=legacy, legacy_used=True)
    return ResolvedSidecar(sidecar=None)


def iter_malformed_in_dir(
    artifact_dir: Path, malformed_by_dir: dict[Path, list[Path]]
) -> list[Path]:
    return malformed_by_dir.get(artifact_dir.resolve(), [])


__all__ = [
    "LEGACY_PROVENANCE_DIRNAME",
    "PROVENANCE_DIRNAME",
    "ResolvedSidecar",
    "SidecarError",
    "build_canonical_index",
    "build_legacy_index",
    "expected_sidecar_filename",
    "legacy_sidecar_path",
    "load_sidecar_raw",
    "read_sidecar",
    "resolve_sidecar_for_artifact",
    "resolve_source_path",
    "safe_path_component",
    "sidecar_path",
    "store_source_path",
    "try_read_sidecar",
    "write_sidecar",
]
