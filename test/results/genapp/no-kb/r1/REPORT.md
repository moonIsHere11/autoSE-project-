# Migration report

Input `/home/mohit/Acads/sem_5/autose/autoSE-project-/.claude/worktrees/bench-medium-haiku/bench/repos/genapp` -> `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/genapp/no-kb/r1/migrated` (branch `main`: verified code only). Target java 17. LLM `claudecode:claude-haiku-5-5`.
KB `c5ebf4e395cc2848`, overlay `c5ebf4e395cc+0`. Gate tier `bounded`.

## Summary

| | |
| --- | --- |
| Work packages | 31: failed 2, merged 29 |
| Paragraphs verified | 0: proven 0 (-), bounded 0 (-), tested 0 (-), unchecked 0 |
| Repair rounds (red submission with a counterexample, then fixed) | 0 (0 distinct failure signatures) |
| Lanes | verified (against GnuCOBOL): 0/0 merged; tests (QA-written tests, no COBOL oracle): 29/31 merged |
| Module gates | m01: no verified-lane package merged, m02: no verified-lane package merged, m03: no verified-lane package merged, m04: no verified-lane package merged, m05: no verified-lane package merged, m06: no verified-lane package merged |
| LLM tokens | in 4,554,369, out 849,798 |

## What the levels mean

- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded model checking, or deductive contracts).
- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses allow, with loops unrolled to a bound.
- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in `ledger.json`). Testing is evidence, not proof.
- A program is **composed** when every program it CALLs was verified first and its own tests ran against those verified callees on both sides (the COBOL oracle links the real callees).
- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the COBOL's own output.

## Modules

| module | packages | gate | proven | bounded | tested |
| --- | --- | --- | --- | --- | --- |
| m01 | 15 | no verified-lane package merged | 0 | 0 | 0 |
| m02 | 11 | no verified-lane package merged | 0 | 0 | 0 |
| m03 | 2 | no verified-lane package merged | 0 | 0 | 0 |
| m04 | 1 | no verified-lane package merged | 0 | 0 | 0 |
| m05 | 1 | no verified-lane package merged | 0 | 0 | 0 |
| m06 | 1 | no verified-lane package merged | 0 | 0 | 0 |

## Programs

| program | package | lane | status | proven/bounded/tested | calls | composed |
| --- | --- | --- | --- | --- | --- | --- |
| LGACDB01 | WP-LGACDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGACDB02 | WP-LGACDB02 | tests (uses EXEC SQL, uses EXEC CICS) | failed | QA tests | LGSTSQ | - |
| LGACUS01 | WP-LGACUS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGACVS01 | WP-LGACVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGAPDB01 | WP-LGAPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGAPOL01 | WP-LGAPOL01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGAPVS01 | WP-LGAPVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGASTAT1 | WP-LGASTAT1 | tests (uses EXEC CICS) | merged | QA tests | - | - |
| LGDPDB01 | WP-LGDPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGDPOL01 | WP-LGDPOL01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGDPVS01 | WP-LGDPVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGICDB01 | WP-LGICDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGICUS01 | WP-LGICUS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGICVS01 | WP-LGICVS01 | tests (uses EXEC CICS) | merged | QA tests | - | - |
| LGIPDB01 | WP-LGIPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGIPOL01 | WP-LGIPOL01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGIPVS01 | WP-LGIPVS01 | tests (uses EXEC CICS) | merged | QA tests | - | - |
| LGSETUP | WP-LGSETUP | tests (uses EXEC CICS) | merged | QA tests | - | - |
| LGSTSQ | WP-LGSTSQ | tests (uses EXEC CICS) | merged | QA tests | - | - |
| LGTESTC1 | WP-LGTESTC1 | tests (uses EXEC CICS) | failed | QA tests | LGACUS01, LGICUS01, LGUCUS01 | - |
| LGTESTP1 | WP-LGTESTP1 | tests (uses EXEC CICS) | merged | QA tests | LGAPOL01, LGDPOL01, LGIPOL01, LGUPOL01 | yes |
| LGTESTP2 | WP-LGTESTP2 | tests (uses EXEC CICS) | merged | QA tests | LGAPOL01, LGDPOL01, LGIPOL01, LGUPOL01 | yes |
| LGTESTP3 | WP-LGTESTP3 | tests (uses EXEC CICS) | merged | QA tests | LGAPOL01, LGDPOL01, LGIPOL01, LGUPOL01 | yes |
| LGTESTP4 | WP-LGTESTP4 | tests (uses EXEC CICS) | merged | QA tests | LGAPOL01, LGDPOL01, LGIPOL01 | yes |
| LGUCDB01 | WP-LGUCDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGUCUS01 | WP-LGUCUS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGUCVS01 | WP-LGUCVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGUPDB01 | WP-LGUPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGUPOL01 | WP-LGUPOL01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGUPVS01 | WP-LGUPVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | yes |
| LGWEBST5 | WP-LGWEBST5 | tests (uses EXEC CICS) | merged | QA tests | - | - |

## Counterexample-guided repair

- No counterexamples: every package was green on its first submission.

## Not merged

| package | status | reason |
| --- | --- | --- |
| WP-LGTESTC1 | failed | max_steps after 0 submission(s) |
| WP-LGACDB02 | failed | max_steps after 1 submission(s) |

## Knowledge base during the run

- Team notes: 0
- Agent findings: 0 (none)

Run state: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/genapp/no-kb/r1/state.json`; events: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/genapp/no-kb/r1/runs/events.jsonl`; evidence per package: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/genapp/no-kb/r1/migrated/verification`.
