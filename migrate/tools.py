"""Tools for the engineer and reviewer agents. Registered per work package; privileges come from tags + ToolPolicy.

tags: read (KB, source, project files), write (the package's own files), build, verify (submit), kb_write
(findings), review (diff)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from harness.context import Scratchpad
from harness.registry import I, S, ToolRegistry, obj
from planner.ordering import MigrationOrder, WorkPackage

from . import jdk
from .gate import Gate, GateResult, owner_of, pascal
from .kbstage import KbFacts, Overlay
from .project import Project

MAX_READ = 400




@dataclass
class WorkContext:
    project: Project
    facts: KbFacts
    overlay: Overlay
    order: MigrationOrder
    wp: WorkPackage
    tree: Path                         # the package's git worktree
    gate: Gate
    pad: Scratchpad
    max_attempts: int = 5
    state: dict = field(default_factory=lambda: {"attempts": 0, "green": False, "results": []})

    @property
    def classes(self) -> dict[str, str]:
        return {p: pascal(p) for p in self.wp.programs}

    def readable_sources(self) -> dict[str, Path]:
        """The package's programs, their transitive callees and every copybook (relative path -> file)."""
        out = {}
        for p in self.gate.closure(self.wp.programs):
            rel = self.facts.program_files()[p]["path"]
            out[rel] = self.facts.source_dir / rel
        for rel in self.facts.copybook_files().values():
            out[rel] = self.facts.source_dir / rel
        return out

    @property
    def test_dir(self) -> str:
        return self.wp.path.replace("src/main/java", "src/test/java", 1)

    def qa_refusal(self, path: str) -> str | None:
        """QA may write only the package's Ports files and its test directory files named after its classes."""
        p = Path(path.strip().removeprefix("./"))
        if p.is_absolute() or ".." in p.parts:
            return f"{path}: use a path relative to the repository root"
        ports = {f"{self.wp.path}{c}Ports.java" for c in self.classes.values()}
        if p.as_posix() in ports:
            return None
        if p.parent.as_posix().rstrip("/") == self.test_dir.rstrip("/") and p.suffix == ".java" and \
                any(p.name.startswith(c) for c in self.classes.values()):
            return None
        return (f"{path}: QA writes only {', '.join(sorted(ports))} and {self.test_dir}<Class>*.java "
                f"(e.g. {self.test_dir}{next(iter(self.classes.values()))}Test.java)")

    def write_refusal(self, path: str) -> str | None:
        p = Path(path.strip().removeprefix("./"))
        if p.is_absolute() or ".." in p.parts:
            return f"{path}: use a path relative to the repository root, inside {self.wp.path}"
        if p.as_posix() in self.state.get("frozen", ()):
            return f"{path} was written by QA and is frozen; implement against it (dispute it with report_finding)"
        if not str(p).startswith(self.wp.path.rstrip("/") + "/"):
            return (f"{path}: this package may only write under {self.wp.path} "
                    f"(classes {', '.join(c + '.java' for c in self.classes.values())} and their helpers)")
        name = p.name
        if p.parent.as_posix().rstrip("/") != self.wp.path.rstrip("/"):
            return f"{path}: write directly in {self.wp.path}, no sub-directories"
        if not name.endswith(".java") or name == "package-info.java":
            return f"{path}: only .java class files of this package (package-info.java is part of the scaffold)"
        owners = {cls: p for p, (path, cls) in self.gate.owners().items() if path == self.wp.path} \
            if self.gate is not None else {}
        owners.update({c: p for p, c in self.classes.items()})
        if owner_of(name, owners) not in self.wp.programs:
            return (f"{path}: file names must start with one of this package's classes "
                    f"({', '.join(self.classes.values())}); other classes belong to other packages")
        return None


def _numbered(text: str, start: int, end: int) -> str:
    lines = text.splitlines()
    end = min(end, start + MAX_READ - 1, len(lines))
    out = "\n".join(f"{i:>5}| {lines[i - 1].rstrip()}" for i in range(max(start, 1), end + 1))
    return out + (f"\n[{len(lines)} lines in total]" if end < len(lines) else "")


def build_project(tree: Path) -> str:
    """Compile main code and tests (JDK 17 in the verifier's image, like the verifier itself)."""
    src = tree / "src"
    files = sorted(str(p.relative_to(tree)) for p in src.rglob("*.java")) if src.exists() else []
    if not files:
        return "exit=1 no Java sources yet"
    r = jdk.javac(tree, files, "build/classes")
    text = (r.stdout + r.stderr).strip()
    return f"exit={r.returncode}" + (f"\n{text[:6000]}" if text else " (build ok)")


