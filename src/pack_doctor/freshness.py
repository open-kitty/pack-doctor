"""Per-artifact freshness: SHA-256 compare, no auto-repair.

State order is first-match, matching the Pack Doctor v1 spec.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from pack_doctor.hashing import sha256_of_file
from pack_doctor.models import (
    ArtifactFreshness,
    DiscoveredArtifact,
    FreshnessState,
    PackFreshnessSummary,
    ProvenanceSidecar,
)
from pack_doctor.pack_reader import KIND_PLURAL, discover_artifacts
from pack_doctor.sidecar_io import iter_sidecars, resolve_source_path, sidecar_path


def _source_status(pack_root: Path, stored_path: str, recorded_hash: str) -> tuple[str, str | None]:
    """Return ('ok', None), ('missing', reason), or ('stale', reason)."""
    path = resolve_source_path(pack_root, stored_path)
    try:
        current = sha256_of_file(path)
    except OSError:
        return "missing", "source file unreadable"
    if current != recorded_hash:
        return "stale", "source file drifted since last declaration"
    return "ok", None


def classify_declared(
    pack_root: Path,
    artifact: DiscoveredArtifact,
    sidecar: ProvenanceSidecar,
) -> ArtifactFreshness:
    artifact_file = pack_root / sidecar.artifact.path
    if not artifact_file.is_file():
        return ArtifactFreshness(
            kind=artifact.kind,
            id=artifact.id,
            path=sidecar.artifact.path,
            state=FreshnessState.SIDECAR_ORPHANED,
            reasons=("sidecar artifact.path no longer resolves",),
        )

    missing: list[str] = []
    stale: list[str] = []
    reasons: list[str] = []
    for source in sidecar.sources:
        status, reason = _source_status(pack_root, source.path, source.content_sha256)
        if status == "missing":
            missing.append(source.path)
            if reason:
                reasons.append(f"{source.path}: {reason}")
        elif status == "stale":
            stale.append(source.path)
            if reason:
                reasons.append(f"{source.path}: {reason}")

    if missing and stale:
        state = FreshnessState.UNKNOWN_SOURCE
    elif missing:
        state = FreshnessState.MISSING_SOURCE
    elif stale:
        state = FreshnessState.STALE_SOURCE
    else:
        try:
            current_artifact = sha256_of_file(artifact_file)
        except OSError:
            return ArtifactFreshness(
                kind=artifact.kind,
                id=artifact.id,
                path=sidecar.artifact.path,
                state=FreshnessState.SIDECAR_ORPHANED,
                reasons=("artifact file unreadable",),
            )
        if current_artifact != sidecar.artifact_content_hash:
            state = FreshnessState.ARTIFACT_DRIFTED
            reasons.append("artifact drifted since last declaration")
        else:
            state = FreshnessState.FRESH

    return ArtifactFreshness(
        kind=artifact.kind,
        id=artifact.id,
        path=artifact.path,
        state=state,
        reasons=tuple(reasons),
    )


def compute_pack_freshness(pack_root: Path) -> PackFreshnessSummary:
    pack_root = pack_root.resolve()
    artifacts = discover_artifacts(pack_root)
    sidecars = {(sidecar.artifact.kind, sidecar.artifact.id): sidecar for _, sidecar in iter_sidecars(pack_root)}
    results: list[ArtifactFreshness] = []
    seen: set[tuple[str, str]] = set()

    for artifact in sorted(artifacts, key=lambda item: (item.kind, item.id)):
        key = (artifact.kind, artifact.id)
        seen.add(key)
        sidecar = sidecars.get(key)
        if sidecar is None:
            expected = sidecar_path(pack_root, KIND_PLURAL[artifact.kind], artifact.id)
            if not expected.is_file():
                results.append(
                    ArtifactFreshness(
                        kind=artifact.kind,
                        id=artifact.id,
                        path=artifact.path,
                        state=FreshnessState.UNDECLARED,
                        reasons=("no provenance sidecar",),
                    )
                )
                continue
        results.append(classify_declared(pack_root, artifact, sidecar))

    for key, sidecar in sorted(sidecars.items()):
        if key in seen:
            continue
        results.append(
            ArtifactFreshness(
                kind=sidecar.artifact.kind,
                id=sidecar.artifact.id,
                path=sidecar.artifact.path,
                state=FreshnessState.SIDECAR_ORPHANED,
                reasons=("sidecar has no matching artifact",),
            )
        )

    counts = Counter(item.state.value for item in results)
    for state in FreshnessState:
        counts.setdefault(state.value, 0)

    return PackFreshnessSummary(
        pack_root=str(pack_root),
        artifact_count=len(results),
        counts=dict(counts),
        artifacts=results,
    )


__all__ = ["classify_declared", "compute_pack_freshness"]
