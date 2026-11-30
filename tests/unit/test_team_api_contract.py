"""The verifier internals other modules import (Phase 0 ADR-0001, the Phase 2 adapter, the planner).

Phase 0 reuses the verifier's COBOL front end as a library so the KB and the oracle can never disagree. This
test pins every name those modules import: a verifier change that renames or removes one fails here, in the
verifier's own suite, before it breaks the team's code. Update the list together with the importing module.
"""

from __future__ import annotations

import importlib
import inspect

import pytest

USED: dict[str, list[str]] = {
    "verifier.api": ["verify"],
    "verifier.cobol.analysis": ["parse_ident", "written_names", "channels", "literal_seeds", "nondeterminism"],
    "verifier.cobol.datadiv": ["DataDivisionError", "DataItem", "parse_pic"],
    "verifier.cobol.gnucobol": ["build_all"],
    "verifier.cobol.interp": ["CobolRuntimeError", "InterpUnsupported", "ParagraphResult", "run_paragraph"],
    "verifier.cobol.ir": ["IrProgram", "lower_program"],
    "verifier.cobol.lexer": ["LexError", "NUM", "PERIOD", "STR", "Token", "WORD", "tokenize"],
    "verifier.cobol.parser": ["ParseError", "parse_source", "split_programs"],
    "verifier.cobol.preprocess": ["Preprocessed", "detect_format", "preprocess_all"],
    "verifier.cobol.syntax": ["Paragraph", "Program", "Statement"],
    "verifier.cobol.trace": ["TraceEvent", "parse_trace"],
    "verifier.config": ["CobolConfig", "UnsupportedDialect", "VerifierConfig", "config_for_dialect"],
    "verifier.inputs.bundle": ["CaseSpec", "InputFile", "write_inputs"],
    "verifier.inputs.encode": ["EncodeError", "canonical_text", "decode_elementary", "encode_elementary"],
    "verifier.inputs.strategies": ["Generator", "ProgramInputs", "random_value"],
    "verifier.sandbox.batch": ["run_batch"],
    "verifier.sandbox.docker_runner": ["DockerRunner", "Mount"],
    "verifier.sandbox.limits": ["SandboxLimits"],
}


@pytest.mark.parametrize("module", sorted(USED))
def test_names_used_by_other_modules_still_exist(module: str) -> None:
    mod = importlib.import_module(module)
    missing = [n for n in USED[module] if not hasattr(mod, n)]
    assert not missing, f"{module} no longer provides {missing}: update Phase 0 / adapters / planner first"


def test_verify_signature_used_by_the_adapter() -> None:
    params = inspect.signature(importlib.import_module("verifier.api").verify).parameters
    for p in ("cobol", "target", "lang", "out", "mode", "units", "tiers", "previous_report", "config"):
        assert p in params, p


def test_data_item_fields_read_by_phase0() -> None:
    from verifier.cobol.datadiv import DataItem

    fields = DataItem.__dataclass_fields__  # type: ignore[attr-defined]
    for f in ("name", "level", "pic", "usage", "occurs", "depending_on", "redefines", "value", "values_88"):
        assert f in fields, f