def register_read_tools(reg: ToolRegistry, ctx: WorkContext) -> None:
    facts = ctx.facts

    @reg.tool("kb_program", "KB facts for one COBOL program: paragraphs with line spans, PERFORM/fall-through/CALL "
                            "edges, files and their ASSIGN names, and the semantic hazards static analysis found.",
              obj(["program"], program=S), tags=("read",))
    def kb_program(program):
        return facts.describe_program(program.upper())

    @reg.tool("kb_fields", "KB data dictionary for one program: every data item with level, PIC, usage, section, "
                           "offset, byte length, OCCURS/REDEFINES/VALUE/88-levels. Optional regex on the name.",
              obj(["program"], program=S, pattern=S), tags=("read",))
    def kb_fields(program, pattern=None):
        try:
            return facts.describe_fields(program.upper(), pattern)
        except re.error as e:
            return f"ERROR: bad pattern: {e}"

    @reg.tool("kb_notes", "Team notes and curated facts (business rules, conventions) relevant to this package.",
              tags=("read",))
    def kb_notes():
        notes = ctx.overlay.notes.for_programs(ctx.wp.programs)
        learned = ctx.overlay.learned_for(ctx.wp.programs)
        lines = [f"- [{n['id']}, team note] {n['text']}" for n in notes]
        lines += [f"- [{f['id']}, learned by {f['by']}] {f['kind']}: {f['subject']}: {f['detail']}" for f in learned]
        return "\n".join(lines) or "(no notes)"

    @reg.tool("read_source", "Read COBOL source (this package's programs, their callees, copybooks) with line "
                             "numbers. Read-only.", obj(["path"], path=S, start=I, end=I), tags=("read",))
    def read_source(path, start=1, end=MAX_READ):
        files = ctx.readable_sources()
        rel = path.strip().removeprefix("source/")
        match = files.get(rel) or next((f for r, f in files.items() if Path(r).name.upper() == Path(rel).name.upper()
                                        or Path(r).stem.upper() == rel.upper()), None)
        if match is None:
            return f"ERROR: {path} is not readable here; available: {', '.join(sorted(files))}"
        return _numbered(match.read_text(errors="replace"), start, end)

    @reg.tool("search_source", "Regex search over the COBOL this package may read (comments skipped); file:line: text.",
              obj(["pattern"], pattern=S), tags=("read",))
    def search_source(pattern):
        try:
            rx = re.compile(pattern, re.I)
        except re.error as e:
            return f"ERROR: bad pattern: {e}"
        out = []
        for rel, f in sorted(ctx.readable_sources().items()):
            for i, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
                if len(line) > 6 and line[6] in "*/":
                    continue
                if rx.search(line):
                    out.append(f"{rel}:{i}: {line.strip()}")
                    if len(out) >= 60:
                        return "\n".join(out) + "\n[stopped at 60 matches; refine the pattern]"
        return "\n".join(out) or "no matches"

    @reg.tool("list_project", "List the files of the migrated repository (main plus this package's work).",
              tags=("read",))
    def list_project():
        files = sorted(str(p.relative_to(ctx.tree)) for p in ctx.tree.rglob("*")
                       if p.is_file() and ".git" not in p.parts and "build" not in p.parts)
        return "\n".join(files)

    @reg.tool("read_project", "Read a file of the migrated repository (e.g. a callee class on main, AGENTS.md).",
              obj(["path"], path=S, start=I, end=I), tags=("read",))
    def read_project(path, start=1, end=MAX_READ):
        p = (ctx.tree / path.strip().lstrip("/")).resolve()
        if not p.is_relative_to(ctx.tree.resolve()) or ".git" in p.parts or not p.is_file():
            return f"ERROR: no file {path} in the repository (list_project shows what exists)"
        return _numbered(p.read_text(errors="replace"), start, end)


