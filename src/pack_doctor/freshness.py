"""Per-artifact freshness: SHA-256 compare, no auto-repair.

Two-layer classification: provenance_status first, then hash freshness on declared
artifacts that carry a Pack Doctor overlay.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Literal

from pack_doctor.hashing import sha256_of_file
from pack_doctor.models import (
    DERIVATION_KEYS,
    ArtifactFreshness,
    DiscoveredArtifact,
    FreshnessState,
    PackFreshnessSummary,
    ProvenanceSidecar,
    ProvenanceStatus,
)
from pack_doctor.pack_reader import discover_artifacts, load_artifact_mapping
from pack_doctor.sidecar_io import (
    build_canonical_index,
    build_legacy_index,
    resolve_sidecar_for_artifact,
    resolve_source_path,
)


def claims_derivation(mapping: dict[str, Any]) -> bool:
    for key in DERIVATION_KEYS:
        if key not in mapping:
            continue
        value = mapping[key]
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        if isinstance(value, (list, dict)) and not value:
            continue
        return True
    return False


def _source_status(
    pack_root: Path, stored_path: str, recorded_hash: str
) -> tuple[Literal["ok", "missing", "stale"], str | None]:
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
    artifact_file = pack_root / artifact.path
    if not artifact_file.is_file():
        return ArtifactFreshness(
            kind=artifact.kind,
            id=artifact.id,
            path=artifact.path,
            provenance_status=ProvenanceStatus.DECLARED,
            state=FreshnessState.SIDECAR_ORPHANED,
            reasons=("artifact file no longer resolves",),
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
                path=artifact.path,
                provenance_status=ProvenanceStatus.DECLARED,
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
        provenance_status=ProvenanceStatus.DECLARED,
        state=state,
        reasons=tuple(reasons),
    )


def _classify_artifact(
    pack_root: Path,
    artifact: DiscoveredArtifact,
    *,
    canonical_index: dict[tuple[Path, str], ProvenanceSidecar],
    legacy_index: dict[tuple[str, str], ProvenanceSidecar],
    malformed_by_dir: dict[Path, list[Path]],
    malformed_legacy: dict[tuple[str, str], Path],
) -> tuple[ArtifactFreshness, bool]:
    artifact_file = Path(artifact.absolute_path)
    resolved = resolve_sidecar_for_artifact(
        pack_root,
        artifact_file.parent,
        artifact.kind,
        artifact.id,
        canonical_index,
        legacy_index,
        malformed_by_dir,
        malformed_legacy,
    )
    legacy_flag = resolved.legacy_used

    if resolved.malformed:
        return (
            ArtifactFreshness(
                kind=artifact.kind,
                id=artifact.id,
                path=artifact.path,
                provenance_status=ProvenanceStatus.DECLARED,
                state=FreshnessState.SIDECAR_INVALID,
                reasons=("sidecar file unreadable",),
            ),
            legacy_flag,
        )

    if resolved.sidecar is not None:
        if not resolved.sidecar.has_hash_overlay:
            return (
                ArtifactFreshness(
                    kind=artifact.kind,
                    id=artifact.id,
                    path=artifact.path,
                    provenance_status=ProvenanceStatus.DECLARED,
                    state=FreshnessState.POINTER_ONLY,
                    reasons=("sidecar has no pack_doctor hash overlay",),
                ),
                legacy_flag,
            )
        return classify_declared(pack_root, artifact, resolved.sidecar), legacy_flag

    mapping = load_artifact_mapping(artifact_file)
    if claims_derivation(mapping):
        return (
            ArtifactFreshness(
                kind=artifact.kind,
                id=artifact.id,
                path=artifact.path,
                provenance_status=ProvenanceStatus.UNDECLARED,
                state=FreshnessState.UNDECLARED,
                reasons=("body claims derivation but no sidecar",),
            ),
            legacy_flag,
        )

    return (
        ArtifactFreshness(
            kind=artifact.kind,
            id=artifact.id,
            path=artifact.path,
            provenance_status=ProvenanceStatus.AUTHORED,
            state=FreshnessState.AUTHORED,
            reasons=(),
        ),
        legacy_flag,
    )


def compute_pack_freshness(pack_root: Path) -> PackFreshnessSummary:
    """Stable API: classify every artifact and aggregate freshness outcomes."""
    pack_root = pack_root.resolve()
    artifacts = discover_artifacts(pack_root)
    canonical_index, malformed_by_dir = build_canonical_index(pack_root)
    legacy_index, malformed_legacy = build_legacy_index(pack_root)

    results: list[ArtifactFreshness] = []
    seen_canonical: set[tuple[Path, str]] = set()
    seen_legacy: set[tuple[str, str]] = set()
    legacy_used = False

    for artifact in sorted(artifacts, key=lambda item: (item.kind, item.id)):
        artifact_dir = Path(artifact.absolute_path).parent.resolve()
        seen_canonical.add((artifact_dir, artifact.id))
        seen_legacy.add((artifact.kind, artifact.id))

        freshness, used_legacy = _classify_artifact(
            pack_root,
            artifact,
            canonical_index=canonical_index,
            legacy_index=legacy_index,
            malformed_by_dir=malformed_by_dir,
            malformed_legacy=malformed_legacy,
        )
        results.append(freshness)
        if used_legacy:
            legacy_used = True

    for canonical_key, _sidecar in sorted(canonical_index.items()):
        if canonical_key in seen_canonical:
            continue
        artifact_dir, artifact_id = canonical_key
        rel_path = _relative_artifact_path(pack_root, artifact_dir, artifact_id)
        results.append(
            ArtifactFreshness(
                kind="",
                id=artifact_id,
                path=rel_path,
                provenance_status=ProvenanceStatus.DECLARED,
                state=FreshnessState.SIDECAR_ORPHANED,
                reasons=("sidecar has no matching artifact",),
            )
        )

    for legacy_key, sidecar in sorted(legacy_index.items()):
        if legacy_key in seen_legacy:
            continue
        artifact_path = sidecar.legacy_artifact.path if sidecar.legacy_artifact else ""
        results.append(
            ArtifactFreshness(
                kind=legacy_key[0],
                id=sidecar.artifact_id,
                path=artifact_path,
                provenance_status=ProvenanceStatus.DECLARED,
                state=FreshnessState.SIDECAR_ORPHANED,
                reasons=("sidecar has no matching artifact",),
            )
        )

    counts = Counter(item.state.value for item in results)
    for state in FreshnessState:
        counts.setdefault(state.value, 0)

    return PackFreshnessSummary(
        pack_root=str(pack_root),
        artifact_count=len(artifacts),
        counts=dict(counts),
        artifacts=results,
        legacy_used=legacy_used,
    )


def _relative_artifact_path(pack_root: Path, artifact_dir: Path, artifact_id: str) -> str:
    try:
        rel_dir = artifact_dir.relative_to(pack_root)
    except ValueError:
        return str(artifact_dir / artifact_id)
    return f"{rel_dir.as_posix()}/<orphan:{artifact_id}>"


__all__ = ["claims_derivation", "classify_declared", "compute_pack_freshness"]
