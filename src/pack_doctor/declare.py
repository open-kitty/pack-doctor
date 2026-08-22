"""Write a provenance sidecar for one artifact."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from pack_doctor.hashing import sha256_of_file
from pack_doctor.models import ArtifactRef, ProvenanceSidecar, SourceRef
from pack_doctor.pack_reader import KIND_PLURAL, find_artifact, normalize_kind
from pack_doctor.sidecar_io import store_source_path, write_sidecar


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def declare_provenance(
    pack_root: Path,
    *,
    kind: str,
    artifact_id: str,
    sources: list[Path],
    declared_at: str | None = None,
) -> Path:
    if not sources:
        raise ValueError("declare requires at least one --source")
    kind = normalize_kind(kind)
    pack_root = pack_root.resolve()
    artifact = find_artifact(pack_root, kind=kind, artifact_id=artifact_id)
    stamp = declared_at or utc_now()
    source_refs: list[SourceRef] = []
    for source in sources:
        resolved = source.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"source file not found: {source}")
        source_refs.append(
            SourceRef(
                path=store_source_path(pack_root, resolved),
                content_sha256=sha256_of_file(resolved),
                declared_at=stamp,
            )
        )
    sidecar = ProvenanceSidecar(
        schema_version="1",
        artifact=ArtifactRef(kind=kind, id=artifact.id, path=artifact.path),
        artifact_content_hash=sha256_of_file(Path(artifact.absolute_path)),
        sources=tuple(source_refs),
    )
    return write_sidecar(pack_root, sidecar, kind_plural=KIND_PLURAL[kind])
