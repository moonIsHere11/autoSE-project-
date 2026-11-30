# Migration report

Input `/mnt/d/IIITH/sem5/autose/course_project/bench/repos/health-apis` -> `/mnt/d/IIITH/sem5/autose/course_project/out/ablation/health-apis/harness/r1/migrated` (branch `main`: verified code only). Target java 17. LLM `claudecode:claude-haiku-5-5`.
KB `f33e308c508cc749`, overlay `f33e308c508c+0`. Gate tier `bounded`.

## Summary

| | |
| --- | --- |
| Work packages | 29: blocked 3, failed 1, merged 25 |
| Paragraphs verified | 0: proven 0 (-), bounded 0 (-), tested 0 (-), unchecked 0 |
| Repair rounds (red submission with a counterexample, then fixed) | 0 (0 distinct failure signatures) |
| Lanes | verified (against GnuCOBOL): 0/0 merged; tests (QA-written tests, no COBOL oracle): 25/29 merged |
| Module gates | m01: no verified-lane package merged, m02: no verified-lane package merged, m03: nothing merged, m04: no verified-lane package merged, m05: no verified-lane package merged |
| LLM tokens | in 4,742,948, out 1,000,991 |

## What the levels mean

- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded model checking, or deductive contracts).
- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses allow, with loops unrolled to a bound.
- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in `ledger.json`). Testing is evidence, not proof.
- A program is **composed** when every program it CALLs was verified first and its own tests ran against those verified callees on both sides (the COBOL oracle links the real callees).
- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the COBOL's own output.

## Modules

| module | packages | gate | proven | bounded | tested |
| --- | --- | --- | --- | --- | --- |
| m01 | 17 | no verified-lane package merged | 0 | 0 | 0 |
| m02 | 6 | no verified-lane package merged | 0 | 0 | 0 |
| m03 | 3 | nothing merged | 0 | 0 | 0 |
| m04 | 2 | no verified-lane package merged | 0 | 0 | 0 |
| m05 | 1 | no verified-lane package merged | 0 | 0 | 0 |

## Programs

| program | package | lane | status | proven/bounded/tested | calls | composed |
| --- | --- | --- | --- | --- | --- | --- |
| HCAPDB01 | WP-HCAPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCAPDB02 | WP-HCAPDB02 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCATDB01 | WP-HCATDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCAVDB01 | WP-HCAVDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCAZERRS | WP-HCAZERRS | tests (uses EXEC CICS) | merged | QA tests | - | - |
| HCAZMENU | WP-HCAZMENU | tests (uses EXEC CICS) | merged | QA tests | - | - |
| HCIMDB01 | WP-HCIMDB01 | tests (uses EXEC SQL, uses EXEC CICS) | failed | QA tests | - | - |
| HCIPDB01 | WP-HCIPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCITDB01 | WP-HCITDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCIVDB01 | WP-HCIVDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCM1BI01 | WP-HCM1BI01 | tests (uses EXEC CICS) | blocked | QA tests | HCAZERRS, HCIMDB01 | - |
| HCM1PL01 | WP-HCM1PL01 | tests (uses EXEC CICS) | blocked | QA tests | HCM1BI01, HCP1BI01 | - |
| HCMABA01 | WP-HCMABA01 | tests (uses EXEC CICS) | merged | QA tests | HCAZERRS, HCMADB01, HCMADB02 | yes |
| HCMADB01 | WP-HCMADB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCMADB02 | WP-HCMADB02 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCMAPL01 | WP-HCMAPL01 | tests (uses EXEC CICS) | merged | QA tests | HCMABA01, HCP1BI01 | yes |
| HCMRESTW | WP-HCMRESTW | tests (uses EXEC CICS) | blocked | QA tests | HCM1BA01, HCM1BI01, HCM1BU01 | - |
| HCP1BA01 | WP-HCP1BA01 | tests (uses EXEC CICS) | merged | QA tests | HCAPDB01, HCAPDB02, HCAZERRS | yes |
| HCP1BI01 | WP-HCP1BI01 | tests (uses EXEC CICS) | merged | QA tests | HCAZERRS, HCIPDB01 | yes |
| HCP1PL01 | WP-HCP1PL01 | tests (uses EXEC CICS) | merged | QA tests | HCP1BA01, HCP1BI01 | yes |
| HCPRESTW | WP-HCPRESTW | tests (uses EXEC CICS) | merged | QA tests | HCP1BA01, HCP1BI01, HCP1BU01 | - |
| HCT1BA01 | WP-HCT1BA01 | tests (uses EXEC CICS) | merged | QA tests | HCATDB01, HCAZERRS | yes |
| HCT1BI01 | WP-HCT1BI01 | tests (uses EXEC CICS) | merged | QA tests | HCAZERRS, HCITDB01 | yes |
| HCT1PL01 | WP-HCT1PL01 | tests (uses EXEC CICS) | merged | QA tests | HCP1BI01, HCT1BA01, HCT1BI01 | yes |
| HCTRESTW | WP-HCTRESTW | tests (uses EXEC CICS) | merged | QA tests | HCT1BA01, HCT1BI01, HCT1BU01 | - |
| HCV1BA01 | WP-HCV1BA01 | tests (uses EXEC CICS) | merged | QA tests | HCAVDB01, HCAZERRS | yes |
| HCV1BI01 | WP-HCV1BI01 | tests (uses EXEC CICS) | merged | QA tests | HCAZERRS, HCIVDB01 | yes |
| HCV1PL01 | WP-HCV1PL01 | tests (uses EXEC CICS) | merged | QA tests | HCP1BI01, HCT1BI01, HCV1BA01, HCV1BI01 | yes |
| LGUCUS01 | WP-LGUCUS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |

## Counterexample-guided repair

- No counterexamples: every package was green on its first submission.

## Not merged

| package | status | reason |
| --- | --- | --- |
| WP-HCIMDB01 | failed | max_steps after 1 submission(s) |
| WP-HCM1BI01 | blocked | callee package(s) not merged: WP-HCIMDB01 |
| WP-HCM1PL01 | blocked | callee package(s) not merged: WP-HCM1BI01 |
| WP-HCMRESTW | blocked | callee package(s) not merged: WP-HCM1BI01 |

## Knowledge base during the run

- Team notes: 0
- Agent findings: 1 (rejected 1)
  - F-0001 [rejected] wrong_fact app.method.Hcimdb01Test: no-row and SQLCODE -913 first-fetch cases expect count 0: Suspected test dispute. These cases pass commarea(MAX_CA, ...), which leaves CA-NUM-MEDICATIONS bytes 18-19 as spaces. In COBOL, CA-NUM-MEDICATIONS (PIC 99 COMP-3) is written only by LOAD-COMMAREA (co (evidence not found: src:src/test/java/app/method/Hcimdb01Test.java:78-100)

Run state: `/mnt/d/IIITH/sem5/autose/course_project/out/ablation/health-apis/harness/r1/state.json`; events: `/mnt/d/IIITH/sem5/autose/course_project/out/ablation/health-apis/harness/r1/runs/events.jsonl`; evidence per package: `/mnt/d/IIITH/sem5/autose/course_project/out/ablation/health-apis/harness/r1/migrated/verification`.
