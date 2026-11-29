"""Phase 2 review of Phase 0's encoding fixtures (Phase 0 TEAM_NOTES 4, agreement section 10).

Every decimal fixture's canonical text must round-trip through the verifier's own encoder/decoder for that
PICTURE and USAGE (same value, same scale), and the group fixture's bytes must equal the verifier's
record encoding of its elementary items."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from verifier.cobol.lexer import map_lines, tokenize
from verifier.cobol.parser import parse_source
from verifier.inputs.encode import decode_elementary, encode_elementary

FIXTURES = Path(__file__).resolve().parents[2] / "phase0" / "phase0" / "templates" / "encoding" / "encoding_fixtures.json"
pytestmark = pytest.mark.skipif(not FIXTURES.exists(), reason="Phase 0 is not on this branch")


def _load() -> dict[str, Any]:
    return dict(json.loads(FIXTURES.read_text("utf-8")))


def _item(pic: str, usage: str) -> Any:
    use = "" if usage == "DISPLAY" else f" {usage}"
    src = (f"IDENTIFICATION DIVISION.\nPROGRAM-ID. ENC.\nDATA DIVISION.\nWORKING-STORAGE SECTION.\n"
           f"01 WS-X PIC {pic}{use}.\nPROCEDURE DIVISION.\nMAIN-PARA.\nSTOP RUN.\n")
    text = '#line 1 "T.cbl"\n' + "\n".join(" " + ln for ln in src.splitlines())
    [p] = parse_source(tokenize(map_lines(text, "T.cbl")), "T.cbl")
    assert not p.parse_errors, p.parse_errors
    return p.resolve("WS-X")


def _decimal_cases() -> list[dict[str, Any]]:
    return _load()["decimal"] if FIXTURES.exists() else []


@pytest.mark.parametrize("case", _decimal_cases(), ids=lambda c: str(c["case"]))
def test_decimal_fixture_round_trips_through_the_verifier_encoder(case: dict[str, Any]) -> None:
    item = _item(case["pic"], case["usage"])
    want = Decimal(case["unscaled"]).scaleb(-case["scale"])
    assert Decimal(case["canonical"]) == want  # the canonical text states the fixture's value
    if case["negative_zero"]:
        pytest.skip("negative zero only arises from ACCEPT/MOVE paths, not from the value encoder")
    data = encode_elementary(item, case["canonical"])
    assert len(data) == item.size
    assert Decimal(decode_elementary(item, data)) == want


def test_group_fixture_matches_verifier_record_encoding() -> None:
    g = _load()["group"][0]
    a, b = _item("9(3)", "DISPLAY"), _item("S9(3)", "DISPLAY")
    data = encode_elementary(a, "12") + encode_elementary(b, "-5")
    assert data.hex() == g["bytes_hex"]
    assert data.decode("latin-1") == g["canonical"]
