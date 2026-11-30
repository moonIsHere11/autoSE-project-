"""T1u for Python and Go: per-paragraph differential testing against the validated COBOL model.

Java's T1u runs random PIC-domain states through the emitted Java reference and the candidate method.
Python and Go have no reference emitter (and no T2b proof), so their unit-level reference is the COBOL IR
interpreter itself (`verifier.cobol.interp.run_paragraph`). The interpreter is only trusted after the
validation gate (a): it must reproduce GnuCOBOL byte for byte on every T1 case of the program
(`verifier.tiers.t2_gate.check_gate`). This is **testing** evidence (method `unit_differential`), never a proof.

Per unit (paragraph + its PERFORM closure):

1. IR eligibility (no I/O, GO TO, PERFORM THRU, sections), the validation gate, a target method;
2. every elementary field the closure touches is mapped to a candidate attribute/field with a checkable
   representation (Python: `int` scaled by 10^scale, `Decimal`, `str`; Go: integer types scaled, `string`);
   anything else is NOT_APPLICABLE with the exact reason (OCCURS tables are not loaded yet);
3. N random states go through the interpreter (in-process) and through a generated harness that runs the
   candidate method in the sandbox (Python: a driver module; Go: a `_test.go` file in a copy of the package);
4. any field that differs afterwards is a concrete counterexample: T1u FAIL, and the unit's T2b is FAIL
   with method `unit_differential (no model checker for <lang>)`, exactly like Java's T1u-before-JBMC path.
"""

from __future__ import annotations

import json
import random
import re
import shutil
import time
import zlib
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import TYPE_CHECKING, Any

from verifier.cobol import interp, ir
from verifier.langpacks.java.emit import _ancestors
from verifier.langpacks.java.jml import touched
from verifier.manifest import pascal, snake
from verifier.report.schema import (
    Counterexample,
    FailureSignature,
    FieldDiff,
    FieldValue,
    Scope,
    SourceRef,
    Status,
    TierResult,
    ToolInfo,
)
from verifier.sandbox.docker_runner import Mount

if TYPE_CHECKING:
    from verifier.cobol.datadiv import DataItem
    from verifier.pipeline import Pipeline, ProgramCtx

METHOD = "unit_differential"
MARK = "@@T1U "
MAX_STATES = 300
DOMAIN = ("random states in which each touched numeric field holds a value of its PIC and each alphanumeric "
          "field holds printable ASCII; reference = the COBOL IR interpreter, validated against GnuCOBOL")
_INT_TYPES = {"python": {"int"}, "go": {"int", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32",
                                         "uint64", "uint"}}
_STR_TYPES = {"python": {"str"}, "go": {"string"}}
_DEC_TYPES = {"python": {"Decimal", "decimal.Decimal"}, "go": set()}


