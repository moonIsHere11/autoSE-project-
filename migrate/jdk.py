"""Java builds and QA test runs, in the verifier's toolchain image (JDK 17): the agents compile exactly what the
verifier will compile. The host's `javac` may be an older JDK (Java 8 here), so it is not used.

Commands run as the calling user, with the directory mounted at /w and the cobolrt jar at /opt/cobolrt-jar."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .project import REPO

IMAGE = os.environ.get("MIGRATE_JAVA_IMAGE", "cobol-verifier-toolchain:0.1.0")
COBOLRT_DIR = REPO / "runtimes" / "build" / "java"
COBOLRT_IN = "/opt/cobolrt-jar/cobolrt.jar"


def _docker(cwd: Path, argv: list[str], timeout: int, stdin: str | None = None) -> subprocess.CompletedProcess:
    cmd = ["docker", "run", "--rm", "-i", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}",
           "-v", f"{Path(cwd).resolve()}:/w", "-v", f"{COBOLRT_DIR}:/opt/cobolrt-jar:ro", "-w", "/w", IMAGE, *argv]
    try:
        return subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        return subprocess.CompletedProcess(cmd, 124, e.stdout or "", f"timed out after {timeout}s")


def javac(cwd: Path, files: list[str], out: str, classpath: list[str] | None = None,
          timeout: int = 300) -> subprocess.CompletedProcess:
    """Compile `files` (paths relative to cwd) into cwd/out."""
    cp = ":".join([COBOLRT_IN, *(classpath or [])])
    return _docker(cwd, ["javac", "-nowarn", "-encoding", "ISO-8859-1", "-cp", cp, "-d", out, *files], timeout)


def java(cwd: Path, classpath: list[str], main: str, timeout: int = 120) -> subprocess.CompletedProcess:
    cp = ":".join([*classpath, COBOLRT_IN])
    return _docker(cwd, ["java", "-cp", cp, main], timeout)
