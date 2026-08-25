from __future__ import annotations

import importlib
import io
import sys
from pathlib import Path

import pytest


def test_import_pack_doctor_no_stdout_stderr(monkeypatch: pytest.MonkeyPatch) -> None:
    stdout = io.StringIO()
    stderr = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(sys, "stderr", stderr)
    if "pack_doctor" in sys.modules:
        pack_doctor = importlib.reload(sys.modules["pack_doctor"])
    else:
        pack_doctor = importlib.import_module("pack_doctor")
    assert stdout.getvalue() == ""
    assert stderr.getvalue() == ""
    assert pack_doctor.__version__ == "0.3.0"


def test_public_freshness_entry_callable(tmp_path: Path) -> None:
    from pack_doctor import compute_pack_freshness

    pack = tmp_path / "empty"
    pack.mkdir()
    summary = compute_pack_freshness(pack)
    assert summary.artifact_count == 0


def test_public_api_all_exports() -> None:
    import pack_doctor

    for name in pack_doctor.__all__:
        assert hasattr(pack_doctor, name)
