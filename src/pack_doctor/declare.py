"""Write a provenance sidecar for one artifact."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pack_doctor.hashing import sha256_of_file
from pack_doctor.models import PackDoctorOverlay, ProvenanceSidecar, SourceRef
from pack_doctor.pack_reader import find_artifact, normalize_kind
from pack_doctor.sidecar_io import (
    load_sidecar_raw,
    sidecar_path,
    store_source_path,
    write_sidecar,
)


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_existing_sidecar_dict(path: Path) -> dict[str, Any] | None:
    return load_sidecar_raw(path)


def declare_provenance(
    pack_root: Path,
    *,
    kind: str,
    artifact_id: str,
    sources: list[Path],
    declared_at: str | None = None,
) -> Path:
    """Stable API: write or refresh a provenance sidecar for one artifact."""
    if not sources:
        raise ValueError("declare requires at least one --source")
    kind = normalize_kind(kind)
    pack_root = pack_root.resolve()
    artifact = find_artifact(pack_root, kind=kind, artifact_id=artifact_id)
    artifact_file = Path(artifact.absolute_path)
    target = sidecar_path(artifact_file, artifact.id)
    existing = _load_existing_sidecar_dict(target)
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
        artifact_id=artifact.id,
        extra=dict(existing) if existing else {},
        pack_doctor=PackDoctorOverlay(
            artifact_content_hash=sha256_of_file(artifact_file),
            sources=tuple(source_refs),
        ),
    )
    return write_sidecar(target, sidecar, existing=existing)
