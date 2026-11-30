"""The verifier gate. A submission is an immutable snapshot of a worktree; the COBOL view holds the package's
programs, their transitive callees and every copybook. The verifier runs out of process under its own venv
(migrate.gate_runner) and its verdict is the only thing that decides whether code may merge."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path

from harness.feedback import format_verdict
from harness.types import Verdict

from . import jdk
from .kbstage import KbFacts
from .project import REPO, Project

def _finding(message: str, category: str = "test_failure") -> dict:
    return {"severity": "blocker", "category": category, "message": message, "location": None, "kb_refs": []}


def owner_of(filename: str, classes: dict[str, str]) -> str | None:
    """The program owning a Java file in a package directory: the longest class name the file name starts with
    (Loanbill.java belongs to LOANBILL, not to LOAN). package-info.java and unknown files belong to nobody."""
    if filename == "package-info.java":
        return None
    hits = [c for c in classes if filename.startswith(c)]
    return classes[max(hits, key=len)] if hits else None


def pascal(program_id: str) -> str:
    import re
    return "".join(x[:1].upper() + x[1:].lower() for x in re.split(r"[-_]", program_id) if x)


TIERS = {"tested": "0,1", "bounded": "0,1,2", "proven": "0,1,2,3"}
SNAPSHOT_IGNORE = shutil.ignore_patterns(".git", "build", "*.class", "__pycache__")


@dataclass
class GateResult:
    status: str                       # green | red | error
    summary: str
    sid: str
    findings: list[dict] = field(default_factory=list)
    units: list[dict] = field(default_factory=list)
    report: str | None = None         # path of the verifier's report.json
    blockers: dict = field(default_factory=dict)

    @property
    def green(self) -> bool:
        return self.status == "green"

    def feedback(self) -> str:
        return format_verdict(self.sid, Verdict(self.status, self.summary, self.findings, self.units))

    def counterexamples(self) -> list[dict]:
        return [{"unit": f.get("unit_id"), "message": f["message"][:400], "counterexample": f["counterexample"]}
                for f in self.findings if f.get("counterexample")]


class Gate:
    def __init__(self, project: Project, facts: KbFacts, runner=None):
        self.project, self.facts = project, facts
        self.runner = runner or self._run_verifier
        self._lock = threading.Lock()

    # ---- inputs ----
    def closure(self, programs: list[str]) -> list[str]:
        known, seen, todo = set(self.facts.program_ids()), set(), list(programs)
        while todo:
            p = todo.pop()
            if p in seen or p not in known:
                continue
            seen.add(p)
            todo += self.facts.calls(p)
        return sorted(seen)

    def cobol_view(self, programs: list[str]) -> Path:
        """verify/_cobol/<key>/: the programs, their transitive callees, and every non-program source file."""
        progs = self.closure(programs)
        key = hashlib.sha256(",".join(progs).encode()).hexdigest()[:12]
        d = self.project.verify_dir / "_cobol" / key
        with self._lock:
            if d.exists():
                return d
            tmp = d.with_suffix(".tmp")
            shutil.rmtree(tmp, ignore_errors=True)
            src = self.project.source
            wanted = {self.facts.program_files()[p]["path"] for p in progs}
            program_paths = {f["path"] for f in self.facts.inventory if f.get("kind") == "program"}
            for p in src.rglob("*"):
                rel = p.relative_to(src).as_posix()
                if p.is_dir() or (rel in program_paths and rel not in wanted):
                    continue  # other programs stay out: the verifier front end would parse them all
                (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, tmp / rel)
            os.replace(tmp, d)
        return d

    def owners(self) -> dict[str, tuple[str, str]]:
        """program -> (package directory, class name), from the migration order."""
        f = self.project.plan_dir / "order.json"
        if not f.exists():
            return {}
        order = json.loads(f.read_text())
        return {p: (w["path"], pascal(p)) for w in order["packages"] for p in w["programs"]}

    def prune_java(self, target: Path, programs: list[str]) -> list[str]:
        """Keep only the Java of `programs` and their transitive callees in a snapshot: other packages' merged
        classes would otherwise be checked against this package's COBOL (e.g. their file names). Returns removed."""
        owners = self.owners()
        keep = set(self.closure(programs))
        removed = []
        for d in {path for path, _ in owners.values()}:
            classes = {cls: p for p, (path, cls) in owners.items() if path == d}
            for f in (target / d).glob("*.java") if (target / d).is_dir() else []:
                owner = owner_of(f.name, classes)
                if owner is not None and owner not in keep:
                    f.unlink()
                    removed.append(f"{d}{f.name}")
        return removed

    def next_sid(self, wp: str) -> tuple[str, Path]:
        base = self.project.verify_dir / wp
        base.mkdir(parents=True, exist_ok=True)
        n = len([p for p in base.iterdir() if p.name.startswith("S-")]) + 1
        while True:
            sid = f"S-{n:04d}"
            try:
                (base / sid).mkdir()
                return sid, base / sid
            except FileExistsError:
                n += 1

    def previous_report(self, wp: str, before: str) -> Path | None:
        base = self.project.verify_dir / wp
        prev = None
        for p in sorted(base.glob("S-*/verifier/report.json")):
            if p.parent.parent.name < before:
                prev = p
        return prev

    # ---- check ----
    def check(self, wp: str, programs: list[str], tree: Path, tier: str | None = None,
              verifier: bool | None = None, lane: str = "verified") -> GateResult:
        """verifier=None follows config gate.mode ("verifier" | "build"); the scorer forces True.
        lane="tests": the package's QA tests decide (the verifier cannot run these programs)."""
        tier = tier or self.project.config["gate"]["required_tier"]
        sid, sdir = self.next_sid(wp)
        target = sdir / "target"
        shutil.copytree(tree, target, ignore=SNAPSHOT_IGNORE)
        self.prune_java(target, programs)
        if lane == "tests":
            return self.tests_check(wp, sid, target, programs)
        if verifier is False or (verifier is None and self.project.config["gate"].get("mode") == "build"):
            return self.build_only(wp, sid, target)
        prev = self.previous_report(wp, sid)
        args = {"cobol": str(self.cobol_view(programs)), "target": str(target), "units": ",".join(programs),
                "tiers": TIERS[tier], "out": str(sdir), "sid": sid, "mode": self.project.config["verifier"]["mode"],
                "previous": str(prev) if prev else None,
                "config": self.project.config["verifier"].get("config")}
        (sdir / "request.json").write_text(json.dumps(args, indent=2))
        self.project.events.emit("gate_started", unit_id=wp, submission_id=sid, programs=programs, tier=tier)
        raw = self.runner(args)
        res = GateResult(raw.get("verdict", "error"), raw.get("summary", ""), sid, raw.get("findings", []),
                         raw.get("units", []), raw.get("report"), raw.get("blockers", {}))
        self.project.events.emit("gate_finished", unit_id=wp, submission_id=sid, verdict=res.status,
                                 summary=res.summary[:300])
        return res

    def build_only(self, wp: str, sid: str, target: Path) -> GateResult:
        """Ablation gate: compile only (no differential testing, no proofs)."""
        files = [str(f.relative_to(target.parent)) for f in (target / "src" / "main").rglob("*.java")] \
            if (target / "src" / "main").exists() else []
        r = jdk.javac(target.parent, files, "classes") if files else None  # mount the submission dir
        ok = r is not None and r.returncode == 0
        msg = "no Java files" if r is None else (r.stdout + r.stderr).strip()[:4000]
        res = GateResult("green" if ok else "red", "build-only gate (ablation): " + ("compiles" if ok else "build failed"),
                         sid, [] if ok else [{"severity": "blocker", "category": "build_error", "message": msg,
                                              "location": None, "kb_refs": []}])
        (target.parent / "gate.json").write_text(json.dumps({"verdict": res.status, "summary": res.summary}))
        self.project.events.emit("gate_finished", unit_id=wp, submission_id=sid, verdict=res.status, mode="build")
        return res

    def tests_check(self, wp: str, sid: str, target: Path, programs: list[str]) -> GateResult:
        """Tests lane: compile the main code with this package's QA tests (and the testkit), run every QA test
        class; green when each exits 0. No COBOL oracle is involved."""
        owners = self.owners()
        tests = []
        for p in programs:
            path, cls = owners.get(p, ("", pascal(p)))
            tdir = target / path.replace("src/main/java", "src/test/java", 1)
            tests += sorted(f for f in tdir.glob(f"{cls}*Test.java")) if tdir.is_dir() else []
        if not tests:
            return self._result(wp, sid, target, "red", "tests lane: no QA tests found for this package",
                                [_finding("no QA test class (src/test/java/<package>/<Class>Test.java)")], "tests")
        rel = lambda f: str(f.relative_to(target.parent))  # noqa: E731 - compile from the submission dir
        main = [rel(f) for f in (target / "src" / "main").rglob("*.java")]
        kit = [rel(f) for f in (target / "src" / "test" / "java" / "testkit").glob("*.java")]
        r = jdk.javac(target.parent, main + kit + [rel(t) for t in tests], "classes")
        if r.returncode != 0:
            return self._result(wp, sid, target, "red", "tests lane: code and tests do not compile together",
                                [_finding((r.stdout + r.stderr).strip()[:4000], "build_error")], "tests")
        findings, passed = [], 0
        for t in tests:
            fqcn = ".".join(t.relative_to(target / "src" / "test" / "java").with_suffix("").parts)
            run = jdk.java(target.parent, ["classes"], fqcn, timeout=int(self.project.config["gate"].get(
                "test_timeout_s", 120)))
            out = (run.stdout + ("\n" + run.stderr if run.stderr.strip() else "")).strip()
            (target.parent / f"{fqcn}.out").write_text(out)
            if run.returncode == 0:
                passed += 1
            else:
                fails = [ln for ln in out.splitlines() if ln.startswith("FAIL") or "Exception" in ln][:12]
                findings.append(_finding(f"{fqcn} (exit {run.returncode}):\n" + "\n".join(fails or out.splitlines()[-15:])))
        status = "green" if not findings else "red"
        return self._result(wp, sid, target, status, f"tests lane: {passed}/{len(tests)} QA test class(es) pass",
                            findings, "tests")

    def _result(self, wp, sid, target, status, summary, findings, mode) -> GateResult:
        res = GateResult(status, summary, sid, findings)
        (target.parent / "gate.json").write_text(json.dumps({"verdict": status, "summary": summary,
                                                              "findings": findings, "mode": mode}, indent=2))
        self.project.events.emit("gate_finished", unit_id=wp, submission_id=sid, verdict=status, mode=mode)
        return res

    def _run_verifier(self, args: dict) -> dict:
        return run_verifier(args, self.project.config["verifier"]["python"])


def run_verifier(args: dict, py: str) -> dict:
    """migrate.gate_runner under the verifier venv; returns its JSON result (an error verdict on any failure)."""
    cmd = [py, "-m", "migrate.gate_runner"] + [x for k, v in args.items() if v for x in (f"--{k}", str(v))]
    env = {**os.environ, "PYTHONPATH": str(REPO) + (os.pathsep + os.environ["PYTHONPATH"]
                                                      if os.environ.get("PYTHONPATH") else "")}
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600, env=env, cwd=REPO)
    except subprocess.TimeoutExpired:
        return {"verdict": "error", "summary": "verifier timed out after 3600 s"}
    except OSError as e:
        return {"verdict": "error", "summary": f"cannot start the verifier ({py}): {e}"}
    lines = [ln for ln in r.stdout.strip().splitlines() if ln.startswith("{")]
    if not lines:
        return {"verdict": "error", "summary": f"verifier produced no result (exit {r.returncode}): "
                                               f"{(r.stderr or r.stdout)[-1500:]}"}
    return json.loads(lines[-1])
