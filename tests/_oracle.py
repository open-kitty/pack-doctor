"""Resolve spec-kitty checkout paths for baseline and compat tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

import pytest

SPEC_KITTY_ROOT_ENV = "PACK_DOCTOR_SPEC_KITTY_ROOT"
REQUIRE_BASELINE_ENV = "PACK_DOCTOR_REQUIRE_BASELINE"
SPEC_KITTY_PYTHON_ENV = "PACK_DOCTOR_SPEC_KITTY_PYTHON"
ORACLE_PIN_SHA = "3442ca1afc20b1b83b27a7bc64fd7014050b12a1"


def resolve_spec_kitty_root() -> Path:
    """Env var wins, else a spec-kitty checkout sibling to this repo."""
    override = os.environ.get(SPEC_KITTY_ROOT_ENV)
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "spec-kitty"


def oracle_head_sha(root: Path) -> str | None:
    """Return git HEAD when root is a checkout; None when not a git tree."""
    git_marker = root / ".git"
    if not git_marker.exists():
        return None
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def require_pinned_oracle(root: Path) -> None:
    """Baseline parity tests are pinned to ORACLE_PIN_SHA."""
    head = oracle_head_sha(root)
    if head is None:
        return
    if head != ORACLE_PIN_SHA:
        baseline_unavailable(
            f"oracle at {head[:12]}, baseline tests require {ORACLE_PIN_SHA[:12]}"
        )


def baseline_unavailable(reason: str) -> NoReturn:
    """Skip by default; fail when CI declares the oracle mandatory."""
    if os.environ.get(REQUIRE_BASELINE_ENV) == "1":
        pytest.fail(f"{reason} ({REQUIRE_BASELINE_ENV}=1 forbids skipping)")
    pytest.skip(f"{reason}; set {SPEC_KITTY_ROOT_ENV} to a spec-kitty checkout")


def resolve_repro_python(root: Path) -> Path:
    """Isolated spec-kitty venv python for the validate compat proof."""
    override = os.environ.get(SPEC_KITTY_PYTHON_ENV)
    if override:
        return Path(override)
    venv = root / ".venv-repro2748"
    if sys.platform == "win32":
        return venv / "Scripts" / "python.exe"
    return venv / "bin" / "python"
