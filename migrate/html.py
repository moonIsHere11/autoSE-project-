"""REPORT.html: a self-contained dashboard of a run (no external assets), rendered from the ledger and state."""
from __future__ import annotations

import html
import json
from collections import Counter

from planner.ordering import MigrationOrder

from .project import Project

CSS = """
:root{--bg:#f7f7f5;--card:#fff;--ink:#1d1d1f;--mute:#6b6b70;--line:#e3e3e0;--proven:#1f7a4d;--bounded:#3a8fd6;
--tested:#c9a227;--unchecked:#b9b9b9;--red:#c0392b;--green:#1f7a4d;--amber:#b7791f}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--card:#1d1d20;--ink:#ececf0;--mute:#9a9aa2;--line:#2c2c31;
--unchecked:#55555c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,
Segoe UI,Roboto,sans-serif}main{max-width:1100px;margin:0 auto;padding:28px 16px 60px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 12px}.sub{color:var(--mute);margin:0 0 20px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.card .k{color:var(--mute);font-size:13px}.card .v{font-size:26px;font-weight:650}
.bar{display:flex;height:12px;border-radius:6px;overflow:hidden;background:var(--line);min-width:120px}
.bar span{display:block;height:100%}.proven{background:var(--proven)}.bounded{background:var(--bounded)}
.tested{background:var(--tested)}.unchecked{background:var(--unchecked)}
.legend{display:flex;gap:16px;flex-wrap:wrap;color:var(--mute);font-size:13px;margin:8px 0}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px}
.waves{display:flex;gap:12px;overflow-x:auto;padding-bottom:6px}.wave{min-width:190px;flex:1}
.wave h3{font-size:13px;color:var(--mute);margin:0 0 8px;font-weight:600;text-transform:uppercase;letter-spacing:.04em}
.wp{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--unchecked);border-radius:8px;
padding:8px 10px;margin-bottom:8px;font-size:13px}.wp b{font-size:14px}.wp.merged{border-left-color:var(--green)}
.wp.failed{border-left-color:var(--red)}.wp.blocked,.wp.skipped{border-left-color:var(--amber)}
.wp .m{color:var(--mute)}table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);
border-radius:12px;overflow:hidden;font-size:14px}th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);
vertical-align:top}th{color:var(--mute);font-weight:600;font-size:13px}tr:last-child td{border-bottom:none}
.pill{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:600;border:1px solid}
.pill.green{color:var(--green)}.pill.red{color:var(--red)}.pill.amber{color:var(--amber)}
.cex{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin-bottom:10px}
code{font:12.5px ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--line);padding:1px 5px;border-radius:4px}
.flow{display:flex;gap:6px;flex-wrap:wrap;align-items:center;color:var(--mute);font-size:13px;margin-bottom:6px}
.flow span{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:3px 8px;color:var(--ink)}
@media (max-width:600px){th:nth-child(n+4),td:nth-child(n+4){display:none}}
"""
LEVELS = ("proven", "bounded", "tested", "unchecked")


def e(x) -> str:
    return html.escape(str(x if x is not None else ""))


def bar(levels: dict) -> str:
    total = sum(levels.get(k, 0) for k in LEVELS)
    if not total:
        return '<div class="bar"></div>'
    parts = "".join(f'<span class="{k}" style="width:{100 * levels.get(k, 0) / total:.1f}%" title="{k}: '
                    f'{levels.get(k, 0)}"></span>' for k in LEVELS if levels.get(k))
    return f'<div class="bar">{parts}</div>'


def pill(status) -> str:
    cls = {"green": "green", "merged": "green", "red": "red", "failed": "red", "error": "red"}.get(status, "amber")
    return f'<span class="pill {cls}">{e(status or "not run")}</span>'