def register_work_tools(reg: ToolRegistry, ctx: WorkContext, on_result=None) -> None:
    @reg.tool("write_file", "Create or overwrite one of this package's Java files (path relative to the repo root).",
              obj(["path", "content"], path=S, content=S), tags=("write",))
    def write_file(path, content):
        refusal = ctx.write_refusal(path)
        if refusal:
            return f"ERROR: {refusal}"
        p = ctx.tree / path.strip().removeprefix("./")
        if ctx.state.get("writes_since_build", 0) >= 3:
            return "ERROR: you have rewritten files 3 times without building. Call build now, then submit."
        if p.exists() and p.read_text() == content:
            return f"{path} already has exactly this content. Do not rewrite it: call build, then submit."
        p.write_text(content)
        ctx.state["writes_since_build"] = ctx.state.get("writes_since_build", 0) + 1
        return f"wrote {len(content)} chars to {path}. Next: build (fix compile errors), then submit."

    @reg.tool("build", "Compile the repository (javac, cobolrt on the classpath); returns compiler output.",
              tags=("build",))
    def build():
        ctx.state["writes_since_build"] = 0
        return build_project(ctx.tree)

    @reg.tool("submit", "Freeze the package and run the independent verifier: build + static checks, differential "
                        "testing against the real COBOL (GnuCOBOL) on generated inputs, and bounded model checking "
                        "of each eligible paragraph. Returns the verdict with concrete counterexamples. Build first.",
              obj(notes=S), tags=("verify",))
    def submit(notes=None):
        if ctx.state["attempts"] >= ctx.max_attempts:
            return "ERROR: attempt budget exhausted"
        ctx.state["attempts"] += 1
        retries = ctx.project.config["budgets"]["check_retries_on_error"]
        res: GateResult | None = None
        for _ in range(1 + retries):  # verifier infrastructure errors do not cost an attempt
            res = ctx.gate.check(ctx.wp.id, ctx.wp.programs, ctx.tree, lane=ctx.wp.lane)
            if res.status != "error":
                break
        ctx.state["results"].append(res)
        ctx.state["green"] = res.green
        if on_result:
            on_result(res)
        tail = "" if res.green else f"\nAttempts left: {ctx.max_attempts - ctx.state['attempts']}."
        return res.feedback() + tail

    @reg.tool("report_finding", "Record something the KB is missing or gets wrong, a business rule you inferred, or a "
                                "verifier problem, with evidence refs (src:FILE:LINE, program:ID, unit:PROG.PARA, "
                                "field:PROG.NAME). A curator reviews findings; this never changes your verdict.",
              obj(["kind", "subject", "detail", "evidence"], kind=S, subject=S, detail=S,
                  evidence={"type": "array", "items": S}), tags=("kb_write",))
    def report_finding(kind, subject, detail, evidence):
        return ctx.overlay.add_finding(ctx.wp.id, kind, subject, detail, evidence)

    @reg.tool("notes", "Your scratchpad, kept in your instructions even when old messages are dropped. Omit `append` "
                       "to read it.", obj(append=S), tags=("read",))
    def notes(append=None):
        if append:
            ctx.pad.append(append)
            return "noted"
        return ctx.pad.read() or "(empty)"


def stub_class(ctx: WorkContext, program: str) -> str:
    """The black-box API QA's tests may use, with empty bodies: lets QA compile its tests before any code exists."""
    cls = pascal(program)
    if ctx.facts.is_subprogram(program):
        body = (f"    public static {cls}Ports.Env env;\n"
                f"    public static int call(byte[]... args) {{ return 0; }}\n")
    else:
        body = f"    public static int run({cls}Ports.Env env, String[] args) {{ return 0; }}\n"
    return f"package {ctx.wp.package};\n\npublic class {cls} {{\n{body}}}\n"


def register_qa_tools(reg: ToolRegistry, ctx: WorkContext) -> None:
    @reg.tool("write_qa_file", "Write a Ports file or a test file of this package (see your instructions for paths).",
              obj(["path", "content"], path=S, content=S), tags=("qa_write",))
    def write_qa_file(path, content):
        refusal = ctx.qa_refusal(path)
        if refusal:
            return f"ERROR: {refusal}"
        p = ctx.tree / path.strip().removeprefix("./")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        ctx.state.setdefault("qa_files", set()).add(path.strip().removeprefix("./"))
        return f"wrote {len(content)} chars to {path}. Next: check_tests."

    @reg.tool("check_tests", "Compile your Ports file(s) and tests against a stub of the program's black-box API "
                             "(run / call / env). Fix every error before finishing.", tags=("qa_write",))
    def check_tests():
        import shutil
        import tempfile
        files = sorted(ctx.state.get("qa_files", set()))
        if not any(f.endswith("Ports.java") for f in files) or not any(f.endswith("Test.java") for f in files):
            return "ERROR: write the Ports file and at least one <Class>Test.java first"
        with tempfile.TemporaryDirectory(dir=ctx.project.root) as tmp:
            t = Path(tmp)
            for rel in files + ["src/test/java/testkit/Check.java"]:
                (t / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ctx.tree / rel, t / rel)
            for prog in ctx.wp.programs:
                stub = t / ctx.wp.path / f"{pascal(prog)}.java"
                stub.parent.mkdir(parents=True, exist_ok=True)
                stub.write_text(stub_class(ctx, prog))
            srcs = [str(f.relative_to(t)) for f in t.rglob("*.java")]
            r = jdk.javac(t, srcs, "classes")
        text = (r.stdout + r.stderr).strip()
        return f"exit={r.returncode}" + (f"\n{text[:6000]}" if text else " (tests compile against the API stub)")


def register_review_tools(reg: ToolRegistry, ctx: WorkContext, diff: str) -> None:
    @reg.tool("package_diff", "The package's change against main (unified diff).", tags=("review",))
    def package_diff():
        return diff or "(no changes)"
