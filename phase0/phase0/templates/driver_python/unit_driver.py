"""Execution interface (agreement 4.2) for Python targets.

Reads one request from stdin, {"unit_id": "CALC-FEE", "state": {"WS-AMOUNT": "123.45"}}, runs the unit and
writes {"unit_id": ..., "status": "ok"|"error", "message": ..., "state": {...}} to stdout.

Phase 1 fills UNITS: one entry per translated unit, mapping the input state (field_id -> canonical value) to
the output state. A unit signals a COBOL runtime failure by raising UnitError; any other exception is a bug
and ends the driver. No file I/O here: the verifier's T0 lint rejects files the COBOL program does not declare.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable

State = dict[str, str]


class UnitError(Exception):
    """A COBOL runtime failure inside a unit (reported as status "error")."""


UNITS: dict[str, Callable[[State], State]] = {}
# UNITS["CALC-FEE"] = lambda state: Prog.from_state(state).calc_fee().to_state()


def handle(request: dict[str, object]) -> dict[str, object]:
    unit_id = str(request.get("unit_id"))
    raw = request.get("state") or {}
    state: State = {}
    if isinstance(raw, dict):
        state = {str(k): str(v) for k, v in raw.items()}
    unit = UNITS.get(unit_id)
    if unit is None:
        return {"unit_id": unit_id, "status": "error",
                "message": f"unknown unit_id {unit_id}; known: {sorted(UNITS)}", "state": state}
    try:
        out = unit(dict(state))
    except UnitError as exc:
        return {"unit_id": unit_id, "status": "error", "message": str(exc), "state": state}
    return {"unit_id": unit_id, "status": "ok", "message": None, "state": out}


def main() -> None:
    request = json.loads(sys.stdin.read())
    sys.stdout.write(json.dumps(handle(request)) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
