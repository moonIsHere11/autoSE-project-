"""Module chain end to end (Phase 0 build -> submission -> Phase 2 adapter -> verifier) for every target."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
BUGS = {
    "java": ("wsQuotR = qr % 1000;", "wsQuotR = qr % 100;"),
    "python": ("self.ws_quot_r = tmod(qr, 1000)", "self.ws_quot_r = tmod(qr, 100)"),
    "go": ("p.WsQuotR = qr % 1000", "p.WsQuotR = qr % 100"),
}
pytestmark = pytest.mark.skipif(not (REPO / "phase0" / "bin" / "phase0").exists(), reason="Phase 0 not on this branch")


def _run(*args: str) -> str:
    r = subprocess.run([sys.executable, "-m", "tools.chain_demo", *args], cwd=REPO, capture_output=True, text=True,
                       timeout=1800)
    assert r.returncode == 0, r.stderr[-2000:]
    return r.stdout


@pytest.mark.docker
@pytest.mark.slow
@pytest.mark.parametrize("lang", ["java", "python", "go"])
def test_chain_green_then_red_with_kb_refs(lang: str) -> None:
    out = _run("divrem", lang)
    assert "phase0 build rc 0" in out and "verdict: green" in out, out
    out = _run("divrem", lang, "--bug-sed", *BUGS[lang])
    assert "bug planted: 1" in out and "verdict: red" in out, out
    assert "WS-QUOT-R" in out and "G-TRUNCATE" in out, out
