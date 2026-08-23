"""Skipped-by-default: spec-kitty doctrine pack validate still passes with sidecars.

Enable with PACK_DOCTOR_RUN_COMPAT=1. Uses the isolated venv from Forgetful #2752.
Never mutates packs/built-in in place.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._oracle import resolve_repro_python, resolve_spec_kitty_root

from pack_doctor.declare import declare_provenance
from pack_doctor.pack_reader import discover_artifacts

pytestmark = pytest.mark.compat


@pytest.fixture
def _compat_enabled() -> None:
    if os.environ.get("PACK_DOCTOR_RUN_COMPAT") != "1":
        pytest.skip("set PACK_DOCTOR_RUN_COMPAT=1 to run the validate compatibility proof")
    root = resolve_spec_kitty_root()
    repro_python = resolve_repro_python(root)
    if not repro_python.is_file():
        pytest.skip(f"isolated spec-kitty venv missing: {repro_python}")


def test_validate_ignores_provenance_tree(
    _compat_enabled: None,
    built_in_pack: Path,
    tmp_path: Path,
) -> None:
    spec_kitty_src = resolve_spec_kitty_root()
    repro_python = resolve_repro_python(spec_kitty_src)

    copy = tmp_path / "built-in"
    shutil.copytree(built_in_pack, copy)
    source = tmp_path / "upstream.md"
    source.write_text("# local upstream\n", encoding="utf-8")

    found = discover_artifacts(copy)
    directive = next(item for item in found if item.kind == "directive")
    nested_tactic = next(
        item for item in found if item.kind == "tactic" and item.path.count("/") >= 2
    )
    styleguide = next(item for item in found if item.kind == "styleguide")
    glossary = next(item for item in found if item.kind == "glossary_pack")
    for item in (directive, nested_tactic, styleguide, glossary):
        declare_provenance(
            copy,
            kind=item.kind,
            artifact_id=item.id,
            sources=[source],
        )

    home = tmp_path / "home"
    kitty_home = tmp_path / "kitty-home"
    home.mkdir()
    kitty_home.mkdir()
    env = os.environ.copy()
    env["USERPROFILE"] = str(home)
    env["SPEC_KITTY_HOME"] = str(kitty_home)
    env["PYTHONPATH"] = str(spec_kitty_src / "src")
    result = subprocess.run(
        [
            str(repro_python),
            "-m",
            "specify_cli",
            "doctrine",
            "pack",
            "validate",
            str(copy),
            "--json",
        ],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(spec_kitty_src),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    payload = json.loads(result.stdout)
    assert payload.get("ok") is True
