"""Verification ledger (ledger.json) and REPORT.md.

Per paragraph: the strongest evidence the verifier produced for the merged code:
    proven     T2a (every input of a finite domain), T2b with a complete bound, or T3 contracts
    bounded    T2b bounded model checking: equal to the COBOL paragraph for every PIC-domain state, up to a bound
    tested     T1 differential testing against GnuCOBOL on generated inputs (no proof attempted or possible)
    unchecked  nothing passed
Per program: the paragraph distribution, plus `composed`: every program it CALLs is itself merged and verified,
so its differential tests ran against verified callees on both sides (leaf-first composition).
Per module: the module gate (all its programs re-verified together on main after the last merge)."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from planner.ordering import MigrationOrder

from .kbstage import KbFacts, Overlay
from .project import Project

LEVELS = ("proven", "bounded", "tested", "unchecked")


def unit_level(u: dict) -> str:
    ev = set(u.get("evidence", []))
    t2 = (u.get("tiers", {}).get("T2") or {})
    t2b = (t2.get("sub") or {}).get("T2b") or {}
    complete = "complete" in str(t2b.get("bound") or (t2b.get("scope") or {}).get("bound") or "")
    if "T3" in ev or "T2a" in ev or ("T2b" in ev and complete):
        return "proven"
    if "T2b" in ev:
        return "bounded"
    if "T1" in ev or "T1u" in ev:
        return "tested"
    return "unchecked"


def why_not_proven(u: dict) -> str:
    t2 = u.get("tiers", {}).get("T2") or {}
    if t2.get("status") == "PASS":
        return ""
    return (t2.get("reason") or t2.get("status") or "").replace("\n", " ")[:220]


def _report(path: str | None) -> dict:
    if path and Path(path).exists():
        return json.loads(Path(path).read_text())
    return {}


def build_ledger(p: Project) -> dict:
    st = p.state()
    order = MigrationOrder.from_dict(json.loads((p.plan_dir / "order.json").read_text()))
    facts = KbFacts(p.kb, p.source)
    packages = {}
    paragraphs: dict[str, dict] = {}
    for w in order.packages:
        s = st["packages"].get(w.id, {})
        entry = {"status": s.get("status", w.status), "programs": w.programs, "module": w.module, "wave": w.wave,
                 "reason": s.get("reason", w.reason), "attempts": s.get("attempts"), "commit": s.get("commit"),
                 "lane": w.lane, "lane_reason": w.lane_reason}
        ev_path = p.migrated / "verification" / f"{w.id}.json"
        if entry["status"] == "merged" and ev_path.exists():
            ev = json.loads(ev_path.read_text())
            entry["counterexamples"] = ev.get("counterexamples", [])
            entry["review"] = ev.get("review")
            entry["usage"] = ev.get("usage")
            entry["test_failures"] = ev.get("test_failures", [])
            entry["qa"] = ev.get("qa")
            green = next((x for x in reversed(ev.get("submissions", [])) if x["verdict"] == "green"), None)
            rep = _report(green and green.get("report"))
            for u in rep.get("units", []):
                t1 = u.get("tiers", {}).get("T1") or {}
                paragraphs[u["id"]] = {"program": u["program"], "level": unit_level(u), "why_not_proven": why_not_proven(u),
                                       "t1_cases": t1.get("cases_run"), "package": w.id}
        packages[w.id] = entry
    merged_programs = {pr for w in order.packages if packages[w.id]["status"] == "merged" for pr in w.programs}
    programs = {}
    for w in order.packages:
        for pr in w.programs:
            levels = Counter(v["level"] for v in paragraphs.values() if v["program"] == pr)
            callees = facts.calls(pr)
            programs[pr] = {"package": w.id, "status": packages[w.id]["status"], "levels": dict(levels),
                            "lane": w.lane, "lane_reason": w.lane_reason,
                            "calls": callees, "composed": bool(callees) and all(c in merged_programs for c in callees)
                            and pr in merged_programs}
    modules = {}
    for m, wps in order.modules.items():
        ms = st.get("modules", {}).get(m, {})
        lv = Counter(v["level"] for v in paragraphs.values() if packages[v["package"]]["module"] == m)
        modules[m] = {"packages": wps, "gate": ms.get("status"), "complete": ms.get("complete"),
                      "gate_summary": ms.get("summary"), "levels": dict(lv)}
    totals = Counter(v["level"] for v in paragraphs.values())
    lanes = {lane: {"packages": sum(1 for w in order.packages if w.lane == lane),
                    "merged": sum(1 for w in order.packages if w.lane == lane and packages[w.id]["status"] == "merged")}
             for lane in ("verified", "tests")}
    ledger = {"kb_version": facts.version, "totals": {lv: totals.get(lv, 0) for lv in LEVELS}, "lanes": lanes,
              "packages": packages, "programs": programs, "modules": modules, "paragraphs": paragraphs}
    (p.root / "ledger.json").write_text(json.dumps(ledger, indent=2, default=str))
    return ledger


def _pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}%" if d else "-"


def render_report(p: Project, ledger: dict) -> str:
    overlay = Overlay(p.root / "kb_overlay", ledger["kb_version"])
    llm = p.config["harness"]["llm"]
    llm_name = llm if isinstance(llm, str) else f"{llm.get('adapter')}:{llm.get('model', '')}"
    pk = ledger["packages"]
    by_status = Counter(v["status"] for v in pk.values())
    totals = ledger["totals"]
    n = sum(totals.values())
    cex = sum(len(v.get("counterexamples") or []) for v in pk.values())
    rounds = sum(len({c.get("sid") for c in v.get("counterexamples") or []}) for v in pk.values())
    tokens = [v.get("usage") or {} for v in pk.values()]
    L = ["# Migration report", "",
         f"Input `{p.config['run'].get('input', '?')}` -> `{p.migrated}` (branch `main`: verified code only). "
         f"Target {p.config['target']['language']} {p.config['target'].get('version', '')}. LLM `{llm_name}`"
         + (" (**replay**: reference translations played back by a deterministic stand-in, not a model)"
            if str(llm_name).startswith("replay") else "") + ".",
         f"KB `{ledger['kb_version'][:16]}`, overlay `{overlay.version()}`. Gate tier "
         f"`{p.config['gate']['required_tier']}`.", "",
         "## Summary", "",
         "| | |", "| --- | --- |",
         f"| Work packages | {len(pk)}: {', '.join(f'{k} {v}' for k, v in sorted(by_status.items()))} |",
         f"| Paragraphs verified | {n}: proven {totals['proven']} ({_pct(totals['proven'], n)}), bounded "
         f"{totals['bounded']} ({_pct(totals['bounded'], n)}), tested {totals['tested']} ({_pct(totals['tested'], n)}), "
         f"unchecked {totals['unchecked']} |",
         f"| Repair rounds (red submission with a counterexample, then fixed) | {rounds} ({cex} distinct failure signatures) |",
         f"| Lanes | verified (against GnuCOBOL): {ledger['lanes']['verified']['merged']}/"
         f"{ledger['lanes']['verified']['packages']} merged; tests (QA-written tests, no COBOL oracle): "
         f"{ledger['lanes']['tests']['merged']}/{ledger['lanes']['tests']['packages']} merged |",
         "| Module gates | " + ", ".join(f"{m}: {v['gate'] or 'not run'}" for m, v in ledger["modules"].items()) + " |",
         f"| LLM tokens | in {sum(t.get('tokens_in', 0) for t in tokens):,}, out {sum(t.get('tokens_out', 0) for t in tokens):,} |",
         "", "## What the levels mean", "",
         "- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded "
         "model checking, or deductive contracts).",
         "- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses "
         "allow, with loops unrolled to a bound.",
         "- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, "
         "random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in "
         "`ledger.json`). Testing is evidence, not proof.",
         "- A program is **composed** when every program it CALLs was verified first and its own tests ran against "
         "those verified callees on both sides (the COBOL oracle links the real callees).",
         "- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside "
         "the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. "
         "That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the "
         "COBOL's own output.", "",
         "## Modules", "", "| module | packages | gate | proven | bounded | tested |", "| --- | --- | --- | --- | --- | --- |"]
    for m, v in ledger["modules"].items():
        lv = v["levels"]
        L.append(f"| {m} | {len(v['packages'])} | {v['gate'] or 'not run'}{'' if v['complete'] in (True, None) else ' (partial)'} "
                 f"| {lv.get('proven', 0)} | {lv.get('bounded', 0)} | {lv.get('tested', 0)} |")
    L += ["", "## Programs", "", "| program | package | lane | status | proven/bounded/tested | calls | composed |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for pr, v in sorted(ledger["programs"].items()):
        lv = v["levels"]
        lane = "verified" if v["lane"] == "verified" else f"tests ({v['lane_reason']})"
        levels = f"{lv.get('proven', 0)}/{lv.get('bounded', 0)}/{lv.get('tested', 0)}" if v["lane"] == "verified" else "QA tests"
        L.append(f"| {pr} | {v['package']} | {lane.replace('|', '/')} | {v['status']} | {levels} | "
                 f"{', '.join(v['calls']) or '-'} | {'yes' if v['composed'] else '-'} |")
    L += ["", "## Counterexample-guided repair", ""]
    any_cex = False
    for wid, v in pk.items():
        for c in (v.get("counterexamples") or [])[:3]:
            any_cex = True
            ce = c.get("counterexample") or {}
            L.append(f"- **{wid}** {c.get('sid')}: {c['message'][:200]}  \n  inputs `{ce.get('inputs')}` "
                     f"expected `{ce.get('expected')}` actual `{ce.get('actual')}` -> fixed and re-verified")
    for wid, v in pk.items():
        for t in (v.get("test_failures") or [])[:2]:
            any_cex = True
            L.append(f"- **{wid}** {t.get('sid')} (tests lane, QA test): {t['message'].replace(chr(10), ' / ')[:240]} -> fixed, QA tests pass")
    if not any_cex:
        L.append("- No counterexamples: every package was green on its first submission.")
    rest = {k: v for k, v in pk.items() if v["status"] != "merged"}
    if rest:
        L += ["", "## Not merged", "", "| package | status | reason |", "| --- | --- | --- |"]
        L += [f"| {k} | {v['status']} | {(v.get('reason') or '').replace('|', '/')} |" for k, v in rest.items()]
    reviews = {k: v["review"] for k, v in pk.items() if v.get("review")}
    if reviews:
        L += ["", "## Reviewer notes (advisory)", ""]
        L += [f"- {k}: {r.get('verdict')}: {r.get('summary', '')[:300]}" for k, r in reviews.items()]
    findings = overlay.findings()
    notes = overlay.notes.all()
    L += ["", "## Knowledge base during the run", "",
          f"- Team notes: {len(notes)}" + "".join(f"\n  - {x['id']}: {x['text']}" for x in notes),
          f"- Agent findings: {len(findings)} (" + (", ".join(f"{k} {v}" for k, v in Counter(f["status"] for f in findings).items()) or "none") + ")"]
    for f in findings:
        if f["status"] in ("for_human", "rejected", "accepted"):
            L.append(f"  - {f['id']} [{f['status']}] {f['kind']} {f['subject']}: {f['detail'][:200]}"
                     + (f" ({f.get('resolution')})" if f.get("resolution") else ""))
    L += ["", f"Run state: `{p.state_path}`; events: `{p.runs / 'events.jsonl'}`; evidence per package: "
          f"`{p.migrated / 'verification'}`.", ""]
    return "\n".join(L)


def write_report(p: Project) -> Path:
    from .html import render_html
    ledger = build_ledger(p)
    out = p.root / "REPORT.md"
    out.write_text(render_report(p, ledger))
    (p.root / "REPORT.html").write_text(render_html(p, ledger))
    return out
