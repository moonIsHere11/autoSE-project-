"""Bug injection ("mutation testing") of a tests-lane run: do the QA tests actually catch bugs?

    python3 test/mutation.py RUN_DIR OUT.json [--per-program 12] [--workers 6] [--seed 0]

RUN_DIR is a harness run directory (out/ablation/REPO/ARM/rN). For every merged tests-lane program, small faults are
injected into its Java class one at a time (flip a comparison, == to !=, + to -, && to ||, change an integer literal,
flip a boolean return), only that class is recompiled, and only that program's own QA test is run, exactly as the
tests-lane gate runs it (JDK 17 in the toolchain image). A mutant is

    caught    the test fails (non-zero exit, or times out: an infinite loop is a visible fault)
    survived  the test still passes
    invalid   the mutated class does not compile (not counted)

Kill rate = caught / (caught + survived), also split into logic faults (operators) and literal changes (int+1, the noisy
operator: buffer sizes and offsets are often harmless). It is a LOWER BOUND on test strength: some mutants are equivalent to the
original or sit in code no test could reach, and a mutant that survives is not necessarily a missed real bug. It is
still the only measure of the gate's strength that does not depend on the model that wrote both code and tests.
"""
import argparse
import json
import random
import re
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from migrate import jdk  # noqa: E402
from migrate.gate import pascal  # noqa: E402

OPS = [  # (name, regex on the masked line, replacement)
    ("eq->ne", r"(?<![=!<>])==(?!=)", "!="),
    ("ne->eq", r"!=", "=="),
    ("lt->le", r"(?<=\s)<(?=\s)", "<="),
    ("gt->ge", r"(?<=\s)>(?=\s)", ">="),
    ("le->lt", r"(?<=\s)<=(?=\s)", "<"),
    ("ge->gt", r"(?<=\s)>=(?=\s)", ">"),
    ("plus->minus", r"(?<=\s)\+(?=\s)", "-"),
    ("minus->plus", r"(?<=\s)-(?=\s)", "+"),
    ("and->or", r"&&", "||"),
    ("or->and", r"\|\|", "&&"),
    ("true->false", r"\breturn true;", "return false;"),
    ("false->true", r"\breturn false;", "return true;"),
    ("int+1", r"(?<![\w.\]\"])\d+(?![\w.\"])", None),  # replaced by value+1
]


