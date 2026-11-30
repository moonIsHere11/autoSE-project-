"""Markdown summary of the saved evidence under test/results/.

    python3 test/summarize.py [DATASET] [--results DIR]

One row per (dataset, arm, repetition). Columns that do not apply to an arm or dataset show "-".

  verified pass   programs the independent verifier passed / programs in its scope (`migrate score`); "n/a" when the
                  dataset has no verified-lane programs (every program is EXEC CICS / SQL / VSAM), so the score has
                  nothing to judge
  merged          harness arms: work packages merged / total (verified lane + tests lane, from ledger.json)
  tests lane      tests-lane packages merged / total: QA-written tests passed (weaker evidence than the verifier)
  QA catches      tests-lane packages where a QA test failed at least once before the final green
  repairs         verifier repair rounds (a red submission with counterexamples, then fixed)
  attempts        submissions across all packages
  with class      COBOL programs that have a Java class in the final tree / programs (every arm, incl. claude-code)
  builds          claude-code arm: does the final tree compile with build.sh (JDK 17)
  tokens          harness arms: model tokens in / out from the engineer agents
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def row(d: Path) -> dict:
    meta = load(d / "meta.json") or {}
    score = load(d / "score.json") or {}
    ledger = load(d / "ledger.json") or {}
    stats = load(d / "stats.json") or {}
    r = {"dataset": d.parent.parent.name, "arm": d.parent.name, "rep": d.name, "member": meta.get("member", "?"),
         "min": round(meta.get("run_seconds", 0) / 60) if meta else None}
    n = score.get("programs_in_scope")
    r["verified pass"] = "n/a" if not n else f"{score.get('programs_passed')}/{n}"
    pk = ledger.get("packages") or {}
    if pk:
        r["merged"] = f"{sum(1 for v in pk.values() if v['status'] == 'merged')}/{len(pk)}"
        tl = {k: v for k, v in pk.items() if v.get("lane") == "tests"}
        r["tests lane"] = f"{sum(1 for v in tl.values() if v['status'] == 'merged')}/{len(tl)}" if tl else "-"
        r["QA catches"] = sum(1 for v in tl.values() if v.get("test_failures")) if tl else "-"
        r["repairs"] = sum(len({c.get("sid") for c in v.get("counterexamples") or []}) for v in pk.values())
        r["attempts"] = sum(v.get("attempts") or 0 for v in pk.values())
        tin = sum((v.get("usage") or {}).get("tokens_in", 0) for v in pk.values())
        tout = sum((v.get("usage") or {}).get("tokens_out", 0) for v in pk.values())
        r["tokens"] = f"{tin / 1000:.0f}k / {tout / 1000:.0f}k"
    if stats:
        r["with class"] = f"{stats.get('with_class')}/{stats.get('programs')}"
        if stats.get("builds") is not None:
            r["builds"] = "yes" if stats["builds"] else "NO"
    if r["arm"] == "claude-code":
        cr = load(d / "claude_result.json") or {}
        cost = cr.get("total_cost_usd")
        r["tokens"] = f"cost ${cost:.2f}" if isinstance(cost, (int, float)) else "-"
    return r


def main() -> int:
    args = sys.argv[1:]
    results = Path(args[args.index("--results") + 1]) if "--results" in args else ROOT / "results"
    if "--results" in args:
        i = args.index("--results")
        args = args[:i] + args[i + 2:]
    dataset = args[0] if args else "*"
    dirs = sorted(p for p in results.glob(f"{dataset}/*/r*") if (p / "meta.json").exists())
    if not dirs:
        print("no results yet under test/results/")
        return 0
    cols = ["dataset", "arm", "rep", "member", "min", "verified pass", "merged", "tests lane", "QA catches", "repairs",
            "attempts", "with class", "builds", "tokens"]
    print("| " + " | ".join(cols) + " |")
    print("|" + " --- |" * len(cols))
    for d in dirs:
        r = row(d)
        print("| " + " | ".join(str(r.get(c, "-")) for c in cols) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
