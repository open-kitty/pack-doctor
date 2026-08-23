"""Shared fixtures. Never mutate spec-kitty packs in place."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests._oracle import baseline_unavailable, require_pinned_oracle, resolve_spec_kitty_root


@pytest.fixture
def spec_kitty_root() -> Path:
    root = resolve_spec_kitty_root()
    if not root.is_dir():
        baseline_unavailable(f"spec-kitty checkout not found: {root}")
    require_pinned_oracle(root)
    return root


@pytest.fixture
def built_in_pack(spec_kitty_root: Path) -> Path:
    path = spec_kitty_root / "packs" / "built-in"
    if not (path / "pack-manifest.yaml").is_file():
        baseline_unavailable(f"built-in pack missing: {path}")
    return path


@pytest.fixture
def internal_pack(spec_kitty_root: Path) -> Path:
    path = spec_kitty_root / "packs" / "internal"
    if not path.is_dir():
        baseline_unavailable(f"internal pack missing: {path}")
    return path


def write_artifact(
    pack_root: Path,
    *,
    kind_plural: str,
    filename: str,
    body: str,
    nested: str | None = None,
) -> Path:
    directory = pack_root / kind_plural
    if nested:
        directory = directory / nested
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    path.write_text(body, encoding="utf-8", newline="\n")
    return path
