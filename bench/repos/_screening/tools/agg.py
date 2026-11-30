import json, sys
from pathlib import Path

def ok(r):
    return ("error" not in r and not r["out_of_scope"] and not r["call_problem"]
            and r["ir"] is True and not any(f.endswith(":DYNAMIC") for f in r["files"]))

def loc(path):
    try:
        t = Path(path).read_text(errors="replace")
    except Exception:
        return 0
    return sum(1 for l in t.splitlines() if l.strip() and not (len(l) > 6 and l[6] in "*/"))

base = Path(sys.argv[1]); src = Path(sys.argv[2]) if len(sys.argv) > 2 else None
for f in sorted(base.glob("*.jsonl")):
    rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    good = [r for r in rows if ok(r)]
    progs = [r for r in rows if "program" in r]
    l = sum(loc(src / f.stem / r["file"]) for r in good) if src else 0
    edges = sum(len(r["callees"]) for r in good)
    filesio = sum(1 for r in good if r["files"])
    why = {}
    for r in rows:
        if ok(r):
            continue
        k = (r.get("error", "")[:40] or ",".join(r["out_of_scope"]) or (r["call_problem"] or "")[:60]
             or ("ir" if r["ir"] is not True else "") or "dynamic file")
        why[k] = why.get(k, 0) + 1
    if rows:
        print(f"{f.stem:55s} units={len(rows):3d} progs={len(progs):3d} ok={len(good):3d} okLOC={l:6d} edges={edges:3d} fileIO={filesio:2d} | {dict(list(why.items())[:3])}")
