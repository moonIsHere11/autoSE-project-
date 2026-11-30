"""fe.py DIR [--json OUT]: run the verifier's COBOL front end over DIR, like Pipeline.cobol_frontend.

Per program: parse ok, out_of_scope, nondeterminism, ACCEPT sources, files (mode/organization/dynamic),
static callees, call problems, subprogram, IR lowering ok."""
import json
import sys
import tempfile
from pathlib import Path

from verifier.cobol import analysis, ir
from verifier.cobol.calls import CallGraph, is_subprogram
from verifier.cobol.lexer import tokenize
from verifier.cobol.parser import parse_source
from verifier.cobol.preprocess import find_cobol_sources, preprocess_all
from verifier.config import load_config
from verifier.sandbox.docker_runner import DockerRunner
from verifier.sandbox.limits import SandboxLimits

root = Path(sys.argv[1]).resolve()
cfg = load_config(None)
runner = DockerRunner(cfg.image, SandboxLimits.from_config(cfg.limits))
sources = find_cobol_sources(root, cfg.cobol)
with tempfile.TemporaryDirectory() as cache:
    pre = preprocess_all(runner, cfg.cobol, root, sources, Path(cache))
rows, progs, files = [], [], {}
for rel in sources:
    p = pre[rel]
    if not p.ok:
        rows.append({"file": rel, "error": "cobc -E: " + p.diagnostics.strip()[:300]})
        continue
    try:
        toks = tokenize(p.lines)
        ps = parse_source(toks, rel)
    except Exception as exc:  # noqa
        rows.append({"file": rel, "error": f"parse: {exc}"[:300]})
        continue
    for prog in ps:
        progs.append(prog)
        files[prog.program_id] = rel
cg = CallGraph(progs)
for prog in progs:
    ch = analysis.channels(prog)
    cl = cg.closure(prog.program_id)
    try:
        ir.lower_program(prog)
        irok = True
    except Exception as exc:  # noqa
        irok = f"{type(exc).__name__}: {exc}"[:200]
    rows.append({
        "file": files[prog.program_id], "program": prog.program_id,
        "out_of_scope": analysis.out_of_scope(prog),
        "nondet": analysis.nondeterminism(prog),
        "accepts": sorted({a.source + ("(loop)" if a.in_loop else "") for a in ch.accepts}),
        "files": [f"{f.select.name}:{'/'.join(sorted(f.modes))}:{f.select.organization}" + (":DYNAMIC" if f.dynamic else "")
                  for f in ch.files],
        "callees": cl.callees, "call_problem": cl.problem(),
        "subprogram": is_subprogram(prog), "ir": irok,
    })
for r in rows:
    print(json.dumps(r))
if len(sys.argv) > 3 and sys.argv[2] == "--json":
    Path(sys.argv[3]).write_text(json.dumps(rows, indent=1))
