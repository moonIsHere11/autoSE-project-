"""ReplayLLM: a deterministic stand-in for the engineer and reviewer models, for demos and tests without an API key.

It drives the same tools a model would (kb_program -> write_file -> build -> submit -> fix -> submit), but the Java
it writes comes from a directory of reference translations (`<dir>/java/<Class>.java`, written as `package app;`;
the package line is rewritten to the brief's package and imports for callees are added). `<dir>/bugs.json`
({"PROGRAM-ID": [{"file", "find", "replace"}]}) plants a realistic bug in the first submission of a program, so the
verifier's counterexample and the repair loop can be shown. The verifier, gate, worktrees and merges are all real;
only the "thinking" is replayed. Reports label such runs as replay."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .project import REPO

TARGET = re.compile(r"- COBOL `([A-Z0-9-]+)` \([^)]*\) -> `([^`]+\.java)`, class `([\w.]+)`")


def _call(name: str, args: dict, n: int) -> dict:
    return {"id": f"replay-{n}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


class ReplayLLM:
    def __init__(self, directory: str = "demo/replay"):
        d = Path(directory)
        self.dir = d if d.is_absolute() else (Path.cwd() / d if (Path.cwd() / d).exists() else REPO / d)
        self.model = f"replay:{directory}"
        bugs = self.dir / "bugs.json"
        self.bugs = json.loads(bugs.read_text()) if bugs.exists() else {}
        self._n = 0

    def _id(self) -> int:
        self._n += 1
        return self._n

    # ---- helpers ----
    @staticmethod
    def _history(msgs: list[dict]) -> list[tuple[str, dict, str]]:
        """(tool name, args, result) for every tool call so far, in order."""
        results = {m["tool_call_id"]: m["content"] for m in msgs if m["role"] == "tool"}
        out = []
        for m in msgs:
            for c in m.get("tool_calls") or []:
                try:
                    args = json.loads(c["function"]["arguments"] or "{}")
                except json.JSONDecodeError:
                    args = {}
                out.append((c["function"]["name"], args, results.get(c["id"], "")))
        return out

    def _source(self, cls: str, package: str, imports: list[str], program: str, buggy: bool) -> str | None:
        f = self.dir / "java" / f"{cls}.java"
        if not f.exists():
            return None
        text = f.read_text()
        if buggy:
            for b in self.bugs.get(program, []):
                if b["file"] == f.name and b["find"] in text:
                    text = text.replace(b["find"], b["replace"], 1)
        text = re.sub(r"^package\s+[\w.]+;", f"package {package};", text, count=1, flags=re.M)
        own = [i for i in imports if not i.startswith(f"import {package}.")]
        if own:
            text = re.sub(r"^(package [\w.]+;\n)", lambda m: m.group(1) + "\n" + "\n".join(own) + "\n", text,
                          count=1, flags=re.M)
        return text

    def _writes(self, brief: str, buggy: bool) -> list[dict] | str:
        imports = sorted(set(re.findall(r"`(import [\w.]+;)`", brief)))
        calls = []
        for program, path, fqn in TARGET.findall(brief):
            package, cls = fqn.rsplit(".", 1)
            text = self._source(cls, package, imports, program, buggy)
            if text is None:
                return f"I have no reference translation for {program} ({cls}.java) in {self.dir}."
            calls.append(_call("write_file", {"path": path, "content": text}, self._id()))
        return calls or "The brief names no program to translate."

    def _planted(self, brief: str) -> bool:
        return any(p in self.bugs for p, _, _ in TARGET.findall(brief))

    # ---- protocol ----
    def chat(self, messages, tools=None):
        names = {t["function"]["name"] for t in tools or []}
        usage = {"prompt_tokens": 0, "completion_tokens": 0}
        if "package_diff" in names:
            return self._review(messages), usage
        if "write_qa_file" in names:
            return self._qa(messages), usage
        brief = messages[1]["content"]
        hist = self._history(messages)
        submits = [r for n, _, r in hist if n == "submit"]
        last = hist[-1] if hist else None
        if last is None:
            progs = [p for p, _, _ in TARGET.findall(brief)]
            return {"role": "assistant", "content": "Reading the KB facts first.",
                    "tool_calls": [_call("kb_program", {"program": progs[0] if progs else ""}, self._id())]}, usage
        name, _, result = last
        if name in ("kb_program", "kb_fields", "kb_notes", "read_source", "notes"):
            writes = self._writes(brief, buggy=not submits and self._planted(brief))
            if isinstance(writes, str):
                return {"role": "assistant", "content": writes}, usage
            return {"role": "assistant", "content": "Writing the translation.", "tool_calls": writes}, usage
        if name == "write_file":
            if result.startswith("ERROR"):
                return {"role": "assistant", "content": f"My write was refused: {result}"}, usage
            return {"role": "assistant", "content": "", "tool_calls": [_call("build", {}, self._id())]}, usage
        if name == "build":
            if result.startswith("exit=0"):
                return {"role": "assistant", "content": "", "tool_calls": [_call("submit", {}, self._id())]}, usage
            return {"role": "assistant", "content": f"The build fails and I cannot repair it: {result[:300]}"}, usage
        if name == "submit":
            if "verdict=GREEN" in result:
                return {"role": "assistant", "content": "Verified."}, usage
            if len(submits) == 1 and self._planted(brief):
                note = "Counterexample from the verifier: " + _first_counterexample(result)
                calls = [_call("notes", {"append": note[:500]}, self._id())]
                return {"role": "assistant", "content": note[:300] + " Fixing the COBOL rule I got wrong.",
                        "tool_calls": calls}, usage
            if "verdict=ERROR" in result and len(submits) < 3:
                return {"role": "assistant", "content": "", "tool_calls": [_call("submit", {}, self._id())]}, usage
            return {"role": "assistant", "content": "I cannot find the remaining defect."}, usage
        return {"role": "assistant", "content": "", "tool_calls": [_call("build", {}, self._id())]}, usage

    def _qa(self, messages):
        """QA: write the reference Ports and Test files named in the QA brief (from <dir>/qa/), check, finish."""
        hist = self._history(messages)
        last = hist[-1] if hist else None
        if last and last[0] == "check_tests":
            if last[2].startswith("exit=0"):
                return {"role": "assistant", "content": "", "tool_calls": [_call(
                    "finish", {"summary": "replay QA: reference contract and tests", "cases": 0}, self._id())]}
            return {"role": "assistant", "content": f"My tests do not compile: {last[2][:200]}"}
        if last and last[0] == "write_qa_file":
            return {"role": "assistant", "content": "", "tool_calls": [_call("check_tests", {}, self._id())]}
        brief = messages[1]["content"]
        targets = re.findall(r"`([\w/.-]+(?:Ports|Test)\.java)`", brief)
        calls = []
        for path in targets:
            src = self.dir / "qa" / Path(path).name
            if not src.exists():
                return {"role": "assistant", "content": f"No reference QA file {src.name} in {self.dir / 'qa'}."}
            package = path.split("java/", 1)[1].rsplit("/", 1)[0].replace("/", ".")
            text = re.sub(r"^package\s+[\w.]+;", f"package {package};", src.read_text(), count=1, flags=re.M)
            calls.append(_call("write_qa_file", {"path": path, "content": text}, self._id()))
        return {"role": "assistant", "content": "Writing the contract and tests.", "tool_calls": calls}

    def _review(self, messages):
        hist = self._history(messages)
        if not hist:
            return {"role": "assistant", "content": "", "tool_calls": [_call("package_diff", {}, self._id())]}
        diff = hist[-1][2]
        files = sorted(set(re.findall(r"^\+\+\+ b/(\S+)", diff, re.M)))
        return {"role": "assistant", "content": "", "tool_calls": [_call("finish", {
            "verdict": "approve", "summary": f"Replay reviewer: {len(files)} file(s) follow the package layout; "
                                             f"no material issues recorded.", "comments": []}, self._id())]}


def _first_counterexample(feedback: str) -> str:
    for line in feedback.splitlines():
        if "counterexample:" in line:
            return line.strip()[:400]
    for line in feedback.splitlines():
        if line.startswith("- [blocker"):
            return line.strip()[:400]
    return "(no counterexample text)"
