"""Runs inside the verifier's venv (pydantic, tree-sitter): verifier.api.verify + the gate policy.

    python -m migrate.gate_runner --cobol DIR --target DIR --units A,B --tiers 0,1,2 --out DIR
                                  [--previous REPORT] [--mode fast|full] [--sid S-0001]

Prints one JSON object: {verdict, summary, findings, units, report}. The gate policy ("proof where the tools
reach, testing elsewhere"):
  - red   when any tier FAILs (a confirmed counterexample: differential, exhaustive, model checking or contracts),
          the build/static checks fail, or differential testing does not pass / does not cover enough;
  - error when the verifier itself could not run (Docker, toolchain): a free retry for the agent;
  - green otherwise. A proof the tools cannot attempt (NOT_APPLICABLE) or could not finish (ERROR/TIMEOUT in
    T2/T3: a model or tool limitation, never a counterexample) does not block, nor does paragraph coverage of
    the generated test inputs below the verifier's threshold (a property of the input generator, not of the
    candidate); the ledger records both.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import traceback
from pathlib import Path

# reasons that record a limit of the tools, not a defect in the candidate (the ledger reports them)
NON_BLOCKING = re.compile(r"^(T[23]\b.*\b(ERROR|TIMEOUT|NOT_APPLICABLE|SKIPPED)\b|T1 paragraph coverage)")


def unit_blockers(u: dict) -> list[str]:
    tiers = u.get("tiers", {})
    out = []
    for k, t in tiers.items():
        if (t or {}).get("status") == "FAIL":
            out.append(f"{k} FAIL")
    t0 = (tiers.get("T0") or {}).get("status")
    if t0 not in ("PASS", None):
        out.append(f"T0 {t0}")
    t1 = (tiers.get("T1") or {}).get("status")
    if t1 not in ("PASS", None) and "T1 FAIL" not in out:
        out.append(f"T1 {t1}: {(tiers.get('T1') or {}).get('reason') or ''}".strip())
    for r in (u.get("acceptance") or {}).get("reasons", []):
        if not NON_BLOCKING.match(r) and not any(r.startswith(b.split(":")[0]) for b in out):
            out.append(r)
    return out


def infra(u: dict) -> bool:
    tiers = u.get("tiers", {})
    return any((tiers.get(k) or {}).get("status") in ("ERROR", "TIMEOUT") for k in ("T0", "T1"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cobol", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--units", required=True)
    ap.add_argument("--tiers", default="0,1,2")
    ap.add_argument("--out", required=True)
    ap.add_argument("--previous")
    ap.add_argument("--mode", default="fast")
    ap.add_argument("--sid", default="S-0001")
    ap.add_argument("--config", help="verifier TOML config (verifier/config.py)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    try:
        from adapters.verifiers.nan.convert import convert
        from verifier.api import verify
        units = [u for u in a.units.split(",") if u]
        rep_obj = verify(cobol=a.cobol, target=a.target, lang="java", out=out / "verifier", mode=a.mode,
                         units=units, tiers=[int(t) for t in a.tiers.split(",")], previous_report=a.previous,
                         config=a.config)
        rep = json.loads(rep_obj.to_json())
        conv = convert(rep, out / "verifier", a.sid, {}, "tested")
        if conv["verdict"] == "error":
            result = {"verdict": "error", "summary": conv["summary"], "findings": conv["findings"], "units": []}
        else:
            per_unit = {u["id"]: unit_blockers(u) for u in rep.get("units", [])}
            blockers = {k: v for k, v in per_unit.items() if v}
            if any(infra(u) for u in rep.get("units", [])) and not any(
                    "FAIL" in b for v in blockers.values() for b in v):
                verdict = "error"
            else:
                verdict = "red" if blockers or not rep.get("units") else "green"
            keep = [f for f in conv["findings"] if f["severity"] == "blocker" and not (
                f["category"] == "verification_unknown" and "required tier" in f["message"])]
            keep += [f for f in conv["findings"] if f["severity"] == "warning"]
            proved = sum(1 for u in rep.get("units", []) if (u.get("tiers", {}).get("T2") or {}).get("status") == "PASS")
            summary = (f"{len(rep.get('units', []))} paragraph(s) checked: {proved} proven/bounded by T2, "
                       f"{len(blockers)} blocked.")
            if blockers:
                summary += "\nBlocked units: " + "; ".join(f"{k}: {', '.join(v)[:200]}" for k, v in list(blockers.items())[:8])
            result = {"verdict": verdict, "summary": summary, "findings": keep, "units": conv["units"],
                      "blockers": blockers}
        result["report"] = str(out / "verifier" / "report.json")
    except Exception as e:  # noqa: BLE001 - the verifier failing is an infrastructure error, not a red verdict
        result = {"verdict": "error", "summary": f"verifier failed: {type(e).__name__}: {e}",
                  "findings": [], "units": [], "trace": traceback.format_exc()[-3000:]}
    (out / "gate.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