class Unsupported(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class Slot:
    cobol: str
    attr: str
    kind: str  # int | dec | str
    digits: int
    scale: int
    signed: bool
    size: int
    key: str  # key in interp ParagraphResult.fields


# ---------------------------------------------------------------------------------------------
def run_t1u_model(pl: Pipeline, pc: ProgramCtx) -> dict[str, TierResult]:
    """T2b results per selected paragraph for Python/Go (T1u results go to pc.unit_tiers)."""
    lang = pl.req.lang
    paras = pc.selected_paragraphs
    try:
        irp = ir.lower_program(pc.program)
    except Exception as exc:  # our model failed, never the candidate
        return {p: TierResult.error(f"COBOL IR lowering failed: {exc}", METHOD) for p in paras}
    from verifier.tiers.t2_gate import check_gate

    gate: TierResult | None = None
    gate_done = False
    out: dict[str, TierResult] = {}
    budget = pl.cfg.t2.fast_budget_s if pl.req.mode == "fast" else pl.cfg.t2.full_budget_s
    start = time.monotonic()
    for para in paras:
        no_checker = _no_checker(lang)
        ip = irp.paragraph(para)
        if ip is None:
            out[para] = TierResult.not_applicable(f"paragraph {para} not in the IR", METHOD)
            continue
        if ip.t2_eligibility is not None:
            out[para] = TierResult.not_applicable(ip.t2_eligibility, METHOD)
            continue
        if time.monotonic() - start > budget:
            out[para] = TierResult.skipped(f"unit-level time budget ({budget:.0f} s, mode {pl.req.mode}) exhausted")
            continue
        if not gate_done:
            gate, gate_done = check_gate(pl, pc, irp), True
        if gate is not None:
            out[para] = gate
            continue
        try:
            t1u = _unit(pl, pc, irp, para)
        except _HarnessError as exc:  # our generated harness failed: a verifier problem, never a PASS
            t1u = TierResult.error(f"T1u harness: {exc.reason}", METHOD)
        except Unsupported as exc:
            out[para] = TierResult.not_applicable(exc.reason, METHOD)
            continue
        pc.unit_tiers.setdefault(para, {})["T1u"] = t1u
        if t1u.status == Status.FAIL:
            out[para] = TierResult(status=Status.FAIL, method=f"{METHOD} (no model checker for {lang})",
                                   reason="T1u found a concrete counterexample against the validated COBOL model",
                                   counterexamples=t1u.counterexamples, failure_signatures=t1u.failure_signatures)
        elif t1u.status == Status.ERROR:
            out[para] = t1u
        else:
            out[para] = no_checker
    return out


def _no_checker(lang: str) -> TierResult:
    if lang == "go":
        return TierResult.not_applicable("no mature model checker for Go (spec section 6, T2b.6); unit-level "
                                         "evidence is T1u against the validated COBOL model", "bounded_model_checking")
    return TierResult(status=Status.NOT_APPLICABLE, stub=True, method="symbolic_search",
                      reason="Python T2b (CrossHair against an emitted Python reference) not implemented; "
                      "unit-level evidence is T1u against the validated COBOL model")


# ---------------------------------------------------------------------------------------------
def _unit(pl: Pipeline, pc: ProgramCtx, irp: ir.IrProgram, para: str) -> TierResult:
    lang = pl.req.lang
    res = pc.resolved
    if res is None or res.type_sym is None:
        raise Unsupported("no target type for the program")
    method = res.units.get(para)
    loc = res.unit_locations.get(para)
    if not method or loc is None:
        raise Unsupported(f"no target method for paragraph {para} (manifest units / naming convention)")
    params = [p for p in loc.params if p.split(":")[0].strip() not in ("self", "cls")]
    if params:
        raise Unsupported(f"target method {method} takes parameters ({', '.join(params)})")
    closure = [para] + [p for p in ir.perform_closure(irp, para) if p != para]
    _check_constructs(irp, closure)
    slots = _slots(pc, irp, closure, lang)
    if not slots:
        raise Unsupported("the unit touches no data field")
    n = min(MAX_STATES, pl.cfg.t2.t1u_fast if pl.req.mode == "fast" else pl.cfg.t2.t1u_full)
    seed = pl.effective_seed ^ (zlib.crc32(b"t1u-model:" + para.encode()) & 0xFFFF)
    rng = random.Random(seed)
    states = [{s.cobol: _random_value(s, rng) for s in slots} for _ in range(n)]
    # ---- reference: the validated interpreter, in-process -------------------------------------
    expected: list[dict[str, Any] | None] = []
    for st in states:
        try:
            r = interp.run_paragraph(irp, para, values={s.cobol: _cobol_text(s, st[s.cobol]) for s in slots})
        except interp.CobolRuntimeError:
            expected.append(None)  # GnuCOBOL would stop: excluded, like T1
            continue
        except interp.InterpUnsupported as exc:
            raise Unsupported(f"the COBOL model cannot run {para}: {exc}") from exc
        expected.append({s.cobol: _model_value(s, r.fields.get(s.key)) for s in slots})
    # ---- candidate: generated harness in the sandbox ------------------------------------------
    t0 = time.monotonic()
    work = pl.req.out / "t1u" / pc.program.program_id / re.sub(r"[^A-Za-z0-9]", "_", para)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    lines = [json.dumps([st[s.cobol] for s in slots]) for st in states]
    (work / "cases.jsonl").write_text("\n".join(lines) + "\n", "utf-8")
    if lang == "python":
        actual, command = _run_python(pl, pc, work, method, slots, len(states))
    else:
        actual, command = _run_go(pl, pc, work, method, slots, len(states))
    dur = time.monotonic() - t0
    scope = Scope(level="unit", what=f"{para} (closure {', '.join(closure)}) vs {res.type_sym.name}.{method}: "
                  f"{', '.join(s.cobol for s in slots)}", domain=DOMAIN, inputs=f"{n} random states (seed {seed})",
                  oracle="COBOL IR interpreter (validated against GnuCOBOL on the program's T1 cases)",
                  tools=[ToolInfo(name=lang, version=str(pl.toolchain.get(lang, "?")))], commands=[command])
    bad: list[int] = []
    excluded = 0
    for i, (exp, act) in enumerate(zip(expected, actual, strict=True)):
        if exp is None:
            excluded += 1
            continue
        if act.get("error") or any(_differs(s, exp[s.cobol], act.get("out", {}).get(s.attr)) for s in slots):
            bad.append(i)
    run = n - excluded
    if not bad:
        return TierResult(status=Status.PASS, method=METHOD, scope=scope, cases_run=run, cases_failed=0,
                          cases_excluded=excluded, duration_s=dur)
    i = bad[0]
    cx = _counterexample(pc, para, method, loc, slots, states[i], expected[i] or {}, actual[i], work, lang)
    sig = FailureSignature(signature=cx.signature, kind="UNIT_STATE_MISMATCH", location=cx.signature.split(" ", 1)[1],
                           count=len(bad), severity=4, example_case=f"state #{i}", counterexample_id=cx.id)
    return TierResult(status=Status.FAIL, method=METHOD, scope=scope, cases_run=run, cases_failed=len(bad),
                      cases_excluded=excluded, duration_s=dur, counterexamples=[cx], failure_signatures=[sig])


def _check_constructs(irp: ir.IrProgram, closure: list[str]) -> None:
    """Constructs whose COBOL result on arbitrary random states is not meaningful evidence (same refusals as
    the Java reference emitter, so every language treats them alike)."""
    for name in closure:
        p = irp.paragraph(name)
        for s in p.walk() if p is not None else []:
            if isinstance(s, ir.Move) and isinstance(s.src, ir.Ref):
                src = s.src.item
                if src.pic is not None and src.pic.category != "numeric" and not src.children:
                    for d in s.dsts:
                        if d.item.pic is not None and d.item.pic.category == "numeric":
                            # random non-digit text in an X field is a state the program normally guards
                            # against; GnuCOBOL's de-editing of it is not what the unit is about
                            raise Unsupported(f"MOVE alphanumeric {src.name} to numeric {d.item.name} (de-editing)")


# ---------------------------------------------------------------------------------------------
def _slots(pc: ProgramCtx, irp: ir.IrProgram, closure: list[str], lang: str) -> list[Slot]:
    res = pc.resolved
    assert res is not None and res.type_sym is not None
    attrs = {f.name: f.type_text for f in res.type_sym.fields}
    out: list[Slot] = []
    used: dict[str, str] = {}
    redefined = {i.redefines.upper() for i in irp.program.all_items() if i.redefines}
    for name in sorted(touched(irp, closure)):
        if name.upper() == ir.RETURN_CODE_NAME:
            want = "return_code" if lang == "python" else "ReturnCode"
            if want not in attrs:
                raise Unsupported(f"RETURN-CODE is used by the unit but the target has no `{want}`")
            out.append(Slot("RETURN-CODE", want, "int", 9, 0, True, 4, "RETURN-CODE"))
            used[want] = "RETURN-CODE"
            continue
        item = irp.program.resolve(name)
        if item is None or item.children or item.level in (66, 88):
            continue
        if item.occurs_dims():
            raise Unsupported(f"{name} is in an OCCURS table (T1u for {lang} loads elementary fields only)")
        chain = [item, *_ancestors(item)]
        if any(x.redefines or x.name.upper() in redefined for x in chain):
            # its bytes alias another field: independent random values would be an impossible COBOL state
            raise Unsupported(f"{name} shares storage through REDEFINES (byte aliasing is not generated by T1u)")
        if item.section.upper().startswith("FILE"):
            # a record field is a view of the record area; candidates often keep the raw record instead
            raise Unsupported(f"{name} is a FILE SECTION record field (record-area state is not generated by T1u)")
        mapping = res.fields.get(name) or {}
        attr = str(mapping.get("target") or (snake(name) if lang == "python" else pascal(name)))
        if attr not in attrs:
            raise Unsupported(f"COBOL field {name} used by the unit has no target counterpart (`{attr}`)")
        if attr in used:
            raise Unsupported(f"COBOL fields {used[attr]} and {name} both map to `{attr}`")
        used[attr] = name
        out.append(_slot(item, attr, str(mapping.get("target_type") or attrs.get(attr) or ""), lang))
    return out


def _slot(item: DataItem, attr: str, ttype: str, lang: str) -> Slot:
    t = re.sub(r"\s+", "", ttype).removeprefix("Optional[").removesuffix("]")
    key = ".".join(reversed(item.path()))
    pic = item.pic
    if pic is None:
        raise Unsupported(f"{item.name} has no PICTURE")
    if pic.category == "numeric":
        if pic.scale < 0:
            raise Unsupported(f"{item.name} PIC {pic.raw} has P scaling (not generated by T1u yet)")
        if item.usage in ("COMP-5", "COMP-1", "COMP-2", "POINTER", "INDEX"):
            raise Unsupported(f"{item.name} USAGE {item.usage} is not generated by T1u")
        if t in _INT_TYPES[lang]:
            kind = "int"
        elif t in _DEC_TYPES[lang]:
            kind = "dec"
        else:
            raise Unsupported(f"{item.name} is `{t or '?'}` in the target; T1u checks integer-scaled or Decimal numerics")
        return Slot(item.name, attr, kind, pic.digits, pic.scale, pic.signed, item.size, key)
    if pic.category in ("alphanumeric", "alphabetic"):
        if t not in _STR_TYPES[lang]:
            raise Unsupported(f"{item.name} is `{t or '?'}` in the target; T1u checks `str`/`string` alphanumerics")
        return Slot(item.name, attr, "str", 0, 0, False, item.size, key)
    raise Unsupported(f"{item.name} PIC {pic.raw} ({pic.category}) is not generated by T1u")


def _random_value(s: Slot, rng: random.Random) -> int | str:
    if s.kind == "str":
        return "".join(chr(rng.choice([32, 32, rng.randint(48, 57), rng.randint(65, 90), rng.randint(33, 126)]))
                       for _ in range(s.size))
    lim = 10 ** s.digits
    lo = -(lim - 1) if s.signed else 0
    pick = rng.random()
    if pick < 0.15:
        return int(rng.choice([0, 1, lim - 1, lo]))
    if pick < 0.4:
        return rng.randint(max(lo, -1000), min(lim - 1, 1000))
    return rng.randint(lo, lim - 1)


def _cobol_text(s: Slot, v: int | str) -> str:
    if isinstance(v, str):
        return v
    return format(Decimal(v).scaleb(-s.scale), "f") if s.scale else str(v)


def _model_value(s: Slot, text: str | None) -> int | str | None:
    if text is None:
        return None
    if s.kind == "str":
        return text
    try:
        return int(Decimal(text.strip() or "0").scaleb(s.scale))
    except (InvalidOperation, ValueError):
        return None


def _differs(s: Slot, exp: int | str | None, act: Any) -> bool:
    if exp is None:
        return False  # the model could not decode the field: not evidence either way
    if s.kind == "str":
        return not isinstance(act, str) or act != exp
    if isinstance(act, dict) and "dec" in act:
        try:
            return int(Decimal(str(act["dec"])).scaleb(s.scale)) != exp
        except (InvalidOperation, ValueError):
            return True
    return not isinstance(act, int) or act != exp


# ---------------------------------------------------------------------------------------------
_PY_HARNESS = r'''
import io, json, sys
from decimal import Decimal
sys.path[:0] = __PATHS__
import importlib
mod = importlib.import_module(__MODULE__)
cls = mod
for _part in __CLASS__.split('.'):
    cls = getattr(cls, _part)
SLOTS = __SLOTS__
MARK = "@@T1U "

def make():
    for args in ((), (b"",), ("",), (None,)):
        try:
            return cls(*args)
        except TypeError:
            continue
    return cls.__new__(cls)

def enc(v):
    if isinstance(v, bool):
        return {"bad": repr(v)}
    if isinstance(v, (int, str)):
        return v
    if isinstance(v, Decimal):
        return {"dec": str(v)}
    return {"bad": type(v).__name__}

real = sys.stdout
for line in open(sys.argv[1], encoding="utf-8"):
    if not line.strip():
        continue
    vals = json.loads(line)
    sys.stdout = io.StringIO()
    try:
        obj = make()
        for (attr, kind, scale), v in zip(SLOTS, vals):
            setattr(obj, attr, Decimal(v).scaleb(-scale) if kind == "dec" else v)
        try:
            getattr(obj, __METHOD__)()
        except SystemExit:
            pass
        res = {"out": {attr: enc(getattr(obj, attr, None)) for attr, _k, _s in SLOTS}}
    except BaseException as exc:
        res = {"error": type(exc).__name__ + ": " + str(exc)[:200]}
    sys.stdout = real
    real.write(MARK + json.dumps(res) + "\n")
'''


def _run_python(pl: Pipeline, pc: ProgramCtx, work: Path, method: str, slots: list[Slot],
                n: int) -> tuple[list[dict[str, Any]], str]:
    res = pc.resolved
    assert res is not None and res.type_sym is not None
    m = re.search(r"PYTHONPATH=(\S+) python3 .* -m (\S+)", res.run_command or "")
    if m is None:
        raise Unsupported("cannot locate the program's Python module from its run command")
    paths = m.group(1).split(":")
    # The Python pack's program symbol is the *module* (its classes' members merged in); the object under
    # test is the class in that module that defines the unit's method.
    module = res.type_sym.qualified
    owner = _owner_type(pl, pc, method)
    if not owner.qualified.startswith(module + "."):
        raise Unsupported(f"{method} is defined in {owner.qualified}, outside module {module}")
    cls_name = owner.qualified[len(module) + 1:]
    src = (_PY_HARNESS.replace("__PATHS__", repr(paths)).replace("__MODULE__", repr(module))
           .replace("__CLASS__", repr(cls_name)).replace("__METHOD__", repr(method))
           .replace("__SLOTS__", repr([(s.attr, s.kind, s.scale) for s in slots])))
    (work / "t1u_harness.py").write_text(src, "utf-8")
    argv = ["python3", "-B", "/w/t1u_harness.py", "/w/cases.jsonl"]
    mounts = [Mount(work, "/w", True), Mount(pl.ws_target, "/tgt", True)]
    rd = pl.runtime_dir()
    if rd is not None:
        mounts.append(Mount(rd, "/opt/cobolrt", True))
    r = pl.runner.run(argv, mounts=mounts, workdir="/w", timeout_s=300)
    return _parse(r.stdout.decode("utf-8", errors="replace"), n, r.stderr), " ".join(argv)


def _owner_type(pl: Pipeline, pc: ProgramCtx, method: str) -> Any:
    """The class (Python) / struct (Go) that defines the unit's method. The packs' program symbol is the
    module (Python) or package (Go) with its members merged in, so the object type is looked up in the index:
    the indexed type in the program's directory that defines `method`."""
    res = pc.resolved
    assert res is not None and res.type_sym is not None
    prog_dir = Path(res.type_sym.file).parent
    owners = [t for t in (pl.index.types if pl.index is not None else [])
              if t.qualified != res.type_sym.qualified and Path(t.file).parent == prog_dir
              and any(x.name == method for x in t.methods)]
    if not owners:
        raise Unsupported(f"{method} is not a method of a class/struct next to {res.type_sym.file} "
                          "(T1u loads object state only)")
    return owners[0]


_GO_HARNESS = '''package main

import (
\t"bufio"
\t"encoding/json"
\t"fmt"
\t"os"
\t"testing"
)

func verifierT1uOne(vals []json.RawMessage) (res map[string]interface{}) {
\tdefer func() {
\t\tif r := recover(); r != nil {
\t\t\tres = map[string]interface{}{"error": fmt.Sprint("panic: ", r)}
\t\t}
\t}()
\tp := &__TYPE__{}
__SETS__
\tp.__METHOD__()
\tout := map[string]interface{}{}
__GETS__
\treturn map[string]interface{}{"out": out}
}

func TestVerifierT1u(t *testing.T) {
\tf, err := os.Open(os.Getenv("VERIFIER_T1U_CASES"))
\tif err != nil {
\t\tt.Fatal(err)
\t}
\tdefer f.Close()
\tsc := bufio.NewScanner(f)
\tsc.Buffer(make([]byte, 1<<20), 1<<24)
\tfor sc.Scan() {
\t\tvar vals []json.RawMessage
\t\tif err := json.Unmarshal(sc.Bytes(), &vals); err != nil {
\t\t\tt.Fatal(err)
\t\t}
\t\tb, _ := json.Marshal(verifierT1uOne(vals))
\t\tfmt.Fprintf(os.Stderr, "@@T1U %s\\n", b)
\t}
}
'''


def _run_go(pl: Pipeline, pc: ProgramCtx, work: Path, method: str, slots: list[Slot],
            n: int) -> tuple[list[dict[str, Any]], str]:
    res = pc.resolved
    assert res is not None and res.type_sym is not None
    rel_dir = str(Path(res.type_sym.file).parent).replace("\\", "/")
    rel_dir = "" if rel_dir == "." else rel_dir
    tgt = work / "tgt"
    shutil.copytree(pl.ws_target, tgt, ignore=shutil.ignore_patterns(".git"))
    mod_dir = tgt / rel_dir
    while not (mod_dir / "go.mod").exists() and mod_dir != tgt:
        mod_dir = mod_dir.parent
    if not (mod_dir / "go.mod").exists():
        raise Unsupported("no go.mod above the program's package")
    pkg_rel = (tgt / rel_dir).relative_to(mod_dir).as_posix()
    sets, gets = [], []
    for i, s in enumerate(slots):
        tmp = f"v{i}"
        gotype = "string" if s.kind == "str" else "int64"
        sets.append(f"\tvar {tmp} {gotype}\n\tif err := json.Unmarshal(vals[{i}], &{tmp}); err != nil {{\n"
                    f"\t\treturn map[string]interface{{}}{{\"error\": err.Error()}}\n\t}}\n"
                    f"\tp.{s.attr} = {'' if gotype == 'string' else '__T' + str(i) + '__'}({tmp})")
        gets.append(f"\tout[{json.dumps(s.attr)}] = p.{s.attr}")
    src = (_GO_HARNESS.replace("__TYPE__", _owner_type(pl, pc, method).name).replace("__METHOD__", method)
           .replace("__SETS__", "\n".join(sets)).replace("__GETS__", "\n".join(gets)))
    attrs = {f.name: re.sub(r"\s+", "", f.type_text) for f in res.type_sym.fields}
    for i, s in enumerate(slots):
        src = src.replace(f"__T{i}__", attrs.get(s.attr, "int64") or "int64")
    (tgt / rel_dir / "zz_verifier_t1u_test.go").write_text(src, "utf-8")
    from verifier.langpacks.go.pack import GO_ENV

    pkg = "./" + pkg_rel if pkg_rel not in ("", ".") else "."
    mod_rel = mod_dir.relative_to(tgt).as_posix()
    script = (f"cd /tgt/{'' if mod_rel == '.' else mod_rel} && VERIFIER_T1U_CASES=/w/cases.jsonl "
              f"go test -v -count=1 -run '^TestVerifierT1u$' {pkg} > /w/go_test.out 2>&1; echo rc=$? >> /w/go_test.out")
    mounts = [Mount(work, "/w", False), Mount(tgt, "/tgt", False)]
    rd = pl.runtime_dir()
    if rd is not None:
        mounts.append(Mount(rd, "/opt/cobolrt", True))
    env = dict(GO_ENV)
    pl.runner.run(["sh", "-c", script], mounts=mounts, env=env, workdir="/w", timeout_s=600)
    text = (work / "go_test.out").read_text("utf-8", errors="replace") if (work / "go_test.out").exists() else ""
    return _parse(text, n, text.encode()), f"go test -run TestVerifierT1u {pkg} (in a copy of the target)"


def _parse(text: str, n: int, stderr: bytes) -> list[dict[str, Any]]:
    out = [json.loads(ln[len(MARK):]) for ln in text.splitlines() if ln.startswith(MARK)]
    if len(out) != n:
        tail = stderr.decode("utf-8", errors="replace")[-600:]
        raise _HarnessError(f"harness produced {len(out)}/{n} results: {tail}")
    return out


class _HarnessError(Unsupported):
    """The generated harness failed (a verifier problem unless the candidate does not compile/import)."""


# ---------------------------------------------------------------------------------------------
def _counterexample(pc: ProgramCtx, para: str, method: str, loc: Any, slots: list[Slot], state: dict[str, Any],
                    exp: dict[str, Any], act: dict[str, Any], work: Path, lang: str) -> Counterexample:
    def show(s: Slot, v: Any) -> str:
        if v is None:
            return "?"
        if isinstance(v, dict):
            return str(v.get("dec", v))
        if s.kind == "str" or not isinstance(v, int):
            return repr(v) if s.kind == "str" else str(v)
        return format(Decimal(v).scaleb(-s.scale), "f") if s.scale else str(v)

    diffs: list[FieldDiff] = []
    if act.get("error"):
        diffs.append(FieldDiff(location=f"after {para}", field=None, expected="normal completion",
                               actual=str(act["error"])))
    else:
        for s in slots:
            a = act.get("out", {}).get(s.attr)
            if _differs(s, exp.get(s.cobol), a):
                diffs.append(FieldDiff(location=f"after {para}", field=s.cobol, expected=show(s, exp.get(s.cobol)),
                                       actual=show(s, a)))
    first = diffs[0].field or "exception"
    prog = pc.program.program_id
    return Counterexample(
        id=f"cx_{prog}_T1u_{re.sub(r'[^A-Za-z0-9]', '_', para)}", source_tier="T1u",
        signature=f"T1u_MISMATCH {prog}::{para}:{first}", inputs={"state": json.dumps(state), "origin": "random state"},
        input_fields=[FieldValue(field=s.cobol, value=show(s, state[s.cobol]), location=f"state before {para}")
                      for s in slots],
        expected={d.field or "result": d.expected for d in diffs}, actual={d.field or "result": d.actual for d in diffs},
        diffs=diffs, field_mapping={s.cobol: s.attr for s in slots},
        target_location=SourceRef(file=loc.file, line=loc.line, text=f"method {method}"),
        repro=f"re-run the harness in {work} ({lang}) on cases.jsonl; reference: interp.run_paragraph",
        confirmed_concretely=True)
