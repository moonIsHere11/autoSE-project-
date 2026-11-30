# Migration report

Input `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/bench/repos/carddemo` -> `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/out/ablation/carddemo/harness/r1/migrated` (branch `main`: verified code only). Target java 17. LLM `claudecode:claude-haiku-5-5`.
KB `d64cce869b87f29e`, overlay `d64cce869b87+1.b1b08d34`. Gate tier `bounded`.

## Summary

| | |
| --- | --- |
| Work packages | 31: failed 6, merged 25 |
| Paragraphs verified | 0: proven 0 (-), bounded 0 (-), tested 0 (-), unchecked 0 |
| Repair rounds (red submission with a counterexample, then fixed) | 0 (0 distinct failure signatures) |
| Lanes | verified (against GnuCOBOL): 0/0 merged; tests (QA-written tests, no COBOL oracle): 25/31 merged |
| Module gates | m01: no verified-lane package merged, m02: no verified-lane package merged, m03: no verified-lane package merged, m04: nothing merged, m05: no verified-lane package merged |
| LLM tokens | in 9,501,335, out 974,408 |

## What the levels mean

- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded model checking, or deductive contracts).
- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses allow, with loops unrolled to a bound.
- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in `ledger.json`). Testing is evidence, not proof.
- A program is **composed** when every program it CALLs was verified first and its own tests ran against those verified callees on both sides (the COBOL oracle links the real callees).
- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the COBOL's own output.

## Modules

| module | packages | gate | proven | bounded | tested |
| --- | --- | --- | --- | --- | --- |
| m01 | 12 | no verified-lane package merged | 0 | 0 | 0 |
| m02 | 12 | no verified-lane package merged | 0 | 0 | 0 |
| m03 | 5 | no verified-lane package merged | 0 | 0 | 0 |
| m04 | 1 | nothing merged | 0 | 0 | 0 |
| m05 | 1 | no verified-lane package merged | 0 | 0 | 0 |

## Programs

| program | package | lane | status | proven/bounded/tested | calls | composed |
| --- | --- | --- | --- | --- | --- | --- |
| CBACT01C | WP-CBACT01C | tests (uses indexed files) | merged | QA tests | CEE3ABD, COBDATFT | - |
| CBACT02C | WP-CBACT02C | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBACT03C | WP-CBACT03C | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBACT04C | WP-CBACT04C | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBCUS01C | WP-CBCUS01C | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBEXPORT | WP-CBEXPORT | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBIMPORT | WP-CBIMPORT | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBSTM03A | WP-CBSTM03A | tests (calls CEE3ABD, which is not in the estate) | merged | QA tests | CBSTM03B, CEE3ABD | - |
| CBSTM03B | WP-CBSTM03B | tests (uses indexed files) | merged | QA tests | - | - |
| CBTRN01C | WP-CBTRN01C | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBTRN02C | WP-CBTRN02C | tests (uses indexed files) | failed | QA tests | CEE3ABD | - |
| CBTRN03C | WP-CBTRN03C | tests (uses indexed files) | failed | QA tests | CEE3ABD | - |
| COACTUPC | WP-COACTUPC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COACTVWC | WP-COACTVWC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COADM01C | WP-COADM01C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COBIL00C | WP-COBIL00C | tests (uses EXEC CICS) | failed | QA tests | - | - |
| COBSWAIT | WP-COBSWAIT | tests (calls MVSWAIT, which is not in the estate) | failed | QA tests | MVSWAIT | - |
| COCRDLIC | WP-COCRDLIC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COCRDSLC | WP-COCRDSLC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COCRDUPC | WP-COCRDUPC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COMEN01C | WP-COMEN01C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| CORPT00C | WP-CORPT00C | tests (uses EXEC CICS) | merged | QA tests | CSUTLDTC | yes |
| COSGN00C | WP-COSGN00C | tests (uses EXEC CICS) | merged | QA tests | COADM01C, COMEN01C | yes |
| COTRN00C | WP-COTRN00C | tests (uses EXEC CICS) | failed | QA tests | - | - |
| COTRN01C | WP-COTRN01C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COTRN02C | WP-COTRN02C | tests (uses EXEC CICS) | merged | QA tests | CSUTLDTC | yes |
| COUSR00C | WP-COUSR00C | tests (uses EXEC CICS) | failed | QA tests | - | - |
| COUSR01C | WP-COUSR01C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COUSR02C | WP-COUSR02C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COUSR03C | WP-COUSR03C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| CSUTLDTC | WP-CSUTLDTC | tests (calls CEEDAYS, which is not in the estate) | merged | QA tests | CEEDAYS | - |

