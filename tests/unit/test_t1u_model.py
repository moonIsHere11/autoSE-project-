"""T1u for Python/Go (reference = validated COBOL interpreter): value encoding, comparison and parsing."""

from __future__ import annotations

import json
import random

import pytest

from verifier.tiers import t1u_model as M


def _num(digits: int = 5, scale: int = 2, signed: bool = True, kind: str = "int") -> M.Slot:
    return M.Slot("WS-A", "ws_a", kind, digits, scale, signed, digits, "WS-A")


def test_cobol_text_and_model_value_round_trip() -> None:
    s = _num()
    assert M._cobol_text(s, -12345) == "-123.45"
    assert M._model_value(s, "-123.45") == -12345
    assert M._model_value(s, "+000.10") == 10
    i = _num(scale=0)
    assert M._cobol_text(i, 7) == "7" and M._model_value(i, "7") == 7


def test_random_values_stay_in_the_pic_domain() -> None:
    rng = random.Random(1)
    u = _num(digits=3, scale=1, signed=False)
    for _ in range(500):
        v = M._random_value(u, rng)
        assert isinstance(v, int) and 0 <= v <= 999
    x = M.Slot("WS-X", "ws_x", "str", 0, 0, False, 4, "WS-X")
    assert all(len(str(M._random_value(x, rng))) == 4 for _ in range(50))


def test_differs_is_exact_and_knows_decimals() -> None:
    s = _num()
    assert not M._differs(s, 12345, 12345)
    assert M._differs(s, 12345, -12345)
    assert M._differs(s, 12345, "12345")  # wrong representation is a mismatch
    assert not M._differs(_num(kind="dec"), 12345, {"dec": "123.45"})
    assert M._differs(_num(kind="dec"), 12345, {"dec": "123.4"})
    assert not M._differs(s, None, 1)  # model could not decode: no evidence either way
    x = M.Slot("WS-X", "ws_x", "str", 0, 0, False, 3, "WS-X")
    assert M._differs(x, "AB ", "AB") and not M._differs(x, "AB ", "AB ")


def test_parse_requires_one_result_per_state() -> None:
    text = "noise\n" + "\n".join(M.MARK + json.dumps({"out": {"ws_a": i}}) for i in range(3))
    assert [r["out"]["ws_a"] for r in M._parse(text, 3, b"")] == [0, 1, 2]
    with pytest.raises(M._HarnessError, match="2/3"):
        M._parse("\n".join(text.splitlines()[:-1]), 3, b"traceback")
