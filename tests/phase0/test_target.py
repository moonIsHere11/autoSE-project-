from __future__ import annotations

import filecmp
import json
from decimal import Decimal
from pathlib import Path

import pytest
from phase0.target import RUNTIME_SOURCES, _template, copy_runtime, toolchain
from phase0.workspace import ContractError, RunConfig

from verifier.inputs.encode import canonical_text

REPO = Path(__file__).resolve().parents[2]


def cfg() -> RunConfig:
    return RunConfig(run_id=None, entry=None, dialect="default", compile_flags=[], language="java", version="21")


def test_runtime_is_byte_identical(tmp_path: Path) -> None:
    """The comparison Phase 2's adapter makes (filecmp.dircmp of runtime_dir vs kb/target/runtime)."""
    copied = copy_runtime("java", tmp_path / "rt")
    assert len(copied) >= 10
    cmp = filecmp.dircmp(RUNTIME_SOURCES["java"], tmp_path / "rt")
    assert cmp.left_only == [] and cmp.right_only == [] and cmp.diff_files == []
    for rel in copied:
        assert (RUNTIME_SOURCES["java"] / rel).read_bytes() == (tmp_path / "rt" / rel).read_bytes()


def test_toolchain_defaults_and_overrides() -> None:
    tc = toolchain(cfg())
    assert tc.runtime_dir == "cobolrt" and tc.file_ext == ".java"
    c = cfg()
    c.target_overrides = {"runtime_dir": "rt", "ignored_key": 1}
    assert toolchain(c).runtime_dir == "rt"


def test_driver_template_has_no_file_io() -> None:
    """The verifier's T0 lint rejects project code that opens undeclared files (found in e2e)."""
    for p in _template("driver_java").rglob("*.java"):
        text = p.read_text("utf-8")
        for banned in ("java.nio.file", "FileInputStream", "FileReader", "Paths.get"):
            assert banned not in text, (p.name, banned)


def test_encoding_fixtures_match_verifier() -> None:
    fx = json.loads(_template("encoding", "encoding_fixtures.json").read_text("utf-8"))
    for case in fx["decimal"]:
        value = Decimal(case["unscaled"]).scaleb(-case["scale"])
        text = canonical_text(value, case["scale"])
        if case["negative_zero"]:
            text = "-" + text
        assert text == case["canonical"], case["case"]
    for case in fx["alnum"]:
        assert case["value"][: case["length"]].ljust(case["length"]) == case["canonical"]
    for case in fx["group"]:
        assert bytes.fromhex(case["bytes_hex"]).decode("latin-1") == case["canonical"]


def test_python_and_go_toolchains() -> None:
    for lang, ext in (("python", ".py"), ("go", ".go")):
        c = cfg()
        c.language = lang
        tc = toolchain(c)
        assert tc.language == lang and tc.file_ext == ext and tc.runtime_dir == "cobolrt"
        assert tc.build_cmd[:2] == ["sh", "-c"] and "unit_id" in tc.test_cmd[2]


def test_unsupported_language_names_the_supported_ones() -> None:
    c = cfg()
    c.language = "ruby"
    with pytest.raises(ContractError, match=r"go.*java.*python"):
        toolchain(c)


def test_python_and_go_runtimes_are_byte_identical(tmp_path: Path) -> None:
    for lang in ("python", "go"):
        copied = copy_runtime(lang, tmp_path / lang)
        assert copied and not any(c.endswith(".pyc") or "__pycache__" in c for c in copied)
        for rel in copied:
            assert (RUNTIME_SOURCES[lang] / rel).read_bytes() == (tmp_path / lang / rel).read_bytes()
    assert "py.typed" in copy_runtime("python", tmp_path / "p2") and "go.mod" in copy_runtime("go", tmp_path / "g2")


def test_python_driver_template_contract() -> None:
    import importlib.util

    path = _template("driver_python", "unit_driver.py")
    spec = importlib.util.spec_from_file_location("unit_driver_under_test", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    import sys
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # never leave __pycache__ in the template
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = old
    unknown = mod.handle({"unit_id": "?", "state": {"A": "1"}})
    assert unknown["status"] == "error" and unknown["state"] == {"A": "1"}
    mod.UNITS["ADD-ONE"] = lambda s: {"A": str(int(s["A"]) + 1)}
    assert mod.handle({"unit_id": "ADD-ONE", "state": {"A": "1"}}) == {
        "unit_id": "ADD-ONE", "status": "ok", "message": None, "state": {"A": "2"}}


def test_driver_templates_have_no_file_io() -> None:
    for name, banned in (("driver_python", ("open(", "pathlib", "shutil")), ("driver_go", ("os.Open", "os.Create",
                                                                                         "ioutil.ReadFile"))):
        for p in _template(name).rglob("*"):
            if p.is_file() and p.suffix in (".py", ".go"):
                for b in banned:
                    assert b not in p.read_text("utf-8"), (p.name, b)
