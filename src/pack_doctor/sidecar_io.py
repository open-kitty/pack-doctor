"""Read and write ``*.provenance.yaml`` sidecars."""

from __future__ import annotations

from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from pack_doctor.kinds import plural_for
from pack_doctor.models import ArtifactRef, ProvenanceSidecar, SourceRef

SCHEMA_VERSION = "1"
PROVENANCE_DIRNAME = "provenance"


class SidecarError(ValueError):
    """Raised when a sidecar file is missing required fields or is malformed."""


def sidecar_path(pack_root: Path, artifact_kind: str, artifact_id: str) -> Path:
    return (
        pack_root
        / PROVENANCE_DIRNAME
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


def write_sidecar(pack_root: Path, sidecar: ProvenanceSidecar) -> Path:
    target = sidecar_path(pack_root, sidecar.artifact.kind, sidecar.artifact.id)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        _yaml().dump(sidecar.as_dict(), handle)
    return target


def read_sidecar(path: Path) -> ProvenanceSidecar:
    try:
        data = _yaml().load(path.read_text(encoding="utf-8"))
    except YAMLError as exc:
        raise SidecarError(f"sidecar {path} is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise SidecarError(f"sidecar {path} is not a YAML mapping")
    artifact_raw = data.get("artifact")
    if not isinstance(artifact_raw, dict):
        raise SidecarError(f"sidecar {path} is missing artifact mapping")
    sources_raw = data.get("sources")
    if not isinstance(sources_raw, list) or not sources_raw:
        raise SidecarError(f"sidecar {path} has no sources")
    sources = []
    for entry in sources_raw:
        if not isinstance(entry, dict):
            raise SidecarError(f"sidecar {path} has a non-mapping source entry")
        sources.append(
            SourceRef(
                path=str(entry["path"]),
                content_sha256=str(entry["content_sha256"]),
                declared_at=str(entry["declared_at"]),
            )
        )
    return ProvenanceSidecar(
        schema_version=str(data.get("schema_version", SCHEMA_VERSION)),
        artifact=ArtifactRef(
            kind=str(artifact_raw["kind"]),
            id=str(artifact_raw["id"]),
            path=str(artifact_raw["path"]),
        ),
        artifact_content_hash=str(data["artifact_content_hash"]),
        sources=tuple(sources),
    )


def iter_sidecars(pack_root: Path) -> list[tuple[Path, ProvenanceSidecar]]:
    root = pack_root / PROVENANCE_DIRNAME
    if not root.is_dir():
        return []
    found: list[tuple[Path, ProvenanceSidecar]] = []
    for path in sorted(root.rglob("*.provenance.yaml")):
        if path.is_file():
            found.append((path, read_sidecar(path)))
    return found
