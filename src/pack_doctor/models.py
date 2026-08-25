"""Dataclasses for provenance sidecars and freshness reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ProvenanceStatus(StrEnum):
    """Stable API: three-valued provenance classification for an artifact."""

    AUTHORED = "authored"
    DECLARED = "declared"
    UNDECLARED = "undeclared"


class FreshnessState(StrEnum):
    """Stable API: per-artifact freshness outcome after provenance classification."""

    AUTHORED = "authored"
    UNDECLARED = "undeclared"
    POINTER_ONLY = "pointer_only"
    SIDECAR_INVALID = "sidecar_invalid"
    SIDECAR_ORPHANED = "sidecar_orphaned"
    UNKNOWN_SOURCE = "unknown_source"
    MISSING_SOURCE = "missing_source"
    STALE_SOURCE = "stale_source"
    ARTIFACT_DRIFTED = "artifact_drifted"
    FRESH = "fresh"


DERIVATION_KEYS = frozenset(
    {
        "source_document",
        "source_documents",
        "derived_from",
        "seed",
        "seed_document",
        "upstream",
    }
)

FAILING_STATES = frozenset(
    {
        FreshnessState.UNDECLARED,
        FreshnessState.STALE_SOURCE,
        FreshnessState.MISSING_SOURCE,
        FreshnessState.UNKNOWN_SOURCE,
        FreshnessState.ARTIFACT_DRIFTED,
        FreshnessState.SIDECAR_ORPHANED,
        FreshnessState.SIDECAR_INVALID,
    }
)


@dataclass(frozen=True)
class ArtifactRef:
    kind: str
    id: str
    path: str


@dataclass(frozen=True)
class SourceRef:
    path: str
    content_sha256: str
    declared_at: str


@dataclass(frozen=True)
class PackDoctorOverlay:
    artifact_content_hash: str
    sources: tuple[SourceRef, ...]


@dataclass(frozen=True)
class ProvenanceSidecar:
    artifact_id: str
    extra: dict[str, Any] = field(default_factory=dict)
    pack_doctor: PackDoctorOverlay | None = None
    legacy_artifact: ArtifactRef | None = None
    legacy_content_hash: str | None = None
    legacy_sources: tuple[SourceRef, ...] = ()

    @property
    def has_hash_overlay(self) -> bool:
        if self.pack_doctor is None:
            return bool(self.legacy_content_hash and self.legacy_sources)
        return bool(self.pack_doctor.artifact_content_hash and self.pack_doctor.sources)

    @property
    def artifact_content_hash(self) -> str:
        if self.pack_doctor is not None:
            return self.pack_doctor.artifact_content_hash
        return self.legacy_content_hash or ""

    @property
    def sources(self) -> tuple[SourceRef, ...]:
        if self.pack_doctor is not None:
            return self.pack_doctor.sources
        return self.legacy_sources

    @property
    def artifact(self) -> ArtifactRef | None:
        """Deprecated: legacy v1 single-artifact reference; use artifact id matching instead."""
        return self.legacy_artifact


@dataclass(frozen=True)
class DiscoveredArtifact:
    kind: str
    id: str
    path: str
    absolute_path: str


@dataclass(frozen=True)
class ArtifactFreshness:
    kind: str
    id: str
    path: str
    provenance_status: ProvenanceStatus
    state: FreshnessState
    reasons: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "id": self.id,
            "path": self.path,
            "provenance_status": self.provenance_status.value,
            "state": self.state.value,
            "reasons": list(self.reasons),
        }


@dataclass
class PackFreshnessSummary:
    """Stable API: aggregate freshness report for a doctrine pack."""

    pack_root: str
    artifact_count: int
    counts: dict[str, int] = field(default_factory=dict)
    artifacts: list[ArtifactFreshness] = field(default_factory=list)
    legacy_used: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": not self.has_failures(),
            "schema_version": "1",
            "pack_root": self.pack_root,
            "artifact_count": self.artifact_count,
            "counts": dict(self.counts),
            "artifacts": [item.as_dict() for item in self.artifacts],
            "legacy_used": self.legacy_used,
        }

    def has_failures(self) -> bool:
        return any(item.state in FAILING_STATES for item in self.artifacts)