def mask(src: str) -> str:
    """Same length as src, with comments, string and char literals blanked, so operators are only found in code."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in src[i:j])); i = j
        elif c in "\"'":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(c + " " * (j - i - 2) + c if j - i >= 2 else c); i = j
        else:
            out.append(c); i += 1
    return "".join(out)


def sites(src: str):
    """All mutation sites: (op, start, end, replacement, line number)."""
    masked = mask(src)
    res = []
    for ln, (line, mline) in enumerate(zip(src.split("\n"), masked.split("\n")), 1):
        if re.match(r"\s*(import|package|@)", mline):
            continue
        base = sum(len(x) + 1 for x in src.split("\n")[:ln - 1])
        for name, rx, rep in OPS:
            for m in re.finditer(rx, mline):
                r = rep if rep is not None else str(int(m.group(0)) + 1)
                res.append((name, base + m.start(), base + m.end(), r, ln))
    return res


def apply(src: str, site) -> str:
    _, a, b, r, _ = site
    return src[:a] + r + src[b:]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run"); ap.add_argument("out")
    ap.add_argument("--per-program", type=int, default=12)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    run = Path(a.run).resolve()
    tree = run / "migrated"
    ledger = json.loads((run / "ledger.json").read_text())
    merged = sorted(p for p, v in ledger["programs"].items() if v["status"] == "merged" and v.get("lane") == "tests")

    work = Path(tempfile.mkdtemp(prefix="mutation-", dir=str(Path(a.out).resolve().parent)))
    shutil.copytree(tree / "src", work / "src")
    rel = lambda f: str(f.relative_to(work))  # noqa: E731
    main_files = [rel(f) for f in (work / "src" / "main").rglob("*.java")]
    kit = [rel(f) for f in (work / "src" / "test" / "java" / "testkit").glob("*.java")]
    tests = {}
    for p in merged:
        cls = pascal(p)
        found = [f for f in (work / "src" / "main").rglob(f"{cls}.java")]
        if not found:
            continue
        tdir = work / str(found[0].parent.relative_to(work)).replace("src/main/java", "src/test/java", 1)
        tests[p] = (found[0], sorted(tdir.glob(f"{cls}*Test.java")))
    all_tests = [rel(t) for _, ts in tests.values() for t in ts]
    r = jdk.javac(work, main_files + kit + all_tests, "classes")
    if r.returncode != 0:
        print("baseline does not compile:\n" + (r.stdout + r.stderr)[:2000]); return 2

    def run_test(t: Path, cp: list[str]):
        fqcn = ".".join(t.relative_to(work / "src" / "test" / "java").with_suffix("").parts)
        return jdk.java(work, cp, fqcn, timeout=60)

    rng = random.Random(a.seed)
    jobs, per = [], {}
    for p, (src_file, ts) in tests.items():
        if not ts:
            continue
        base_ok = all(run_test(t, ["classes"]).returncode == 0 for t in ts)
        per[p] = {"baseline_passes": base_ok, "caught": 0, "survived": 0, "invalid": 0, "survivors": []}
        if not base_ok:
            continue
        src = src_file.read_text(errors="replace")
        ss = sites(src)
        rng.shuffle(ss)
        for k, s in enumerate(ss[:a.per_program]):
            jobs.append((p, src_file, ts, src, s, k))

    def do(job):
        p, src_file, ts, src, s, k = job
        mdir = work / "m" / f"{p}-{k}"
        target = mdir / "src" / src_file.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(apply(src, s))
        c = jdk.javac(work, [rel(target)], rel(mdir / "classes"), classpath=["classes"])
        if c.returncode != 0:
            return p, s, "invalid"
        for t in ts:
            if run_test(t, [rel(mdir / "classes"), "classes"]).returncode != 0:
                return p, s, "caught"
        return p, s, "survived"

    by_op = {}
    with ThreadPoolExecutor(a.workers) as ex:
        for p, s, verdict in ex.map(do, jobs):
            per[p][verdict] += 1
            by_op.setdefault(s[0], {"caught": 0, "survived": 0, "invalid": 0})[verdict] += 1
            if verdict == "survived":
                per[p]["survivors"].append({"op": s[0], "line": s[4]})
    caught = sum(v["caught"] for v in per.values())
    surv = sum(v["survived"] for v in per.values())
    def rate(ops):
        c = sum(by_op[o]["caught"] for o in by_op if o in ops)
        sv = sum(by_op[o]["survived"] for o in by_op if o in ops)
        return {"caught": c, "survived": sv, "kill_rate": round(c / (c + sv), 3) if c + sv else None}
    logic = [o for o in by_op if o != "int+1"]
    res = {"by_op": by_op, "logic_mutants": rate(logic), "literal_mutants": rate(["int+1"]), "run": str(run), "per_program_cap": a.per_program, "seed": a.seed, "programs": per,
           "caught": caught, "survived": surv, "invalid": sum(v["invalid"] for v in per.values()),
           "kill_rate": round(caught / (caught + surv), 3) if caught + surv else None}
    Path(a.out).write_text(json.dumps(res, indent=1))
    shutil.rmtree(work, ignore_errors=True)
    print(f"{len(per)} programs, {caught + surv} valid mutants: caught {caught}, survived {surv}, "
          f"invalid {res['invalid']}; kill rate {res['kill_rate']}; "
          f"logic faults {res['logic_mutants']}, literal changes {res['literal_mutants']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
