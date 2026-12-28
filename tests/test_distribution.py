"""Public installation contract for the wheel and single-file command."""

import runpy
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path

import pytest

import veilspan

ROOT = Path(__file__).resolve().parents[1]


def test_console_entry_point(monkeypatch, capsys):
    pkg = distribution("veilspan")
    assert pkg.version == veilspan.__version__
    (entry,) = pkg.entry_points.select(group="console_scripts", name="veilspan")
    monkeypatch.setattr(sys, "argv", ["veilspan", "--version"])
    with pytest.raises(SystemExit) as exit_info:
        entry.load()()
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"veilspan {pkg.version}"


def test_portable_cli_is_reproducible_and_works_without_site_packages(tmp_path):
    build = runpy.run_path(str(ROOT / "tools/build_portable.py"))["build"]
    archive = build(tmp_path / "first")
    assert archive.name == f"veilspan-{veilspan.__version__}.pyz"
    assert archive.read_bytes() == build(tmp_path / "second").read_bytes()
    result = subprocess.run(
        [sys.executable, "-I", "-S", str(archive), "redact", "--jsonl", "note"],
        cwd=tmp_path,
        input=b'{"note": "Payroll: Ana Lee", "discard": "other data"}\n',
        capture_output=True,
        timeout=15,
        check=True,
    )
    assert result.stderr == b""
    assert result.stdout.splitlines() == [b'{"note": "Payroll: [PERSON_1]"}']
