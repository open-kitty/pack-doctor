from __future__ import annotations

from pathlib import Path

from tests.conftest import write_artifact

from pack_doctor.declare import declare_provenance
from pack_doctor.freshness import compute_pack_freshness
from pack_doctor.models import FAILING_STATES, FreshnessState, ProvenanceStatus
from pack_doctor.sidecar_io import expected_sidecar_filename, sidecar_path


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


def _result(pack: Path, artifact_id: str = "SAMPLE_DIRECTIVE"):
    summary = compute_pack_freshness(pack)
    return next(item for item in summary.artifacts if item.id == artifact_id)


def test_authored(tmp_path: Path) -> None:
    pack, _, _ = _mini_pack(tmp_path)
    item = _result(pack)
    assert item.provenance_status == ProvenanceStatus.AUTHORED
    assert item.state == FreshnessState.AUTHORED
    assert compute_pack_freshness(pack).has_failures() is False


def test_undeclared_with_derivation_key(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="derived.directive.yaml",
        body="id: DERIVED_DIRECTIVE\nderived_from: upstream.md\ntext: hello\n",
    )
    item = _result(pack, "DERIVED_DIRECTIVE")
    assert item.provenance_status == ProvenanceStatus.UNDECLARED
    assert item.state == FreshnessState.UNDECLARED
    assert compute_pack_freshness(pack).has_failures() is True


def test_pointer_only(tmp_path: Path) -> None:
    pack, artifact, _ = _mini_pack(tmp_path)
    sidecar_file = sidecar_path(artifact, "SAMPLE_DIRECTIVE")
    sidecar_file.parent.mkdir(parents=True, exist_ok=True)
    sidecar_file.write_text(
        "artifact_id: SAMPLE_DIRECTIVE\nsource: retrospective\n",
        encoding="utf-8",
        newline="\n",
    )
    item = _result(pack)
    assert item.provenance_status == ProvenanceStatus.DECLARED
    assert item.state == FreshnessState.POINTER_ONLY
    assert compute_pack_freshness(pack).has_failures() is False


def test_fresh(tmp_path: Path) -> None:
    pack, _, source = _mini_pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    item = _result(pack)
    assert item.provenance_status == ProvenanceStatus.DECLARED
    assert item.state == FreshnessState.FRESH


def test_stale_source(tmp_path: Path) -> None:
    pack, _, source = _mini_pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    source.write_text("# runbook mutated\n", encoding="utf-8")
    item = _result(pack)
    assert item.state == FreshnessState.STALE_SOURCE
    assert compute_pack_freshness(pack).has_failures() is True


def test_missing_source(tmp_path: Path) -> None:
    pack, _, source = _mini_pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    source.unlink()
    assert _result(pack).state == FreshnessState.MISSING_SOURCE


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
    assert _result(pack).state == FreshnessState.UNKNOWN_SOURCE


def test_artifact_drifted(tmp_path: Path) -> None:
    pack, artifact, source = _mini_pack(tmp_path)
    declare_provenance(pack, kind="directive", artifact_id="SAMPLE_DIRECTIVE", sources=[source])
    artifact.write_text("id: SAMPLE_DIRECTIVE\ntext: mutated\n", encoding="utf-8")
    assert _result(pack).state == FreshnessState.ARTIFACT_DRIFTED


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


def test_sidecar_invalid_malformed_attributed_by_filename(tmp_path: Path) -> None:
    pack, artifact, _ = _mini_pack(tmp_path)
    sidecar_file = sidecar_path(artifact, "SAMPLE_DIRECTIVE")
    sidecar_file.parent.mkdir(parents=True, exist_ok=True)
    sidecar_file.write_text("artifact: [\n", encoding="utf-8")
    item = _result(pack)
    assert item.provenance_status == ProvenanceStatus.DECLARED
    assert item.state == FreshnessState.SIDECAR_INVALID
    assert item.state in FAILING_STATES


def test_same_id_two_dirs_no_cross_attribute(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    directive = write_artifact(
        pack,
        kind_plural="directives",
        filename="shared.directive.yaml",
        body="id: SHARED_ID\ntext: directive\n",
    )
    tactic = write_artifact(
        pack,
        kind_plural="tactics",
        filename="shared.tactic.yaml",
        body="id: SHARED_ID\ntext: tactic\n",
    )
    sidecar_file = sidecar_path(directive, "SHARED_ID")
    sidecar_file.parent.mkdir(parents=True, exist_ok=True)
    sidecar_file.write_text(
        "artifact_id: SHARED_ID\nsource: retrospective\n",
        encoding="utf-8",
        newline="\n",
    )
    summary = compute_pack_freshness(pack)
    by_path = {item.path: item for item in summary.artifacts}
    assert by_path["directives/shared.directive.yaml"].state == FreshnessState.POINTER_ONLY
    assert by_path["tactics/shared.tactic.yaml"].state == FreshnessState.AUTHORED
    assert sidecar_path(tactic, "SHARED_ID") != sidecar_file


def test_built_in_pack_all_authored(built_in_pack: Path) -> None:
    summary = compute_pack_freshness(built_in_pack)
    assert summary.artifact_count == 265
    assert all(item.provenance_status == ProvenanceStatus.AUTHORED for item in summary.artifacts)
    assert all(item.state == FreshnessState.AUTHORED for item in summary.artifacts)
    assert summary.counts.get("authored", 0) == 265
    assert summary.counts.get("undeclared", 0) == 0
    assert summary.has_failures() is False


def test_internal_pack_all_authored(internal_pack: Path) -> None:
    summary = compute_pack_freshness(internal_pack)
    assert summary.artifact_count == 3
    assert all(item.provenance_status == ProvenanceStatus.AUTHORED for item in summary.artifacts)
    assert summary.has_failures() is False


def test_has_failures_mixed_authored_and_undeclared(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    write_artifact(
        pack,
        kind_plural="directives",
        filename="ok.directive.yaml",
        body="id: OK_DIRECTIVE\ntext: hello\n",
    )
    write_artifact(
        pack,
        kind_plural="directives",
        filename="bad.directive.yaml",
        body="id: BAD_DIRECTIVE\nderived_from: x.md\ntext: hello\n",
    )
    summary = compute_pack_freshness(pack)
    assert summary.has_failures() is True


def test_sanitized_filename_matches_body_artifact_id(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    artifact_id = "urn:spec-kitty:directive:COLON_ID"
    artifact = write_artifact(
        pack,
        kind_plural="directives",
        filename="colon.directive.yaml",
        body=f"id: {artifact_id}\ntext: hello\n",
    )
    sidecar_file = sidecar_path(artifact, artifact_id)
    assert sidecar_file.name == expected_sidecar_filename(artifact_id)
    sidecar_file.parent.mkdir(parents=True, exist_ok=True)
    sidecar_file.write_text(
        f"artifact_id: {artifact_id}\nsource: retrospective\n",
        encoding="utf-8",
        newline="\n",
    )
    item = _result(pack, artifact_id)
    assert item.state == FreshnessState.POINTER_ONLY
