"""Static CALL graph between the programs of the COBOL directory (inter-program CALL support).

Only `CALL 'literal'` targets are resolved statically. A program's *link closure* is every program it
reaches through literal CALLs, transitively; the GnuCOBOL oracle of the program is built with the
sources of that closure linked in (`cobc -x main.cbl callee1.cbl ...`). A CALL whose target is not
defined in the directory, or a dynamic CALL (`CALL identifier`), cannot be linked: the program is
NOT_APPLICABLE for the tiers that run it, with the reason from `CallClosure.problem()`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from verifier.cobol.analysis import LiteralSeed, literal_seeds
from verifier.cobol.lexer import STR, WORD, Token
from verifier.cobol.syntax import Program


@dataclass(frozen=True)
class CallSite:
    target: str | None  # literal program name (upper case); None for a dynamic CALL
    text: str
    file: str
    line: int
    args: tuple[str | None, ...] = ()  # data name per USING position (None: literal/OMITTED/other)


_ARG_WORDS = {"BY", "REFERENCE", "CONTENT", "VALUE"}


def _using_args(toks: list[Token]) -> tuple[str | None, ...]:
    """Data names of the USING arguments, by position (approximate: used for input seeding only)."""
    words = [t.up for t in toks]
    if "USING" not in words:
        return ()
    out: list[str | None] = []
    i = words.index("USING") + 1
    while i < len(toks) and words[i] != "RETURNING":
        t = toks[i]
        if t.kind == WORD and t.up in _ARG_WORDS:
            i += 1
        elif t.kind == WORD and t.up in ("OF", "IN") and i + 1 < len(toks):
            i += 2  # qualifier of the previous argument
        elif t.text == "(":  # subscripts / reference modification of the previous argument
            depth = 0
            while i < len(toks):
                depth += {"(": 1, ")": -1}.get(toks[i].text, 0)
                i += 1
                if depth == 0:
                    break
        else:
            out.append(t.up if t.kind == WORD and t.up not in ("OMITTED", "ADDRESS", "LENGTH") else None)
            i += 1
    return tuple(out)


def call_sites(prog: Program) -> list[CallSite]:
    out: list[CallSite] = []
    for st in prog.walk_statements():
        if st.verb != "CALL":
            continue
        t = st.tokens[1] if len(st.tokens) > 1 else None
        target = t.value.strip().upper() if t is not None and t.kind == STR else None
        shown = f"CALL '{t.value}'" if t is not None and t.kind == STR else \
            f"CALL {t.text if t is not None and t.kind == WORD else '?'}"
        out.append(CallSite(target, shown, st.file, st.line, _using_args(st.tokens[2:])))
    return out


def is_subprogram(prog: Program) -> bool:
    """A program entered through CALL (PROCEDURE DIVISION USING / LINKAGE SECTION)."""
    return bool(prog.using) or bool(prog.linkage)


@dataclass
class CallClosure:
    program: str
    callees: list[str] = field(default_factory=list)  # transitive, discovery order, without `program`
    missing: list[CallSite] = field(default_factory=list)  # literal targets not defined in the directory
    dynamic: list[CallSite] = field(default_factory=list)
    recursive: list[str] = field(default_factory=list)  # programs that (transitively) CALL themselves

    def problem(self) -> str | None:
        """Why the program cannot be run with its callees linked in, or None."""
        if self.missing:
            s = self.missing[0]
            return (f"{s.text} at {s.file}:{s.line}: program {s.target} is not defined in the COBOL directory "
                    "(the GnuCOBOL oracle cannot be linked)")
        if self.dynamic:
            s = self.dynamic[0]
            return f"dynamic {s.text} at {s.file}:{s.line}: the CALL target is not known statically"
        if self.recursive:
            return f"recursive CALL of {self.recursive[0]} (GnuCOBOL rejects a CALL of an active program)"
        return None


class CallGraph:
    def __init__(self, programs: list[Program]) -> None:
        self.programs: dict[str, Program] = {}
        for p in programs:
            self.programs.setdefault(p.program_id, p)
        self.sites = {pid: call_sites(p) for pid, p in self.programs.items()}

    def calls(self, pid: str) -> bool:
        return bool(self.sites.get(pid))

    def closure(self, pid: str) -> CallClosure:
        cc = CallClosure(pid)
        seen = {pid}
        todo = [pid]
        while todo:
            cur = todo.pop(0)
            for s in self.sites.get(cur, []):
                if s.target is None:
                    cc.dynamic.append(s)
                elif s.target not in self.programs:
                    cc.missing.append(s)
                elif s.target not in seen:
                    seen.add(s.target)
                    cc.callees.append(s.target)
                    todo.append(s.target)
        cc.recursive = [p for p in [pid, *cc.callees] if p in self._reachable(p)]
        return cc

    def literal_seeds(self, pid: str, _active: frozenset[str] = frozenset()) -> list[LiteralSeed]:
        """The program's literal seeds plus its callees' seeds on LINKAGE items, mapped to the caller's
        USING arguments (e.g. FEECALC tests `L-TIER = "P"` and BILLRUN passes WS-TIER as L-TIER:
        WS-TIER is seeded with "P"). Only steers T1 input generation."""
        prog = self.programs[pid]
        seeds = list(literal_seeds(prog))
        for s in self.sites.get(pid, []):
            callee = self.programs.get(s.target) if s.target is not None else None
            if callee is None or s.target in _active or s.target == pid:
                continue
            inner = self.literal_seeds(callee.program_id, _active | {pid})
            for param, arg in zip(callee.using, s.args, strict=False):
                if arg is None:
                    continue
                seeds.extend(LiteralSeed(arg, ls.value, ls.kind) for ls in inner if ls.field == param)
        return list(dict.fromkeys(seeds))

    def _reachable(self, pid: str) -> set[str]:
        """Programs reachable from `pid` through at least one literal CALL."""
        out: set[str] = set()
        todo = [s.target for s in self.sites.get(pid, []) if s.target in self.programs]
        while todo:
            cur = todo.pop()
            if cur is None or cur in out:
                continue
            out.add(cur)
            todo.extend(s.target for s in self.sites.get(cur, []) if s.target in self.programs)
        return out
