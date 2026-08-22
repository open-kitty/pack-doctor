"""Dataclasses for provenance sidecars and freshness reports."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class FreshnessState(StrEnum):
    UNDECLARED = "undeclared"
    SIDECAR_ORPHANED = "sidecar_orphaned"
    UNKNOWN_SOURCE = "unknown_source"
    MISSING_SOURCE = "missing_source"
    STALE_SOURCE = "stale_source"
    ARTIFACT_DRIFTED = "artifact_drifted"
    FRESH = "fresh"


FAILING_STATES = frozenset(
    {
        FreshnessState.SIDECAR_ORPHANED,
        FreshnessState.UNKNOWN_SOURCE,
        FreshnessState.MISSING_SOURCE,
        FreshnessState.STALE_SOURCE,
        FreshnessState.ARTIFACT_DRIFTED,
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
class ProvenanceSidecar:
    schema_version: str
    artifact: ArtifactRef
    artifact_content_hash: str
    sources: tuple[SourceRef, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "artifact": asdict(self.artifact),
            "artifact_content_hash": self.artifact_content_hash,
            "sources": [asdict(source) for source in self.sources],
        }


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
    state: FreshnessState
    reasons: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "id": self.id,
            "path": self.path,
            "state": self.state.value,
            "reasons": list(self.reasons),
        }


@dataclass
class PackFreshnessSummary:
    pack_root: str
    artifact_count: int
    counts: dict[str, int] = field(default_factory=dict)
    artifacts: list[ArtifactFreshness] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "pack_root": self.pack_root,
            "artifact_count": self.artifact_count,
            "counts": dict(self.counts),
            "artifacts": [item.as_dict() for item in self.artifacts],
        }

    def has_failures(self) -> bool:
        return any(item.state in FAILING_STATES for item in self.artifacts)
