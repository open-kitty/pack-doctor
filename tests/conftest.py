"""Shared fixtures. Never mutate spec-kitty packs in place."""

from __future__ import annotations

from pathlib import Path

import pytest

SPEC_KITTY_ROOT = Path(r"C:\work\PERSO\OSS\spec-kitty")
BUILT_IN_PACK = SPEC_KITTY_ROOT / "packs" / "built-in"
INTERNAL_PACK = SPEC_KITTY_ROOT / "packs" / "internal"


@pytest.fixture
def spec_kitty_root() -> Path:
    if not SPEC_KITTY_ROOT.is_dir():
        pytest.skip(f"spec-kitty checkout not found: {SPEC_KITTY_ROOT}")
    return SPEC_KITTY_ROOT


@pytest.fixture
def built_in_pack(spec_kitty_root: Path) -> Path:
    path = spec_kitty_root / "packs" / "built-in"
    if not (path / "pack-manifest.yaml").is_file():
        pytest.skip(f"built-in pack missing: {path}")
    return path


@pytest.fixture
def internal_pack(spec_kitty_root: Path) -> Path:
    path = spec_kitty_root / "packs" / "internal"
    if not path.is_dir():
        pytest.skip(f"internal pack missing: {path}")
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
