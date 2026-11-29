# Verifier ↔ Phase 0 integration (answers to `phase0/TEAM_NOTES.md`)

*Verifier owner's replies, 29 Nov 2026, branch `nan-v2` (based on `phase2`).*

## Answers to the Phase 0 notes

| # | Phase 0 request | Answer / change |
|---|---|---|
| 1 | Phase 0 imports `verifier.cobol` as a library (ADR-0001) | **Approved.** The verifier now pins every name Phase 0, the adapter and the planner import (`tests/unit/test_team_api_contract.py`). A verifier change that would break you fails in the verifier's own suite first. |
| 2 | Pass `config.yaml: source.dialect` through? | **Done, with a single shared rule.** `verifier.config.config_for_dialect(dialect)` is used by both the Phase 2 adapter and Phase 0's `make_toolbox`. `default` behaves exactly as before. Any other dialect is **refused with a reason** (adapter: red `build_error`; `phase0 build`: contract error, exit 2). The verifier's layout model (`binary-size 1-2-4-8`) and interpreter are validated for `-std=default` only, and e.g. `-std=ibm` changes COMP sizes. Silently passing it through would make both the KB and the oracle model wrong. |
| 3 | Driver template vs T0 lint | Unchanged for Java. The new Python and Go templates do no file I/O and pass T0 (checked end to end). The verifier's Python/Go T0 now allows `json` / `encoding/json`, which the drivers need. |
| 4 | Review the encoding fixtures | **Reviewed, all consistent.** `tests/unit/test_phase0_encoding_fixtures.py` round-trips every decimal fixture through `verifier.inputs.encode` (DISPLAY, COMP-3, COMP-5 wrap, P-scaling, pure fraction) and rebuilds the group bytes (`303132303075`). Negative zero is skipped with a reason: it only arises from ACCEPT/MOVE, not from the value encoder. Note: the fixture file mentions `tests/phase0/test_encoding.py`, which does not exist; the checks live in the two files named here and in `tests/phase0/test_target.py`. |
| 5 | Paragraph `end_line` before a SECTION header | **Fixed** in `verifier/cobol/parser.py` (your suggested one-liner), with a regression test. |
| 6 | `datadiv` errors on CardDemo | **CSUTLDTC fixed**: `OCCURS … DEPENDING ON X OF Y` (qualified name) now parses. The qualifiers go to the new field `DataItem.depending_on_qualifiers`; `depending_on` is unchanged. **CBSTM03A is not a verifier bug**: copybook `CUSTREC.cpy` is indented with TAB characters. GnuCOBOL 3.2 itself expands them and cuts the line at column 72 (`PIC X(25).` becomes `PIC X(2`). `cobc -fsyntax-only` rejects the program with "unbalanced parentheses". The verifier agrees with its oracle. That program needs its tabs expanded (or `-fformat=variable`) before it is in scope. |
| 7 | Free-format detection with deep indentation | **Fixed**: `detect_format` decides "free" when an `IDENTIFICATION DIVISION` / `PROGRAM-ID` header starts in columns 1–7 (in fixed format these must be in Area A, column 8+). The old vote is still used otherwise. |

## Target languages

`phase0 build` now accepts `target.language: java | python | go` (`phase0/phase0/target.py`):

| | build_cmd | test_cmd (driver smoke test) | runtime copied to `kb/target/runtime` | driver template |
|---|---|---|---|---|
| java | `javac` into a temp dir | `java app.Driver` | `runtimes/java/src/cobolrt/*.java` | `driver_java/` |
| python | `compileall` (cache outside the project) | `python3 unit_driver.py` | `runtimes/python/cobolrt/` (`*.py`, `py.typed`) | `driver_python/unit_driver.py` |
| go | `go build ./... && go vet ./...` | `go run ./cmd/unitdriver` | `runtimes/go/cobolrt/` (`*.go`, `go.mod`) | `driver_go/cmd/unitdriver/main.go` |

Anything else is refused with the list of supported languages.

## Checked end to end

`python -m tools.chain_demo PROGRAM LANG [--bug-sed OLD NEW]` builds a workspace and then:
1. runs `phase0 build`;
2. stages the corpus translation plus Phase 0's driver template;
3. submits, runs `adapters/verifiers/nan/bin/phase2 check`, and prints the verdict.

The same flow runs as the slow e2e test `tests/e2e/test_phase0_chain_e2e.py`. Results on DIVREM:

| language | correct translation | seeded bug (WS-QUOT-R PIC S9(2)V9 narrowed to one integer digit) |
|---|---|---|
| java | green, 7/7 units | red, `VALUE_MISMATCH … WS-QUOT-R`, `kb_refs: [G-OVERFLOW, G-TRUNCATE]` |
| python | green, 7/7 units | red, same finding, mapped to `ws_quot_r:int` |
| go | green, 7/7 units | red, same finding, mapped to `WsQuotR:int64` |

## Still open for the harness side (not verifier code)

- The harness profile is Java-only (`extras/cobol_java`). Translating to Python or Go with the agent needs an `extras/cobol_python` / `extras/cobol_go` profile with prompts and naming conventions (Python: snake_case module, class and methods; Go: a `package main` directory per program, exported PascalCase). The verifier, Phase 0 and the adapter already accept those languages.
- `tests/phase0/test_catalog.py::test_every_referenced_gap_exists` fails on `phase2`: it scans for gap ids in code that is no longer on this branch (it finds none). This predates these changes.
