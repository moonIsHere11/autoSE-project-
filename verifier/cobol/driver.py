"""Driver programs for subprograms (leaf-first verification of programs entered through CALL).

A subprogram (PROCEDURE DIVISION USING) cannot run on its own. To test it differentially, the
verifier synthesizes, inside its workspace copies only, a driver pair:

* a COBOL driver: a WORKING-STORAGE copy of every LINKAGE record (same layout), one `ACCEPT` per
  elementary item (in declaration order), `CALL 'SUB' USING record ...` (BY REFERENCE), one
  `DISPLAY "NAME=" NAME` per elementary item, `DISPLAY "RETURN-CODE=" RETURN-CODE`, `GOBACK` (so the
  exit code is the subprogram's RETURN-CODE);
* a Java driver doing the same through the CALL convention (`langpacks/java/driver.py`).

The GnuCOBOL oracle is `cobc -x DRIVER.cbl SUB.cbl [callees]`. Coverage comes from the subprogram's
own trace events; the driver never appears as a program in the report.

Only LINKAGE shapes whose driver is exact are accepted: elementary items with a numeric (DISPLAY,
COMP, COMP-3, COMP-5; at most 18 digits, no P scaling) or alphanumeric/alphabetic PICTURE, groups of
those, unique names. Anything else (OCCURS, REDEFINES, FILLER, edited pictures, JUSTIFIED, SYNC, ...)
gives a NOT_APPLICABLE reason instead of a driver.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from verifier.cobol.datadiv import DataItem
from verifier.cobol.ir import linkage_issues
from verifier.cobol.syntax import Program

_USAGES = ("DISPLAY", "COMP", "COMP-3", "COMP-5")


@dataclass(frozen=True)
class DriverField:
    """One elementary LINKAGE item: where it lives in the argument arrays and how to (de)code it."""

    name: str
    record: int  # index of its USING parameter
    offset: int
    size: int
    numeric: bool
    pic: str  # PICTURE text (numeric) — for cobolrt.Pic.parse
    usage: str
    sign: str  # "", "LEADING", "TRAILING SEPARATE", "LEADING SEPARATE" (cobolrt.Pic.parse sign argument)


@dataclass
class DriverSpec:
    subprogram: str
    program_id: str
    source_rel: str
    text: str  # fixed-format source (also valid free format: code starts in column 8, no comments)
    records: list[tuple[str, int]] = field(default_factory=list)  # (USING record, byte size)
    fields: list[DriverField] = field(default_factory=list)


def _check_item(it: DataItem) -> str | None:
    if it.level == 66:
        return f"RENAMES ({it.name})"
    if it.is_filler:
        return f"FILLER in LINKAGE record ({it.line})"
    if it.occurs:
        return f"OCCURS ({it.name})"
    if it.redefines:
        return f"REDEFINES ({it.name})"
    if it.justified or it.sync or it.blank_when_zero:
        return f"JUSTIFIED/SYNCHRONIZED/BLANK WHEN ZERO ({it.name})"
    if it.is_group:
        return None
    pic = it.pic
    if pic is None:
        return f"elementary item without PICTURE ({it.name})"
    if it.usage not in _USAGES:
        return f"USAGE {it.usage} ({it.name})"
    if pic.category in ("alphanumeric", "alphabetic"):
        return None if it.usage == "DISPLAY" else f"USAGE {it.usage} on {pic.category} ({it.name})"
    if pic.category != "numeric":
        return f"{pic.category} item {it.name}"
    if "P" in pic.expanded:
        return f"P scaling ({it.name} PIC {pic.raw})"
    if pic.digits > 18:
        return f"more than 18 digits ({it.name})"
    return None


def _sign(it: DataItem) -> str:
    return f"{it.sign or ''}{' SEPARATE' if it.sign_separate else ''}".strip()


def _declaration(it: DataItem) -> list[str]:
    head = f"       {it.level:02d} {it.name}"
    if it.is_group:
        return [head + "."]
    assert it.pic is not None
    lines = [head, f"           PIC {it.pic.raw}"]
    if it.usage != "DISPLAY":
        lines.append(f"           USAGE {it.usage}")
    if it.sign:
        lines.append(f"           SIGN IS {it.sign}{' SEPARATE CHARACTER' if it.sign_separate else ''}")
    lines[-1] += "."
    return lines


def driver_program_id(sub: str, taken: set[str]) -> str:
    base = "VDRV" + hashlib.sha256(sub.encode()).hexdigest()[:8].upper()
    pid, k = base, 0
    while pid in taken:
        k += 1
        pid = f"{base}{k}"
    return pid


def make_driver(sub: Program, taken: set[str]) -> DriverSpec | str:
    """The COBOL driver for subprogram `sub`, or why no exact driver can be generated."""
    if not sub.using:
        return "subprogram has no PROCEDURE DIVISION USING parameters"
    issues = linkage_issues(sub)
    if issues:
        return issues[0]
    records = {r.name: r for r in sub.linkage}
    pid = driver_program_id(sub.program_id, taken)
    rel = str(PurePosixPath(sub.source_file).parent / f"{pid}.cbl")
    rel = rel[2:] if rel.startswith("./") else rel
    spec = DriverSpec(sub.program_id, pid, rel, "")
    data: list[str] = []
    names: list[str] = []
    for k, name in enumerate(sub.using):
        rec = records[name]
        spec.records.append((name, rec.size))
        for it in rec.walk():
            if it.level == 88:
                continue
            why = _check_item(it)
            if why is not None:
                return f"no exact driver for LINKAGE item {rec.name}: {why}"
            names.append(it.name)
            data.extend(_declaration(it))
            if it.is_elementary:
                assert it.pic is not None
                spec.fields.append(DriverField(it.name, k, it.offset, it.unit_size, it.is_numeric, it.pic.raw,
                                               it.usage, _sign(it)))
    if len(set(names)) != len(names) or "RETURN-CODE" in names:
        return "LINKAGE data names are not unique (the driver DISPLAYs every item by name)"
    if not spec.fields:
        return "LINKAGE records have no elementary items"
    proc = ["       PROCEDURE DIVISION.", "       DRIVER-MAIN."]
    proc += [f"           ACCEPT {f.name}" for f in spec.fields]
    proc.append(f"           CALL '{sub.program_id}' USING")
    proc += [f"               {name}" for name, _size in spec.records]
    proc.append("           END-CALL")
    for f in spec.fields:
        proc += [f'           DISPLAY "{f.name}="', f"               {f.name}"]
    proc += ['           DISPLAY "RETURN-CODE=" RETURN-CODE', "           GOBACK."]
    head = ["       IDENTIFICATION DIVISION.", f"       PROGRAM-ID. {pid}.", "       DATA DIVISION.",
            "       WORKING-STORAGE SECTION."]
    spec.text = "\n".join(head + data + proc) + "\n"
    return spec


def preprocessed_text(spec: DriverSpec) -> str:
    """What `cobc -E` makes of the driver (it has no COPY/REPLACE): the code area with a #line marker."""
    body = [ln[7:72] for ln in spec.text.splitlines()]
    return f'#line 1 "{spec.source_rel}"\n' + "\n".join(body) + "\n"
