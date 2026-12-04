"""Golden-vector gate: the reference worksheets must stay green (Part T.7, CI stage 5)."""
import pathlib
import subprocess
import sys

WS = pathlib.Path(__file__).resolve().parents[2] / "worksheets"


def _run(script: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, script], cwd=WS, capture_output=True, text=True, check=False)


def test_reference_worksheets_pass():
    r = _run("run_worksheets.py")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]


def test_change_impact_worksheet_pass():
    r = _run("change_impact.py")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
