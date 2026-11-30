"""The scorer for the ablation study: one identical, independent verification of an arm's final Java.

Every arm (Claude Code, the harness, the harness without KB, the harness without verifier) is scored the same way:
the verifier runs once over every in-scope COBOL program of the estate (tiers 0-2, fast mode, seed 0) against the
arm's final Java tree, with the same gate policy as the harness. A program passes when every one of its paragraphs
is accepted without a blocker; programs with no Java class fail. Paragraph levels (proven/bounded/tested/unchecked)
come from the same report.

    migrate score OUT                                  # a harness run directory (OUT/source vs OUT/migrated)
    migrate score --source DIR --target DIR --out DIR  # any Java tree, e.g. Claude Code's
"""
from __future__ import annotations

import json
import re
import shutil
import time
from collections import Counter
from pathlib import Path

from .gate import pascal, run_verifier
from .kbstage import OUT_OF_SCOPE
from .ledger import LEVELS, unit_level
from .project import DEFAULTS

PROGRAM_ID = re.compile(r"PROGRAM-ID\.?\s+['\"]?([A-Za-z0-9-]+)", re.I)
COBOL_EXT = {".cbl", ".cob", ".cobol"}


def discover(source: Path) -> tuple[dict[str, Path], dict[str, str]]:
    """In-scope programs (id -> file) and out-of-scope ones (id -> reason), from the source text alone."""
    progs, out = {}, {}
    for f in sorted(source.rglob("*")):
        if f.suffix.lower() not in COBOL_EXT or not f.is_file():
            continue
        text = f.read_text(errors="replace")
        if not re.search(r"PROCEDURE\s+DIVISION", text, re.I):
            continue
        m = PROGRAM_ID.search(text)
        pid = (m.group(1) if m else f.stem).upper()
        why = [w for rx, w in OUT_OF_SCOPE if rx.search(text)]
        if why:
            out[pid] = ", ".join(why)
        else:
            progs[pid] = f
    return progs, out


def score(source: Path, target: Path, out: Path, arm: str = "", py: str | None = None, log=print) -> dict:
    source, target, out = Path(source).resolve(), Path(target).resolve(), Path(out).resolve()
    progs, skipped = discover(source)
    out.mkdir(parents=True, exist_ok=True)
    cobol = out / "cobol"
    shutil.rmtree(cobol, ignore_errors=True)
    program_files = {f.resolve() for f in source.rglob("*") if f.suffix.lower() in COBOL_EXT}
    for f in source.rglob("*"):
        if f.is_file() and (f.resolve() not in program_files or f.resolve() in {p.resolve() for p in progs.values()}):
            dest = cobol / f.relative_to(source)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
    tgt = out / "target"
    shutil.rmtree(tgt, ignore_errors=True)
    shutil.copytree(target, tgt, ignore=shutil.ignore_patterns(".git", "build", "*.class", "verification"))
    classes = {c.stem for c in tgt.rglob("*.java")}
    missing = sorted(p for p in progs if pascal(p) not in classes)
    present = sorted(p for p in progs if p not in missing)
    t0 = time.time()
    log(f"[score] {arm or target}: verifying {len(present)} program(s) ({len(missing)} without a Java class) ...")
    raw = run_verifier({"cobol": str(cobol), "target": str(tgt), "units": ",".join(present), "tiers": "0,1,2",
                        "out": str(out / "run"), "sid": "SCORE", "mode": "fast",
                        "config": DEFAULTS["verifier"]["config"]},
                       py or DEFAULTS["verifier"]["python"]) if present else {"verdict": "red", "blockers": {}}
    report = json.loads(Path(raw["report"]).read_text()) if raw.get("report") and Path(raw["report"]).exists() else {}
    per: dict[str, dict] = {p: {"passed": False, "blockers": ["no Java class " + pascal(p)], "levels": {}}
                            for p in missing}
    blockers = raw.get("blockers", {})
    for p in present:
        units = [u for u in report.get("units", []) if u.get("program") == p]
        bl = [f"{k.split('::')[-1]}: {', '.join(v)}" for k, v in blockers.items() if k.split("::")[0] == p]
        if raw.get("verdict") == "error" and not units:
            bl = [f"verifier error: {raw.get('summary', '')[:200]}"]
        elif not units:
            bl = bl or ["no verifier result for this program"]
        per[p] = {"passed": not bl and bool(units), "blockers": bl[:5],
                  "levels": dict(Counter(unit_level(u) for u in units))}
    levels = Counter()
    for v in per.values():
        levels.update(v["levels"])
    n = len(progs)
    passed = sum(1 for v in per.values() if v["passed"])
    result = {"arm": arm, "source": str(source), "target": str(target), "seconds": round(time.time() - t0, 1),
              "programs_in_scope": n, "programs_passed": passed, "pass_rate": round(passed / n, 3) if n else None,
              "paragraphs": {lv: levels.get(lv, 0) for lv in LEVELS}, "out_of_scope": skipped, "programs": per,
              "verifier_verdict": raw.get("verdict"), "verifier_summary": raw.get("summary", "")[:500]}
    (out / "score.json").write_text(json.dumps(result, indent=2))
    log(f"[score] {passed}/{n} programs pass; paragraphs {result['paragraphs']}")
    return result


def table(scores: list[dict]) -> str:
    """Markdown table over several score.json results (one row per arm/repo)."""
    L = ["| arm | programs passed | pass rate | proven | bounded | tested | unchecked |",
         "| --- | --- | --- | --- | --- | --- | --- |"]
    for s in scores:
        pg = s["paragraphs"]
        L.append(f"| {s['arm']} | {s['programs_passed']}/{s['programs_in_scope']} | "
                 f"{(s['pass_rate'] or 0) * 100:.0f}% | {pg['proven']} | {pg['bounded']} | {pg['tested']} | "
                 f"{pg['unchecked']} |")
    return "\n".join(L)
