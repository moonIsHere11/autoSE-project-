"""KB stage: Phase 0 builds the facts; this module adds what the migration needs around them.

- `build_kb`: runs `phase0 build` on the run directory (facts land in OUT/kb).
- `scope`: which programs can be migrated and verified (strict parse, no SQL/CICS/indexed files/SORT).
- `KbFacts`: read-only queries over the KB files for the agents' tools (programs, paragraphs, fields, hazards).
- `Overlay`: the run's own layer next to the Phase 0 facts (OUT/kb_overlay): user notes, the append-only
  findings log agents write, and the curated `learned.json` with its version. Agents never edit the KB; the
  curator accepts findings whose evidence exists, at wave boundaries.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import threading
from pathlib import Path

from .notes import Notes, now
from .project import REPO, Project

FINDING_KINDS = ("business_rule", "missing_fact", "wrong_fact", "convention", "verifier_gap")
OUT_OF_SCOPE = [(re.compile(r"\bEXEC\s+SQL\b", re.I), "uses EXEC SQL"),
                (re.compile(r"\bEXEC\s+CICS\b", re.I), "uses EXEC CICS"),
                (re.compile(r"ORGANIZATION\s+(IS\s+)?INDEXED", re.I), "uses indexed files"),
                (re.compile(r"ORGANIZATION\s+(IS\s+)?RELATIVE", re.I), "uses relative files"),
                (re.compile(r"^\s{7,}\s*(SORT|MERGE)\s+\S", re.I | re.M), "uses SORT/MERGE")]


class KbError(RuntimeError):
    pass


def build_kb(project: Project, log=print) -> dict:
    cmd = [str(REPO / "phase0" / "bin" / "phase0"), "build", "--workspace", str(project.root)]
    log(f"[kb] {' '.join(cmd[1:3])} (Phase 0) ...")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    if r.returncode not in (0, 2) or not (project.kb / "manifest.json").exists():
        raise KbError(f"phase0 build failed (exit {r.returncode}): {(r.stderr or r.stdout)[-2000:]}")
    if r.returncode == 2:
        log(f"[kb] phase0 reported validation problems (exit 2); continuing with what it wrote:\n{r.stderr[-800:]}")
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}


def _load(path: Path):
    return json.loads(path.read_text()) if path.exists() else []


class KbFacts:
    """Read-only view of the Phase 0 KB files, indexed by program."""

    def __init__(self, kb_dir: Path, source_dir: Path):
        self.kb_dir, self.source_dir = Path(kb_dir), Path(source_dir)
        inv = _load(self.kb_dir / "source" / "inventory.json")
        self.inventory = inv.get("files", []) if isinstance(inv, dict) else inv
        self.units = _load(self.kb_dir / "source" / "units.json")
        self.fields = _load(self.kb_dir / "source" / "data_dictionary.json")
        cg = _load(self.kb_dir / "source" / "call_graph.json")
        self.edges = cg.get("edges", []) if isinstance(cg, dict) else cg
        df = _load(self.kb_dir / "source" / "data_flow.json")
        self.files = df.get("files", []) if isinstance(df, dict) else []
        manifest = _load(self.kb_dir / "manifest.json")
        self.version = manifest.get("kb_version", "unknown") if isinstance(manifest, dict) else "unknown"

    # ---- programs ----
    def program_files(self) -> dict[str, dict]:
        out = {}
        for f in self.inventory:
            if f.get("kind") == "program":
                for pid in f.get("programs") or [Path(f["path"]).stem.upper()]:
                    out[pid] = f
        return out

    def program_ids(self) -> list[str]:
        return sorted(self.program_files())

    def source_file(self, program: str) -> Path:
        return self.source_dir / self.program_files()[program]["path"]

    def copybooks(self, program: str) -> list[str]:
        return list(self.program_files().get(program, {}).get("copybooks") or [])

    def copybook_files(self) -> dict[str, str]:
        return {Path(f["path"]).stem.upper(): f["path"] for f in self.inventory if f.get("kind") == "copybook"}

    def calls(self, program: str) -> list[str]:
        out = {c for c in self.program_files().get(program, {}).get("calls") or [] if not str(c).startswith("?")}
        out |= {e["dst"] for e in self.edges if e.get("kind") == "call" and e["src"].split(".")[0] == program
                and not str(e["dst"]).startswith("?")}
        return sorted(out)

    def is_subprogram(self, program: str) -> bool:
        try:
            text = self.source_file(program).read_text(errors="replace")
        except (KeyError, OSError):
            return False
        return bool(re.search(r"PROCEDURE\s+DIVISION\s+USING", text, re.I))

    def scope(self) -> dict[str, str]:
        """program -> reason it cannot be migrated and verified; in-scope programs are absent."""
        out = {}
        for pid, f in self.program_files().items():
            try:
                text = self.source_file(pid).read_text(errors="replace")
            except OSError:
                text = None
            reasons = [why for rx, why in OUT_OF_SCOPE if text and rx.search(text)]
            status = f.get("parse_status")
            if text is None and status in (None, "strict"):
                out[pid] = "source file missing"
            elif reasons:
                out[pid] = ", ".join(reasons)
            elif status not in (None, "strict"):
                why = (f.get("parse_reason") or "").split("; tolerant analyser")[0][:160]
                out[pid] = f"not accepted by the strict COBOL front end ({why})"
        return out

    # ---- per-program facts for agents ----
    def paragraphs(self, program: str) -> list[dict]:
        return [u for u in self.units if u.get("program") == program and u.get("kind") in ("paragraph", "section")]

    def program_fields(self, program: str) -> list[dict]:
        return [f for f in self.fields if f.get("program") == program]

    def file_use(self, program: str) -> list[dict]:
        return [f for f in self.files if f.get("program") == program]

    def describe_program(self, program: str) -> str:
        if program not in self.program_files():
            return f"ERROR: unknown program {program}; known: {', '.join(self.program_ids())}"
        f = self.program_files()[program]
        L = [f"Program {program} ({f['path']}, {f.get('lines', '?')} lines){' - SUBPROGRAM (LINKAGE)' if self.is_subprogram(program) else ''}",
             f"copybooks: {', '.join(self.copybooks(program)) or 'none'}; calls: {', '.join(self.calls(program)) or 'none'}"]
        for fu in self.file_use(program):
            ops = sorted({op for v in (fu.get("units") or {}).values() for op in v})
            L.append(f"file {fu.get('file')}: ASSIGN {fu.get('assign')} ({fu.get('organization', '?')}), "
                     f"CRUD {''.join(ops) or '-'} -- the Java must open exactly the file name {fu.get('assign')!r}")
        L.append("paragraphs (line span; performs; falls through; calls):")
        for u in self.paragraphs(program):
            name = u["unit_id"].split(".")[-1]
            perf = ", ".join(p.split(".")[-1] for p in u.get("performs", []))
            ft = (u.get("falls_through_to") or "").split(".")[-1]
            L.append(f"- {name} [{u['span']['start_line']}-{u['span']['end_line']}]"
                     + (f" performs {perf}" if perf else "") + (f"; falls through to {ft}" if ft else "")
                     + (f"; CALL {', '.join(u['calls'])}" if u.get("calls") else ""))
        hz = [(u["unit_id"].split(".")[-1], h) for u in self.paragraphs(program) for h in u.get("hazards", [])]
        if hz:
            L.append("semantic hazards found by static analysis (handle each):")
            L += [f"- [{h['severity']}] {h['gap_id']} line {h['line']} in {p}: {h['detail']}" for p, h in hz][:30]
        return "\n".join(L)

    def describe_fields(self, program: str, pattern: str | None = None) -> str:
        rx = re.compile(pattern, re.I) if pattern else None
        rows = []
        for f in self.program_fields(program):
            if rx and not rx.search(f["name"]):
                continue
            st = f.get("semantic_type") or {}
            extra = []
            if f.get("occurs"):
                extra.append(f"OCCURS {f['occurs']}")
            if f.get("redefines"):
                extra.append(f"REDEFINES {f['redefines']}")
            if f.get("initial_value") is not None:
                extra.append(f"VALUE {f['initial_value']}")
            for c in f.get("condition_names") or []:
                extra.append(f"88 {c['name']}={'/'.join(c['values'])}")
            rows.append(f"{'  ' * min(max(f.get('level', 1) // 5, 0), 4)}{f.get('level', 1):02d} {f['name']} "
                        f"{('PIC ' + f['pic']) if f.get('pic') else '(group)'} {f.get('usage', '')} "
                        f"[{f.get('section', '')}, offset {f.get('offset')}, {f.get('byte_length')} bytes, "
                        f"{st.get('kind')}{'' if st.get('scale') in (None, 0) else ' scale ' + str(st.get('scale'))}"
                        f"{' signed' if st.get('signed') else ''}] {' '.join(extra)}".rstrip())
        return "\n".join(rows) or f"no fields{' matching ' + pattern if pattern else ''} in {program}"

    def context_packet(self, project_root: Path, program: str, budget: int = 6000) -> str:
        """Phase 0's context packet for the program (source, type table, hazards with fix hints)."""
        cmd = [str(REPO / "phase0" / "bin" / "phase0"), "query", "context_packet", program, str(budget),
               "--workspace", str(project_root)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            data = json.loads(r.stdout)
            sections = data.get("sections") or {}
            if isinstance(sections, list):
                sections = {s.get("title", ""): s.get("text", "") for s in sections}
            return "\n\n".join(f"### {title}\n{text}" for title, text in sections.items()
                                if text and not title.startswith(("Unit source", "Module (cluster)")))
        except (subprocess.SubprocessError, ValueError, OSError):
            return ""


class Overlay:
    """OUT/kb_overlay: notes.json, findings.jsonl (append-only), learned.json + version (curated)."""

    def __init__(self, root: Path, base_version: str = "unknown"):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.base_version = base_version
        self.notes = Notes(self.root / "notes.json")
        self._lock = threading.Lock()

    @property
    def findings_path(self) -> Path:
        return self.root / "findings.jsonl"

    def findings(self) -> list[dict]:
        if not self.findings_path.exists():
            return []
        return [json.loads(line) for line in self.findings_path.read_text().splitlines() if line.strip()]

    def add_finding(self, by: str, kind: str, subject: str, detail: str, evidence: list[str]) -> str:
        if kind not in FINDING_KINDS:
            return f"ERROR: kind must be one of {', '.join(FINDING_KINDS)}"
        if not detail.strip():
            return "ERROR: detail is empty"
        with self._lock:
            fid = f"F-{len(self.findings()) + 1:04d}"
            rec = {"id": fid, "ts": now(), "by": by, "kind": kind, "subject": subject, "detail": detail.strip(),
                   "evidence": list(evidence or []), "status": "open"}
            with open(self.findings_path, "a") as f:
                f.write(json.dumps(rec) + "\n")
        return f"recorded {fid}; the curator reviews findings at the end of the wave"

    def learned(self) -> list[dict]:
        p = self.root / "learned.json"
        return json.loads(p.read_text()) if p.exists() else []

    def version(self) -> str:
        p = self.root / "version"
        return p.read_text().strip() if p.exists() else f"{self.base_version[:12]}+0"

    def learned_for(self, programs: list[str]) -> list[dict]:
        return [f for f in self.learned() if not f.get("programs") or set(f["programs"]) & set(programs)]

    def curate(self, facts: KbFacts) -> dict:
        """Deterministic curation of open findings: accepted when every evidence ref exists (and there is at
        least one); verifier gaps go to a human; the rest are rejected with the reason. Returns counts."""
        with self._lock:
            findings = self.findings()
            learned = self.learned()
            counts = {"accepted": 0, "rejected": 0, "for_human": 0}
            known = set(facts.program_ids())
            for f in findings:
                if f["status"] != "open":
                    continue
                bad = [e for e in f["evidence"] if not self._evidence_ok(e, facts)]
                if f["kind"] == "verifier_gap":
                    f["status"], f["resolution"] = "for_human", "verifier gaps are reviewed by a human"
                    counts["for_human"] += 1
                elif not f["evidence"] or bad:
                    f["status"] = "rejected"
                    f["resolution"] = "no evidence" if not f["evidence"] else f"evidence not found: {', '.join(bad)}"
                    counts["rejected"] += 1
                else:
                    f["status"] = "accepted"
                    progs = sorted({p for p in known if p == f["subject"].split(".")[0].upper()} |
                                   {e.split(":")[1].split(".")[0].upper() for e in f["evidence"]
                                    if e.startswith(("program:", "unit:", "field:"))} & known)
                    learned.append({"id": f["id"], "kind": f["kind"], "subject": f["subject"], "detail": f["detail"],
                                    "evidence": f["evidence"], "programs": progs, "by": f["by"]})
                    counts["accepted"] += 1
            self.findings_path.write_text("".join(json.dumps(f) + "\n" for f in findings))
            if counts["accepted"]:
                (self.root / "learned.json").write_text(json.dumps(learned, indent=2))
                digest = hashlib.sha256((self.base_version + json.dumps(learned, sort_keys=True)).encode()).hexdigest()
                (self.root / "version").write_text(f"{self.base_version[:12]}+{len(learned)}.{digest[:8]}\n")
            return counts

    @staticmethod
    def _evidence_ok(ref: str, facts: KbFacts) -> bool:
        kind, _, rest = ref.partition(":")
        if kind == "program":
            return rest.upper() in facts.program_files()
        if kind == "unit":
            return any(u["unit_id"].upper() == rest.upper() for u in facts.units)
        if kind == "field":
            prog, _, name = rest.upper().partition(".")
            return any(f["program"] == prog and f["name"] == name.split(".")[-1] for f in facts.fields)
        if kind == "src":
            path, _, line = rest.rpartition(":")
            p = (facts.source_dir / path).resolve()
            if not p.is_relative_to(facts.source_dir.resolve()) or not p.is_file() or not line.isdigit():
                return False
            return 1 <= int(line) <= len(p.read_text(errors="replace").splitlines())
        return False
