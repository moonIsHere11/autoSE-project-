"""smoke.py DIR OUTJSON [stdin-file]: verifier front end + GnuCOBOL build + trivial run for every program in DIR.

Mirrors the verifier: per-file format detection and flags (cfg.cobol.flags), main programs linked with their
static callees (`cobc -x main callee...`), subprograms built through the verifier's own generated driver.
Each executable is run once (timeout 20 s) with a trivial stdin (default: 50 lines of "0") in a scratch copy of
DIR (so data files shipped in the repo are visible under their ASSIGN names when they match); missing input
files are created empty.
"""
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from verifier.cobol import analysis, ir
from verifier.cobol.calls import CallGraph, is_subprogram
from verifier.cobol.driver import make_driver
from verifier.cobol.lexer import tokenize
from verifier.cobol.parser import parse_source
from verifier.cobol.preprocess import copy_dirs, find_cobol_sources, preprocess_all
from verifier.config import load_config
from verifier.sandbox.docker_runner import DockerRunner
from verifier.sandbox.limits import SandboxLimits

IMAGE = "cobol-verifier-toolchain:0.1.0"
root = Path(sys.argv[1]).resolve()
out_json = Path(sys.argv[2])
stdin_text = Path(sys.argv[3]).read_text() if len(sys.argv) > 3 else "0\n" * 50
cfg = load_config(None)
runner = DockerRunner(cfg.image, SandboxLimits.from_config(cfg.limits))
sources = find_cobol_sources(root, cfg.cobol)
with tempfile.TemporaryDirectory() as cache:
    pre = preprocess_all(runner, cfg.cobol, root, sources, Path(cache))
incs = copy_dirs(root, cfg.cobol, sources)
progs, pres, errors = [], {}, []
for rel in sources:
    p = pre[rel]
    if not p.ok:
        errors.append({"file": rel, "error": "cobc -E: " + p.diagnostics.strip()[:400]})
        continue
    try:
        for prog in parse_source(tokenize(p.lines), rel):
            progs.append(prog)
            pres[prog.program_id] = p
    except Exception as exc:  # noqa
        errors.append({"file": rel, "error": f"parse: {exc}"[:400]})
cg = CallGraph(progs)
taken = {p.program_id for p in progs}


def sh(cmd, cwd, stdin=None, timeout=300):
    full = ["docker", "run", "--rm", "-i", "--network", "none", "-u", f"{_uid()}", "-v", f"{cwd}:/src", "-w", "/src",
            IMAGE, "bash", "-c", cmd]
    try:
        r = subprocess.run(full, input=stdin, capture_output=True, text=True, timeout=timeout, errors="replace")
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return "TIMEOUT", "", ""


def _uid():
    import os
    return f"{os.getuid()}:{os.getgid()}"


rows = list(errors)
for prog in progs:
    pid = prog.program_id
    p = pres[pid]
    ch = analysis.channels(prog)
    cl = cg.closure(pid)
    row = {"file": p.source_rel, "program": pid, "out_of_scope": analysis.out_of_scope(prog),
           "nondet": analysis.nondeterminism(prog), "call_problem": cl.problem(), "callees": cl.callees,
           "subprogram": is_subprogram(prog), "format": p.format, "flags": p.flags,
           "accepts": sorted({a.source + ("(loop)" if a.in_loop else "") for a in ch.accepts}),
           "files": [f"{f.select.name}:{'/'.join(sorted(f.modes))}:{f.select.organization}:{f.path}"
                     + (":DYNAMIC" if f.dynamic else "") for f in ch.files]}
    try:
        ir.lower_program(prog)
        row["ir"] = True
    except Exception as exc:  # noqa
        row["ir"] = f"{type(exc).__name__}: {exc}"[:200]
    in_scope = (not row["out_of_scope"] and not row["call_problem"] and row["ir"] is True
                and not any(f.endswith(":DYNAMIC") for f in row["files"]))
    row["in_scope_frontend"] = in_scope
    with tempfile.TemporaryDirectory(dir=Path(sys.argv[2]).parent) as tmp:
        work = Path(tmp) / "w"
        shutil.copytree(root, work)
        main_rel = p.source_rel
        if row["subprogram"]:
            spec = make_driver(prog, set(taken))
            if isinstance(spec, str):
                row["driver"] = spec
                row["build"] = "n/a (no driver)"
                rows.append(row)
                continue
            (work / spec.source_rel).write_text(spec.text, "latin-1")
            main_rel = spec.source_rel
            row["driver"] = "ok"
        links = [p.source_rel] if row["subprogram"] else []
        links += [pres[c].source_rel for c in cl.callees if c in pres]
        links = [x for i, x in enumerate(links) if x not in links[:i] and x != main_rel]
        flags = " ".join(shlex.quote(f) for f in p.flags)
        inc = " ".join(f"-I {shlex.quote(d)}" for d in incs)
        srcs = " ".join(shlex.quote(s) for s in [main_rel, *links])
        cmd = f"cobc -x {flags} {inc} -o /src/__smoke.exe {srcs}"
        row["build_cmd"] = cmd
        rc, so, se = sh(cmd, work)
        row["build"] = "OK" if rc == 0 else f"FAIL: {(so + se).strip()[:600]}"
        row["build_warnings"] = (so + se).count("warning")
        if rc != 0:
            rows.append(row)
            continue
        for f in ch.files:
            if f.is_input and f.path and not f.dynamic:
                target = work / f.path
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("")
        rc, so, se = sh("timeout 20 ./__smoke.exe; echo \"__EXIT=$?\"", work, stdin=stdin_text, timeout=120)
        ex = so.rsplit("__EXIT=", 1)[-1].strip() if "__EXIT=" in so else str(rc)
        row["run_exit"] = ex
        row["run_terminated"] = ex != "124" and rc != "TIMEOUT"
        row["run_stdout_head"] = so.rsplit("__EXIT=", 1)[0][:300]
        row["run_stderr_head"] = se[:300]
    rows.append(row)
out_json.write_text(json.dumps(rows, indent=1))
for r in rows:
    if "error" in r:
        print(f"ERROR   {r['file']}: {r['error'][:120]}")
        continue
    print(f"{'IN ' if r['in_scope_frontend'] else 'OUT'} {r['program']:22s} {r['file']:28s} sub={int(r['subprogram'])} "
          f"build={r['build'][:60]!r} driver={r.get('driver', '-')[:50]!r} exit={r.get('run_exit', '-')} "
          f"oos={r['out_of_scope']} callp={(r['call_problem'] or '')[:50]} ir={r['ir'] if r['ir'] is not True else 'ok'}")
