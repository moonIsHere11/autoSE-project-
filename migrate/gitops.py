"""The migrated repo and its worktrees. Every git operation that touches shared refs runs under one lock, so
parallel packages never race on the index or on main."""
from __future__ import annotations

import shutil
import subprocess
import threading
from pathlib import Path

AUTHOR = ["-c", "user.name=migration-harness", "-c", "user.email=harness@localhost", "-c", "commit.gpgsign=false"]


class GitError(RuntimeError):
    pass


class Repo:
    def __init__(self, path: Path, worktrees: Path):
        self.path, self.worktrees = Path(path), Path(worktrees)
        self.lock = threading.RLock()

    def git(self, *args: str, cwd: Path | None = None, check: bool = True) -> str:
        r = subprocess.run(["git", *AUTHOR, *args], cwd=cwd or self.path, capture_output=True, text=True, timeout=300)
        if check and r.returncode != 0:
            raise GitError(f"git {' '.join(args)} failed: {(r.stderr or r.stdout).strip()[:800]}")
        return r.stdout.strip()

    def init(self) -> None:
        self.path.mkdir(parents=True, exist_ok=True)
        if not (self.path / ".git").exists():
            self.git("init", "-q", "-b", "main")

    def commit_all(self, message: str, cwd: Path | None = None) -> str | None:
        """Stage everything in cwd (a worktree or main) and commit; None when there is nothing to commit."""
        with self.lock:
            where = cwd or self.path
            self.git("add", "-A", cwd=where)
            if not self.git("status", "--porcelain", cwd=where):
                return None
            self.git("commit", "-q", "-m", message, cwd=where)
            return self.git("rev-parse", "HEAD", cwd=where)

    def head(self, ref: str = "main") -> str:
        return self.git("rev-parse", ref)

    def add_worktree(self, name: str) -> Path:
        """worktrees/<name> on a fresh branch wp/<name> from the current main (an old one is replaced)."""
        with self.lock:
            wt = self.worktrees / name
            branch = f"wp/{name}"
            if wt.exists():
                self.git("worktree", "remove", "--force", str(wt), check=False)
                shutil.rmtree(wt, ignore_errors=True)
            self.git("worktree", "prune")
            self.git("branch", "-D", branch, check=False)
            self.worktrees.mkdir(parents=True, exist_ok=True)
            self.git("worktree", "add", "-q", "-b", branch, str(wt), "main")
            return wt

    def remove_worktree(self, name: str) -> None:
        with self.lock:
            wt = self.worktrees / name
            self.git("worktree", "remove", "--force", str(wt), check=False)
            shutil.rmtree(wt, ignore_errors=True)
            self.git("worktree", "prune", check=False)

    def merge(self, name: str, message: str) -> str:
        """Merge wp/<name> into main (no fast-forward, so every package is one merge commit on main)."""
        with self.lock:
            try:
                self.git("merge", "--no-ff", "-q", "-m", message, f"wp/{name}")
            except GitError:
                self.git("merge", "--abort", check=False)
                raise
            return self.head()

    def changed_files(self, name: str) -> list[str]:
        out = self.git("diff", "--name-only", f"main...wp/{name}")
        return [line for line in out.splitlines() if line]

    def diff(self, name: str, max_chars: int = 60000) -> str:
        return self.git("diff", f"main...wp/{name}")[:max_chars]

    def log(self, n: int = 50) -> str:
        return self.git("log", "--oneline", f"-{n}", "main")
