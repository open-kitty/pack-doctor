from __future__ import annotations

from pathlib import Path

from ruamel.yaml import YAML

from pack_doctor.freshness import compute_pack_freshness
from pack_doctor.hashing import sha256_of_file
from pack_doctor.models import FreshnessState
from pack_doctor.pack_reader import CONTENT_KINDS, discover_artifacts


def test_discovery_matches_built_in_manifest_triples(built_in_pack: Path) -> None:
    manifest = YAML(typ="safe").load(
        (built_in_pack / "pack-manifest.yaml").read_text(encoding="utf-8")
    )
    expected = {(entry["kind"], entry["id"], entry["path"]) for entry in manifest["constituents"]}
    discovered = {(item.kind, item.id, item.path) for item in discover_artifacts(built_in_pack)}
    assert len(expected) == 265
    assert discovered == expected
    paths = [item.path for item in discover_artifacts(built_in_pack)]
    assert all(".provenance" not in p for p in paths)


def test_content_hash_parity_one_per_kind(built_in_pack: Path) -> None:
    manifest = YAML(typ="safe").load(
        (built_in_pack / "pack-manifest.yaml").read_text(encoding="utf-8")
    )
    by_kind: dict[str, dict] = {}
    for entry in manifest["constituents"]:
        by_kind.setdefault(entry["kind"], entry)
    assert set(by_kind) == set(CONTENT_KINDS)
    for kind, entry in by_kind.items():
        path = built_in_pack / entry["path"]
        assert sha256_of_file(path) == entry["content_hash"], kind


def test_built_in_all_authored_exit_ready(built_in_pack: Path) -> None:
    summary = compute_pack_freshness(built_in_pack)
    assert summary.artifact_count == 265
    assert summary.counts.get(FreshnessState.AUTHORED.value, 0) == 265
    assert summary.counts.get(FreshnessState.UNDECLARED.value, 0) == 0
    assert summary.has_failures() is False
