#!/usr/bin/env python3
"""Fill the result tables of report/REPORT.md from the saved run evidence in test/results/.

    python3 report/fill_results.py            # print the generated tables (nothing is modified)
    python3 report/fill_results.py --write    # rewrite the <!-- BEGIN:x --> ... <!-- END:x --> blocks of REPORT.md
    python3 report/fill_results.py --results DIR --rep 1

Blocks handled: main (Table 6), cost (Table 7), failures (Table 9). A block keeps its `Table:` caption line and only
the table body is regenerated, so re-running is safe. Cells with no evidence stay "–".
Table 8 (verifier self-test, copied from docs/RESULTS.md) is filled by hand. A claude-code run with 0 Java classes is
reported as "invalid" and a missing one as "not run".

Definitions (see Table 5 of the report):
  Class coverage   COBOL programs with a Java class / programs            (stats.json, every arm)
  Builds           claude-code: JDK 17 build of the final tree; harness arms: "by gate" (only green code is merged)
  Merged           work packages merged / total                           (ledger.json)
  QA catches       tests-lane packages where a QA test failed at least once
  First-try        merged packages that needed a single submission / merged
  Attempts/merged  submissions of merged packages / merged packages
  Tokens           engineer + QA agents (ledger usage; the harness REPORT.md counts engineers only)
                   claude-code: input includes cache reads and writes
  per class        divided by the programs that ended up with a Java class (same denominator for every arm)
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASETS = [("carddemo", "CardDemo"), ("genapp", "GenApp"), ("health-apis", "Health APIs")]
ARMS = [("harness", "Harness"), ("no-kb", "No-KB"), ("claude-code", "Claude Code")]
DASH = "–"


def load(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


class Run:
    def __init__(self, d: Path):
        self.d = d
        self.ok = (d / "meta.json").exists()
        self.meta = load(d / "meta.json") or {}
        self.stats = load(d / "stats.json") or {}
        self.ledger = load(d / "ledger.json") or {}
        self.claude = load(d / "claude_result.json") or {}
        self.pk = self.ledger.get("packages") or {}

    @property
    def merged(self):
        return [v for v in self.pk.values() if v["status"] == "merged"]

    def tokens(self):
        """(in, out) over engineer and QA agents; for claude-code from modelUsage."""
        if self.pk:
            ti = to = 0
            for v in self.pk.values():
                for u in ((v.get("usage") or {}), ((v.get("qa") or {}).get("usage") or {})):
                    ti += u.get("tokens_in", 0)
                    to += u.get("tokens_out", 0)
            return ti, to
        mu = self.claude.get("modelUsage") or {}
        if mu:
            ti = sum(m.get("inputTokens", 0) + m.get("cacheReadInputTokens", 0) + m.get("cacheCreationInputTokens", 0) for m in mu.values())
            to = sum(m.get("outputTokens", 0) for m in mu.values())
            return ti, to
        return None


def runs(results: Path, rep: int):
    out = {}
    for ds, _ in DATASETS:
        for arm, _ in ARMS:
            out[(ds, arm)] = Run(results / ds / arm / f"r{rep}")
    return out


def fmt(x, nd=0):
    return DASH if x is None else (f"{x:.{nd}f}" if nd else f"{x:.0f}")


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def invalid_cc(arm, r):
    """A claude-code run that migrated nothing (0 classes) is an aborted/invalid run, not a result: the headless session
    skipped every program (fixed in harness commit 7cf2ca4). It is excluded and reported as such."""
    return arm == "claude-code" and r.ok and (r.stats.get("with_class") or 0) == 0


def main_table(R):
    hdr = ["Dataset", "Arm", "Class coverage", "Builds", "Merged", "QA catches", "First-try", "Attempts / merged", "Failed / blocked"]
    rows = []
    for ds, dn in DATASETS:
        for arm, an in ARMS:
            r = R[(ds, arm)]
            if not r.ok:
                rows.append([dn, an] + [DASH] * 7 if arm != "claude-code" else [dn, an] + ["not run"] * 7)
                continue
            if invalid_cc(arm, r):
                rows.append([dn, an] + ["invalid"] * 7)
                continue
            cov = f"{r.stats.get('with_class')}/{r.stats.get('programs')}" if r.stats else DASH
            if arm == "claude-code":
                b = r.stats.get("builds")
                rows.append([dn, an, cov, DASH if b is None else ("yes" if b else "NO")] + ["n/a"] * 5)
                continue
            pk, m = r.pk, r.merged
            tl = [v for v in pk.values() if v.get("lane") == "tests"]
            qa = sum(1 for v in tl if v.get("test_failures"))
            first = sum(1 for v in m if v.get("attempts") == 1)
            att = sum((v.get("attempts") or 0) for v in m)
            failed = sum(1 for v in pk.values() if v["status"] == "failed")
            blocked = sum(1 for v in pk.values() if v["status"] == "blocked")
            rows.append([dn, an, cov, "by gate", f"{len(m)}/{len(pk)}", qa if tl else DASH,
                         f"{first}/{len(m)}" if m else DASH, fmt(att / len(m), 1) if m else DASH, f"{failed} / {blocked}"])
    return table(hdr, rows)


def cost_table(R):
    hdr = ["Dataset", "Arm", "Minutes", "Tokens in (k)", "Tokens out (k)", "USD", "Tokens / class (k)", "Minutes / class"]
    rows = []
    for ds, dn in DATASETS:
        for arm, an in ARMS:
            r = R[(ds, arm)]
            if not r.ok:
                rows.append([dn, an] + (["not run"] * 6 if arm == "claude-code" else [DASH, DASH, DASH, "n/a", DASH, DASH]))
                continue
            if invalid_cc(arm, r):
                rows.append([dn, an] + ["invalid"] * 6)
                continue
            mins = r.meta.get("run_seconds", 0) / 60
            tok = r.tokens()
            cls = r.stats.get("with_class") or 0
            usd = r.claude.get("total_cost_usd")
            rows.append([dn, an, fmt(mins), fmt(tok[0] / 1000) if tok else DASH, fmt(tok[1] / 1000) if tok else DASH,
                         ("n/a" if arm != "claude-code" else (f"{usd:.2f}" if usd is not None else DASH)),
                         fmt((tok[0] + tok[1]) / 1000 / cls) if tok and cls else DASH,
                         fmt(mins / cls, 1) if cls else DASH])
    return table(hdr, rows)


def bucket(v):
    reason = v.get("reason") or ""
    if v["status"] == "blocked" or "callee package" in reason:
        return "blocked"
    if reason.startswith("max_steps"):
        return "steps"
    if reason.startswith("attempts_exhausted"):
        return "attempts"
    if reason.startswith("gave_up"):
        return "gave_up"
    return "other"


def failure_table(R):
    hdr = ["Dataset", "Arm", "Out of step budget", "Attempts exhausted", "Model gave up", "Blocked by callee", "Other"]
    rows = []
    for ds, dn in DATASETS:
        for arm, an in ARMS[:2]:
            r = R[(ds, arm)]
            if not r.ok:
                rows.append([dn, an] + [DASH] * 5)
                continue
            c = {k: 0 for k in ("steps", "attempts", "gave_up", "blocked", "other")}
            for v in r.pk.values():
                if v["status"] != "merged":
                    c[bucket(v)] += 1
            rows.append([dn, an, c["steps"], c["attempts"], c["gave_up"], c["blocked"], c["other"]])
    return table(hdr, rows)


def rewrite(text, name, body):
    pat = re.compile(rf"(<!-- BEGIN:{name} -->\n)(.*?)(<!-- END:{name} -->)", re.S)
    m = pat.search(text)
    if not m:
        raise SystemExit(f"marker block {name!r} not found in REPORT.md")
    cap = next((l for l in m.group(2).splitlines() if l.startswith("Table:")), "Table: (caption)")
    return text[:m.start()] + m.group(1) + cap + "\n\n" + body + "\n" + m.group(3) + text[m.end():]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(ROOT / "test" / "results"))
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    R = runs(Path(a.results), a.rep)
    blocks = {"main": main_table(R), "cost": cost_table(R), "failures": failure_table(R)}
    if not a.write:
        for k, v in blocks.items():
            print(f"### {k}\n{v}\n")
        return 0
    p = ROOT / "report" / "REPORT.md"
    t = p.read_text()
    for k, v in blocks.items():
        t = rewrite(t, k, v)
    p.write_text(t)
    print("updated", p, "(run report/build.sh for the PDF)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
