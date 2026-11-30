"""Build GnuCOBOL executables (plain + `-ftraceall`) inside the sandbox image, cached.

Cache key = sha256(`cobc -E` text, cobc version, flags, include dirs) — binaries themselves are not
reproducible (spike S1), the preprocessed source is.

A program that CALLs other programs of the directory (`calls.py`) is built with their sources linked
into the same executable (`cobc -x main.cbl callee1.cbl ...`; measured with GnuCOBOL 3.2: literal
CALLs resolve to the linked programs and `-ftraceall` traces every program). The callees'
preprocessed text is part of the cache key.
"""

from __future__ import annotations

import hashlib
import json
import shlex
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from verifier.cobol.preprocess import Preprocessed, copy_dirs
from verifier.config import CobolConfig
from verifier.sandbox.docker_runner import DockerRunner, Mount

EXE = "prog"
TRACED = "prog.trace"


@dataclass
class CobolBinary:
    program_id: str
    source_rel: str
    key: str
    dir: Path
    ok: bool
    diagnostics: str
    commands: list[str] = field(default_factory=list)
    linked: list[str] = field(default_factory=list)  # further sources linked in (CALLed programs)
    cached: bool = False

    def command(self, traced: bool = False) -> list[str]:
        return [f"/cobol/{TRACED if traced else EXE}"]

    def mount(self) -> Mount:
        return Mount(self.dir, "/cobol", read_only=True)


def build_key(pre: Preprocessed, cobc_version: str, incs: list[str], links: list[Preprocessed] | None = None) -> str:
    parts: list[object] = [pre.sha256, cobc_version, pre.flags, incs, pre.source_rel]
    if links:
        parts.append([[lk.source_rel, lk.sha256, lk.flags] for lk in links])
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def build_all(
    runner: DockerRunner,
    cfg: CobolConfig,
    repo: Path,
    items: list[tuple[str, Preprocessed]],
    cache_dir: Path,
    cobc_version: str,
    links: dict[str, list[Preprocessed]] | None = None,
) -> dict[str, CobolBinary]:
    """Build every program; `links[program id]` are further sources linked into its executable."""
    links = links or {}
    rels = {pre.source_rel for _, pre in items} | {lk.source_rel for lks in links.values() for lk in lks}
    incs = copy_dirs(repo, cfg, sorted(rels))
    inc_args = " ".join(f"-I {shlex.quote(d)}" for d in incs)
    root = cache_dir / "cobol-builds"
    root.mkdir(parents=True, exist_ok=True)
    out: dict[str, CobolBinary] = {}
    todo: list[CobolBinary] = []
    for pid, pre in items:
        extra = [lk for lk in links.get(pid, []) if lk.source_rel != pre.source_rel]
        key = build_key(pre, cobc_version, incs, extra)
        d = root / key
        flags = " ".join(shlex.quote(f) for f in pre.flags)
        srcs = " ".join(shlex.quote(p.source_rel) for p in [pre, *extra])
        cmds = [
            f"cobc -x {flags} {inc_args} -o /build/{EXE} {srcs}",
            f"cobc -x {flags} -ftraceall {inc_args} -o /build/{TRACED} {srcs}",
        ]
        b = CobolBinary(pid, pre.source_rel, key, d, ok=False, diagnostics="", commands=cmds,
                        linked=[p.source_rel for p in extra])
        if len({tuple(p.flags) for p in [pre, *extra]}) > 1:
            b.diagnostics = "the linked sources need different cobc flags (mixed source formats are not supported)"
            out[pid] = b
            continue
        if (d / EXE).exists() and (d / TRACED).exists() and (d / "ok").exists():
            b.ok, b.cached = True, True
            b.diagnostics = (d / "diagnostics.txt").read_text("utf-8") if (d / "diagnostics.txt").exists() else ""
        else:
            todo.append(b)
        out[pid] = b
    for b in todo:
        if b.dir.exists():
            shutil.rmtree(b.dir)
        b.dir.mkdir(parents=True)
        script = "set -e\ncd /src\n" + "\n".join(b.commands) + "\n"
        res = runner.run(["bash", "-c", script], mounts=[Mount(repo, "/src", True), Mount(b.dir, "/build", False)],
                         timeout_s=600)
        b.diagnostics = res.text()
        (b.dir / "diagnostics.txt").write_text(b.diagnostics, "utf-8")
        b.ok = res.ok and (b.dir / EXE).exists() and (b.dir / TRACED).exists()
        if b.ok:
            (b.dir / "ok").write_text("ok", "utf-8")
    return out
