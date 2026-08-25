"""Pack Doctor: provenance sidecars and staleness detection for doctrine packs."""

from pack_doctor.declare import declare_provenance
from pack_doctor.freshness import compute_pack_freshness
from pack_doctor.models import (
    ArtifactFreshness,
    FreshnessState,
    PackFreshnessSummary,
    ProvenanceStatus,
)
from pack_doctor.pack_reader import MissingArtifactIdError
from pack_doctor.sidecar_io import SidecarError

__version__ = "0.3.0"

__all__ = [
    "__version__",
    "ArtifactFreshness",
    "compute_pack_freshness",
    "declare_provenance",
    "FreshnessState",
    "MissingArtifactIdError",
    "PackFreshnessSummary",
    "ProvenanceStatus",
    "SidecarError",
]
