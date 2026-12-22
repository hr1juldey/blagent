"""Publish smoke test: the headless entry point works and the package
metadata is valid for the Eido 0.2.0 release."""
from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "tests" / "fixtures" / "clock.eido"


def _venv_python() -> Path | None:
    venv = REPO / ".venv" / "bin" / "python"
    return venv if venv.exists() else None


def test_run_fixture_headless() -> None:
    """`python -m blagent.run clock.eido` exits 0 and says 'passed'."""
    py = _venv_python()
    if py is None:
        pytest.skip("repo venv (.venv/bin/python) not available")
    # PYTHONPATH=src so the module resolves exactly as the suite runs it
    env = {"PATH": os.environ.get("PATH", ""),
           "PYTHONPATH": str(REPO / "src")}
    proc = subprocess.run([str(py), "-m", "blagent.run", str(FIXTURE)],
                          cwd=REPO, env=env, capture_output=True, text=True,
                          timeout=120)
    assert proc.returncode == 0, (
        f"exit {proc.returncode}\nstdout: {proc.stdout}\nstderr: {proc.stderr}")
    assert "passed" in proc.stdout, f"output: {proc.stdout!r}"


def test_pyproject_metadata() -> None:
    """pyproject.toml is valid TOML, version 0.2.0, description says Eido."""
    with open(REPO / "pyproject.toml", "rb") as f:
        data = tomllib.load(f)
    assert data["project"]["version"] == "0.2.0"
    assert "Eido" in data["project"]["description"]
