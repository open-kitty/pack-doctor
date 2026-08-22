from __future__ import annotations

from pathlib import Path

from tests.conftest import write_artifact

from pack_doctor.declare import declare_provenance
from pack_doctor.freshness import compute_pack_freshness
from pack_doctor.models import FreshnessState
from pack_doctor.sidecar_io import sidecar_path


def _mini_pack(tmp_path: Path) -> tuple[Path, Path, Path]:
    pack = tmp_path / "pack"
    artifact = write_artifact(
        pack,
        kind_plural="directives",
        filename="sample.directive.yaml",
        body="id: SAMPLE_DIRECTIVE\ntext: hello\n",
    )
    source = tmp_path / "upstream.md"
    source.write_text("# runbook\n", encoding="utf-8", newline="\n")
    return pack, artifact, source


def _state(pack: Path, artifact_id: str = "SAMPLE_DIRECTIVE") -> FreshnessState:
    summary = compute_pack_freshness(pack)
    match = next(item for item in summary.artifacts if item.id == artifact_id)
    return match.state


def test_undeclared(tmp_path: Path) -> None:
    pack, _, _ = _mini_pack(tmp_path)
    assert _state(pack) == FreshnessState.UNDECLARED
    assert compute_pack_freshness(pack).has_failures() is False


def test_fresh(tmp_path: Path) -> None:
    pack, _, source = _mini_pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    assert _state(pack) == FreshnessState.FRESH


def test_stale_source(tmp_path: Path) -> None:
    pack, _, source = _mini_pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    source.write_text("# runbook mutated\n", encoding="utf-8")
    assert _state(pack) == FreshnessState.STALE_SOURCE
    assert compute_pack_freshness(pack).has_failures() is True


def test_missing_source(tmp_path: Path) -> None:
    pack, _, source = _mini_pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    source.unlink()
    assert _state(pack) == FreshnessState.MISSING_SOURCE


def test_unknown_source(tmp_path: Path) -> None:
    pack, _, source = _mini_pack(tmp_path)
    other = tmp_path / "other.md"
    other.write_text("second\n", encoding="utf-8")
    declare_provenance(
        pack,
        kind="directive",
        artifact_id="SAMPLE_DIRECTIVE",
        sources=[source, other],
    )
    source.write_text("drifted\n", encoding="utf-8")
    other.unlink()
    assert _state(pack) == FreshnessState.UNKNOWN_SOURCE


def test_artifact_drifted(tmp_path: Path) -> None:
    pack, artifact, source = _mini_pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    artifact.write_text("id: SAMPLE_DIRECTIVE\ntext: mutated\n", encoding="utf-8")
    assert _state(pack) == FreshnessState.ARTIFACT_DRIFTED


def test_sidecar_orphaned_after_rename(tmp_path: Path) -> None:
    pack, artifact, source = _mini_pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    artifact.unlink()
    summary = compute_pack_freshness(pack)
    orphan = next(
        item for item in summary.artifacts if item.state == FreshnessState.SIDECAR_ORPHANED
    )
    assert orphan.id == "SAMPLE_DIRECTIVE"
    assert summary.has_failures() is True


def test_mismatched_sidecar_id_classifies_undeclared_and_orphan(tmp_path: Path) -> None:
    pack, _, source = _mini_pack(tmp_path)
    mismatched = sidecar_path(pack, "directive", "SAMPLE_DIRECTIVE")
    mismatched.parent.mkdir(parents=True, exist_ok=True)
    mismatched.write_text(
        "\n".join(
            [
                "schema_version: '1'",
                "artifact:",
                "  kind: directive",
                "  id: OTHER_ID",
                "  path: directives/sample.directive.yaml",
                "artifact_content_hash: deadbeef",
                "sources:",
                "  - path: upstream.md",
                "    content_sha256: deadbeef",
                "    declared_at: '2026-08-22T00:00:00Z'",
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    summary = compute_pack_freshness(pack)
    states = {item.id: item.state for item in summary.artifacts}
    assert states["SAMPLE_DIRECTIVE"] == FreshnessState.UNDECLARED
    assert states["OTHER_ID"] == FreshnessState.SIDECAR_ORPHANED
