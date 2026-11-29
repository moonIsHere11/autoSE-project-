"""End-to-end inter-program CALL on corpus/callpair (BILLRUN CALLs the subprogram FEECALC)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from verifier.api import verify
from verifier.config import VerifierConfig
from verifier.report.schema import Report, Status

CP = Path(__file__).resolve().parents[2] / "corpus" / "callpair"
FEECALC_JAVA = "src/main/java/corpus/Feecalc.java"


def _unit(rep: Report, uid: str):  # type: ignore[no-untyped-def]
    return next(u for u in rep.units if u.id == uid)


def _t2b(rep: Report, uid: str):  # type: ignore[no-untyped-def]
    return _unit(rep, uid).tiers["T2"].sub["T2b"]


@pytest.mark.docker
@pytest.mark.slow
def test_caller_and_subprogram_pass_with_t2b(tmp_path: Path, config: VerifierConfig) -> None:
    rep = verify(CP / "cobol", CP / "java", "java", tmp_path / "out", mode="full", tiers=[0, 1, 2],
                 units=["BILLRUN::ACCUMULATE", "BILLRUN::PRICE-BILL", "FEECALC::ADJUST-FEE"], config=config)
    assert sorted(p.id for p in rep.programs) == ["BILLRUN", "FEECALC"]  # the driver is not a program
    progs = {p.id: p for p in rep.programs}
    # (1) caller T1 with the callee linked into the GnuCOBOL oracle
    t1 = progs["BILLRUN"].tiers["T1"]
    assert t1.status == Status.PASS, t1.reason
    assert t1.scope is not None and any("BILLRUN.cbl FEECALC.cbl" in c for c in t1.scope.commands)
    # (2) gate (a) passes through the interpreter's CALL: a non-CALL paragraph is proved, the CALL one is N/A
    acc = _t2b(rep, "BILLRUN::ACCUMULATE")
    assert acc.status == Status.PASS and acc.bound == "complete", acc.reason
    price = _t2b(rep, "BILLRUN::PRICE-BILL")
    assert price.status == Status.NOT_APPLICABLE
    assert "CALL FEECALC" in (price.reason or "") and "covered by T1 with linked callees" in (price.reason or "")
    # (3) the subprogram through its generated drivers
    t1s = progs["FEECALC"].tiers["T1"]
    assert t1s.status == Status.PASS, t1s.reason
    assert t1s.coverage is not None and t1s.coverage.paragraph == 1.0
    assert t1s.scope is not None and "generated driver" in (t1s.scope.what or "")
    fee = _t2b(rep, "FEECALC::ADJUST-FEE")
    assert fee.status == Status.PASS, fee.reason


@pytest.mark.docker
@pytest.mark.slow
def test_planted_rounding_bug_in_the_subprogram_is_caught_both_ways(tmp_path: Path, config: VerifierConfig) -> None:
    tgt = tmp_path / "java"
    shutil.copytree(CP / "java", tgt)
    src = tgt / FEECALC_JAVA
    text = src.read_text("utf-8")
    good = "lFee = roundScale3(lAmount * 15) % 10000000L;"
    assert good in text
    src.write_text(text.replace(good, "lFee = (lAmount * 15 / 1000) % 10000000L;"), "utf-8")  # truncates
    rep = verify(CP / "cobol", tgt, "java", tmp_path / "out", mode="fast", tiers=[0, 1], config=config)
    for pid in ("FEECALC", "BILLRUN"):
        t1 = next(p for p in rep.programs if p.id == pid).tiers["T1"]
        assert t1.status == Status.FAIL, (pid, t1.status, t1.reason)
        assert t1.counterexamples and t1.counterexamples[0].confirmed_concretely
    cx = next(p for p in rep.programs if p.id == "FEECALC").tiers["T1"].counterexamples[0]
    assert any(d.field == "L-FEE" for d in cx.diffs) or "L-FEE" in cx.signature


@pytest.mark.docker
def test_call_target_missing_from_the_directory_is_not_applicable(tmp_path: Path, config: VerifierConfig) -> None:
    cob = tmp_path / "cobol"
    cob.mkdir()
    shutil.copy(CP / "cobol" / "BILLRUN.cbl", cob)
    rep = verify(cob, CP / "java", "java", tmp_path / "out", mode="fast", tiers=[0, 1], config=config)
    t1 = rep.programs[0].tiers["T1"]
    assert t1.status == Status.NOT_APPLICABLE
    assert "program FEECALC is not defined in the COBOL directory" in (t1.reason or "")
    assert not any(u.accepted for u in rep.units)
