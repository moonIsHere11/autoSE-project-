"""Target side of the KB: toolchain, curated gap/rule catalogue, runtime library, driver template."""

from __future__ import annotations

import json
import shutil
from importlib import resources
from pathlib import Path

from phase0.schema import Gap, Rule, Toolchain
from phase0.workspace import ContractError, RunConfig

REPO = Path(__file__).resolve().parents[2]
# the runtime library Phase 2 verifies, per target language (Phase 2 mounts its own copy when it checks)
RUNTIME_SOURCES = {
    "java": REPO / "runtimes" / "java" / "src" / "cobolrt",
    "python": REPO / "runtimes" / "python" / "cobolrt",
    "go": REPO / "runtimes" / "go" / "cobolrt",
}
RUNTIME_SUFFIXES = {"java": (".java",), "python": (".py", ".typed"), "go": (".go", ".mod")}
DRIVER_TEMPLATES = {"java": "driver_java", "python": "driver_python", "go": "driver_go"}
SUPPORTED = sorted(DRIVER_TEMPLATES)

# the project compiles every .java file together (runtime sources included) into a temp dir,
# so nothing is written inside the project that Phase 2 snapshots
JAVA_BUILD = 'out=$(mktemp -d) && javac -encoding ISO-8859-1 -d "$out" $(find . -name "*.java")'
# smoke test of the execution interface: an unknown unit must come back as status "error"
JAVA_TEST = JAVA_BUILD + ' && echo \'{"unit_id": "?", "state": {}}\' | java -cp "$out" app.Driver'
# Python: byte-compile everything with the cache outside the project; the driver is a plain module
PY_BUILD = 'PYTHONPYCACHEPREFIX=$(mktemp -d) python3 -m compileall -q .'
PY_TEST = PY_BUILD + ' && echo \'{"unit_id": "?", "state": {}}\' | python3 -B unit_driver.py'
# Go: the project is one module (go.mod at its root); the driver is its own main package
GO_BUILD = "go build ./... && go vet ./..."
GO_TEST = GO_BUILD + ' && echo \'{"unit_id": "?", "state": {}}\' | go run ./cmd/unitdriver'
COMMANDS = {
    "java": (".java", JAVA_BUILD, JAVA_TEST),
    "python": (".py", PY_BUILD, PY_TEST),
    "go": (".go", GO_BUILD, GO_TEST),
}


def toolchain(cfg: RunConfig) -> Toolchain:
    if cfg.language not in COMMANDS:
        raise ContractError(f"target language {cfg.language!r} is not supported yet; supported: {SUPPORTED}")
    ext, build_cmd, test_cmd = COMMANDS[cfg.language]
    base: dict[str, object] = {
        "language": cfg.language,
        "version": cfg.version,
        "file_ext": ext,
        "build_cmd": ["sh", "-c", build_cmd],
        "test_cmd": ["sh", "-c", test_cmd],
        "lint_cmd": None,
        "runtime_dir": "cobolrt",
    }
    for key, value in cfg.target_overrides.items():
        if key in base:
            base[key] = value
    return Toolchain.model_validate(base)


def _catalog_text(name: str) -> str:
    return resources.files("phase0").joinpath("catalog", name).read_text("utf-8")


def load_gaps() -> list[Gap]:
    return [Gap.model_validate(g) for g in json.loads(_catalog_text("gaps.json"))]


def load_rules() -> list[Rule]:
    return [Rule.model_validate(r) for r in json.loads(_catalog_text("rules.json"))]


def copy_runtime(language: str, dest: Path) -> list[str]:
    """Byte-identical copy of the runtime library Phase 2 verifies; returns the copied relative paths."""
    src = RUNTIME_SOURCES[language]
    if not src.is_dir():
        raise ContractError(f"runtime sources missing at {src}")
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    copied: list[str] = []
    for p in sorted(x for x in src.rglob("*") if x.is_file() and x.suffix in RUNTIME_SUFFIXES[language]):
        rel = p.relative_to(src)
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dest / rel)
        copied.append(rel.as_posix())
    return copied


def _template(*parts: str) -> Path:
    return Path(str(resources.files("phase0").joinpath("templates", *parts)))


def copy_driver_template(language: str, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(_template(DRIVER_TEMPLATES[language]), dest,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def copy_encoding_fixtures(dest: Path) -> None:
    """Kept outside driver_template/: Phase 1 copies that directory into the project, and the
    verifier's T0 lint rejects project code that opens files the COBOL program does not declare."""
    shutil.copyfile(_template("encoding", "encoding_fixtures.json"), dest)