def render_html(p: Project, ledger: dict) -> str:
    order = MigrationOrder.from_dict(json.loads((p.plan_dir / "order.json").read_text()))
    pk = ledger["packages"]
    totals = ledger["totals"]
    n = sum(totals.values())
    statuses = Counter(v["status"] for v in pk.values())
    cex = [(wid, c) for wid, v in pk.items() for c in (v.get("counterexamples") or [])]
    llm = p.config["harness"]["llm"]
    llm_name = llm if isinstance(llm, str) else f"{llm.get('adapter')}:{llm.get('model', '') or ''}"
    replay = str(llm_name).startswith("replay")
    out = [f"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,"
           f"initial-scale=1'><title>Migration Run Report</title><style>{CSS}</style></head><body><main>",
           "<h1>COBOL &rarr; Java migration run</h1>",
           f"<p class=sub>{e(p.config['run'].get('input', ''))} &rarr; <code>migrated/</code> (main = verified code "
           f"only) &middot; engineers: <code>{e(llm_name)}</code>{' (replay stand-in, not a model)' if replay else ''}"
           f" &middot; gate tier <code>{e(p.config['gate']['required_tier'])}</code></p>",
           '<div class=flow><span>COBOL</span>&rarr;<span>KB (Phase 0 + notes)</span>&rarr;<span>plan: modules + '
           'leaf-first waves</span>&rarr;<span>engineer per package, own worktree</span>&rarr;<span>verifier gate '
           '(differential + model checking)</span>&rarr;<span>merge to main</span>&rarr;<span>module gate</span></div>',
           "<div class=cards>",
           f"<div class=card><div class=k>Work packages merged</div><div class=v>{statuses.get('merged', 0)}"
           f"<span style='font-size:15px;color:var(--mute)'> / {len(pk)}</span></div></div>",
           f"<div class=card><div class=k>Paragraphs with a proof</div><div class=v>{totals['proven'] + totals['bounded']}"
           f"<span style='font-size:15px;color:var(--mute)'> / {n}</span></div></div>",
           f"<div class=card><div class=k>Counterexample repair rounds</div><div class=v>"
           f"{len({(w, c.get('sid')) for w, c in cex})}</div></div>",
           f"<div class=card><div class=k>Module gates green</div><div class=v>"
           f"{sum(1 for m in ledger['modules'].values() if m['gate'] == 'green')}"
           f"<span style='font-size:15px;color:var(--mute)'> / {len(ledger['modules'])}</span></div></div>",
           "</div>", "<h2>Verification levels (all paragraphs)</h2>", bar(totals),
           "<div class=legend>" + "".join(f"<span><i class={k}></i>{k} {totals[k]}</span>" for k in LEVELS) + "</div>",
           "<p class=sub>proven: every input of the domain (exhaustive / complete bound / contracts) &middot; bounded: "
           "JBMC equivalence for every PIC-domain state up to a loop bound &middot; tested: differential testing "
           "against GnuCOBOL (no proof possible: I/O, division, strings; reasons in ledger.json)</p>",
           f"<p class=sub>Lanes: verified {ledger['lanes']['verified']['merged']}/{ledger['lanes']['verified']['packages']}"
           f" merged (judged against GnuCOBOL) &middot; tests {ledger['lanes']['tests']['merged']}/"
           f"{ledger['lanes']['tests']['packages']} merged (QA-written tests; the verifier cannot run them)</p>",
           "<h2>Waves (callees first)</h2><div class=waves>"]
    for i, wave in enumerate(order.waves, 1):
        out.append(f"<div class=wave><h3>Wave {i}</h3>")
        for wid in wave:
            v = pk.get(wid, {})
            extra = f"{v.get('attempts')} submission(s)" if v.get("attempts") else e(v.get("reason", ""))[:80]
            if v.get("lane") == "tests":
                extra += f" &middot; <i>tests lane</i>: {e(v.get('lane_reason'))[:60]}"
            out.append(f"<div class='wp {e(v.get('status'))}'><b>{e(wid)}</b><br><span class=m>{e(v.get('module'))} "
                       f"&middot; {e(v.get('status'))} &middot; {extra}</span></div>")
        out.append("</div>")
    rest = [(k, v) for k, v in pk.items() if v["status"] in ("blocked",) and not v.get("wave")]
    if rest:
        out.append("<div class=wave><h3>Not migrated</h3>" + "".join(
            f"<div class='wp {e(v['status'])}'><b>{e(k)}</b><br><span class=m>{e(v['status'])}: {e(v.get('reason'))}"
            f"</span></div>" for k, v in rest) + "</div>")
    out.append("</div><h2>Modules</h2><table><tr><th>module</th><th>gate</th><th>levels</th><th>packages</th></tr>")
    for m, v in ledger["modules"].items():
        out.append(f"<tr><td>{e(m)}</td><td>{pill(v['gate'])}</td><td>{bar(v['levels'])}</td>"
                   f"<td>{e(', '.join(v['packages']))}</td></tr>")
    out.append("</table><h2>Programs</h2><table><tr><th>program</th><th>status</th><th>levels</th><th>calls</th>"
               "<th>composed</th></tr>")
    for pr, v in sorted(ledger["programs"].items()):
        levels = bar(v["levels"]) if v.get("lane", "verified") == "verified" else \
            f"<span class=m>tests lane: {e(v.get('lane_reason'))}</span>"
        out.append(f"<tr><td><b>{e(pr)}</b></td><td>{pill(v['status'])}</td><td>{levels}</td>"
                   f"<td>{e(', '.join(v['calls']) or '-')}</td><td>{'yes' if v['composed'] else '-'}</td></tr>")
    out.append("</table><h2>Counterexample-guided repair</h2>")
    if not cex:
        out.append("<p class=sub>No counterexamples: every package was green on its first submission.</p>")
    for wid, c in cex:
        ce = c.get("counterexample") or {}
        out.append(f"<div class=cex><b>{e(wid)}</b> <span class=m>{e(c.get('sid'))}</span><br>{e(c['message'][:260])}"
                   f"<br>inputs <code>{e(ce.get('inputs'))}</code> expected <code>{e(ce.get('expected'))}</code> "
                   f"actual <code>{e(ce.get('actual'))}</code> &rarr; fixed, re-verified, merged</div>")
    out.append("</main></body></html>")
    return "\n".join(out)