## Counterexample-guided repair

- **WP-CORPT00C** S-0001 (tests lane, QA test): app.screen.Corpt00cTest (exit 1): / FAIL message: expected <Start Date - Not a valid Month...> but was <Custom report submitted for printing ...> / FAIL no date checks: expected <[]> but was <[2026-13-05|YYYY-MM-DD, 2026-12-31|YYYY-MM-DD]>  -> fixed, QA tests pass

## Not merged

| package | status | reason |
| --- | --- | --- |
| WP-CBTRN02C | failed | attempts_exhausted after 3 submission(s) |
| WP-CBTRN03C | failed | max_steps after 1 submission(s) |
| WP-COBIL00C | failed | attempts_exhausted after 3 submission(s) |
| WP-COTRN00C | failed | max_steps after 0 submission(s) |
| WP-COUSR00C | failed | gave_up after 2 submission(s) |
| WP-COBSWAIT | failed | max_steps after 2 submission(s) |

## Knowledge base during the run

- Team notes: 0
- Agent findings: 6 (for_human 3, rejected 2, accepted 1)
  - F-0001 [for_human] verifier_gap CBACT04C.Z-GET-DB2-FORMAT-TIMESTAMP: COBOL takes FUNCTION CURRENT-DATE (wall clock). Wall clock is forbidden and Cbact04cPorts has no clock port, so the Java uses a fixed DB2 format placeholder. Tests only check layout. A Clock port woul (verifier gaps are reviewed by a human)
  - F-0002 [rejected] missing_fact CORPT00C.CSUTLDTC: Brief says callee Csutldtc is verified and merged at src/main/java/app/csutldtc/Csutldtc.java, but read_project reports no such file; list_project shows only src/main/java/app/csutldtc/package-info.ja (evidence not found: src:src/main/java/app/csutldtc/package-info.java:1)
  - F-0003 [accepted] missing_fact COTRN02C: Brief says callee CSUTLDTC is merged at src/main/java/app/csutldtc/Csutldtc.java, but list_project shows only package-info.java in app/csutldtc and read_project on that path fails. COTRN02C calls Csut
  - F-0004 [rejected] wrong_fact app.screen.Cousr00cTest: first entry send count (test_dispute): Test expects exactly 1 SEND on first entry (CDEMO-PGM-REENTER not set). COBOL MAIN-PARA line 118 PERFORMs PROCESS-ENTER-KEY, which reaches PROCESS-PAGE-FORWARD (line 282), which ends with PERFORM SEND (evidence not found: src:src/test/java/app/screen/Cousr00cTest.java:95)
  - F-0005 [for_human] verifier_gap app.cobswait.CobswaitTest: Test dispute, not an implementation bug. caseByteLayoutIsFourBytesBigEndian (lines 93-96) calls Check.eq with an int literal expected value (0, 1) and a byte array element as actual. The boxed types d (verifier gaps are reviewed by a human)
  - F-0006 [for_human] verifier_gap app.cobswait.CobswaitTest: Gate blocked by test, not implementation. CobswaitTest lines 93-96 call Check.eq with int literals (0, 1) against byte array elements. Check.eq uses Objects.equals (testkit/Check.java:32-36), so Integ (verifier gaps are reviewed by a human)

Run state: `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/out/ablation/carddemo/harness/r1/state.json`; events: `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/out/ablation/carddemo/harness/r1/runs/events.jsonl`; evidence per package: `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/out/ablation/carddemo/harness/r1/migrated/verification`.
