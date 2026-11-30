# Benchmark repositories for the ablation study

Three small COBOL repositories, all from the **X-COBOL** dataset (Ali, Manjunath, Chimalakonda, "X-COBOL: A
Dataset of COBOL Repositories", arXiv 2306.04892; Zenodo doi
[10.5281/zenodo.7968845](https://doi.org/10.5281/zenodo.7968845), v1 2023-05-23, CC BY 4.0). All code is real,
human-written and published before 2023; nothing here is synthetic or LLM-generated. Each directory is a
`bin/migrate` source directory; its `SOURCE.md` gives origin, commit, licence and every change.

| Repo | Origin (in X-COBOL) | Licence | Programs total / in scope | In-scope lines (all / non-comment) | Copybooks | Static CALLs | Files / JCL | Changes | Notes |
|---|---|---|---|---|---|---|---|---|---|
| [`cwxt-payroll`](cwxt-payroll/SOURCE.md) | bmcsoftware/vscode-ispw (repo since deleted; X-COBOL snapshot) | MIT (per X-COBOL metadata) | 3 / 3 | 917 / 679 (incl. 40-line copybook) | 1 (`EMPWORK`, COMP-3, REDEFINES, 88s) | 2 edges, 5 call sites: `CWXTCOB`→`CWXTSUBC`, `CWXTCOB`→`CWXTDATE` | `EMPFILE` in (80-byte records), `RPTFILE` out; JCL not in the snapshot | subset of a fixtures folder; **1 line** in `EMPWORK.cpy` (REDEFINES target) | Compuware Xpediter training program: employee compensation + regional sales report. Main program takes a JCL PARM (`PROCEDURE DIVISION USING PARMINFO`), so all three are driven through verifier drivers. `ACCEPT FROM DATE` (faked clock). The most mainframe-like of the three. |
| [`cowol`](cowol/SOURCE.md) | MayCXC/COWOL @ `e42189a` | BSD-3-Clause | 4 / 4 | 186 / 147 | 0 | 0 | `CUSTRECS` in / `TOPFILE` out, `SOMECBL` in, stdin; **3 JCL jobs** | none (whole `source/` dir) | IBM Master the Mainframe 2020 programs: `TOPACCTS` report (NUMVAL-C, numeric-edited, `FUNCTION CURRENT-DATE`, re-tests the last record after AT END), FIZZBUZZ, two hello-worlds. Unrelated one-offs; a cheap baseline. |
| [`aoc2021-galoisgirl`](aoc2021-galoisgirl/SOURCE.md) | GaloisGirl/Coding @ `24870ff` | MIT | 8 / 8 | 679 / 578 | 0 | 0 | one LINE SEQUENTIAL input per day (`d01.input`..`d04.input`), each shared by parts a and b; no JCL | subset: AoC 2021 days 1-4 of 72 programs | GnuCOBOL-native batch programs: file loop, NUMVAL, UNSTRING, 1-3-D OCCURS tables (bingo boards). Pairs of related programs over the same record layout; no CALL structure. Days 1-2 reproduce the published example answers. |

Totals: 15 in-scope programs, 1,782 lines (1,404 non-comment). All three fit the study's budget (3-8 programs,
under ~1.5k lines each).

## Evidence (all in `_screening/evidence/`)

For every staged repo:

* **Phase 0** (`phase0 build` on a workspace with `config.yaml` `run: {id: R-001}`, `source: {dir: source, dialect:
  default}`, `target: {language: java, version: "21"}`): exit 0 and every program `strict` —
  cwxt-payroll 3/3, cowol 4/4, aoc2021-galoisgirl 8/8 (`<repo>.phase0-inventory.json`). `migrate.score.discover`
  also finds all of them in scope with nothing skipped.
* **Verifier front end + GnuCOBOL** (`<repo>.smoke.json`, produced by `_screening/tools/smoke.py`, which uses
  `verifier.cobol.preprocess/lexer/parser`, `ir.lower_program`, `analysis.out_of_scope` (all `[]`),
  `CallGraph.closure` (no missing/dynamic/recursive CALLs) and the verifier's own `make_driver` for subprograms):
  every program builds in `cobol-verifier-toolchain:0.1.0` with the verifier's flags (`cobc -x -std=default
  -fformat=fixed`, main programs linked with their static callees, subprograms through their generated driver,
  the command is in each record's `build_cmd`) and **terminates with exit 0** on a trivial input (50 lines of
  `0` on stdin, missing input files created empty, 20 s timeout).
* Functional spot check: `aoc2021-galoisgirl` days 1-2 on the example inputs from the puzzle text print 7, 5,
  150 and 900, the published answers.

To re-run: `PYTHONPATH=. ~/.venvs/cobol-verifier/bin/python bench/repos/_screening/tools/smoke.py bench/repos/<repo>
out.json` and `bash bench/repos/_screening/tools/p0.sh bench/repos/<repo> <name>` (edit the scratch path at the
top of `p0.sh`).

`.gitattributes` here turns off end-of-line normalisation so the sources stay byte-exact (`cwxt-payroll` is CRLF
as published).

## How the repositories were screened

1. **X-COBOL, all 84 repositories** of `X-COBOL.zip` (the dataset's licensed subset; the licence of each repo is
   in `Information_Of_Repo.xlsx`). A text-level scan (EXEC SQL/CICS/DLI, INDEXED/RELATIVE, SORT/MERGE, SCREEN,
   REPORT, dynamic CALL), then the **verifier front end on every repo** (`_screening/tools/fe.py`;
   per-repo results in `evidence/xcobol-frontend/*.jsonl`, summary in `evidence/xcobol-frontend-sweep.txt`) and
   Phase 0 on every repo. 79 repos contain COBOL source, 65 have at least one program the front end parses, and
   only 23 have three or more programs that pass it (in scope, no missing/dynamic CALL, IR lowers); almost all of
   those are collections of unrelated exercises or test-framework code.
2. **Build-and-run smoke test** (`smoke.py`) on the ~15 repos that looked usable, at their current GitHub commit
   where the repo still exists (X-COBOL keeps only the COBOL files, flattened, without commit ids).
3. **Outside X-COBOL**: the Open Mainframe Project COBOL course, IBM's Z Open Editor sample, the Apress COBOL
   book code, GnuCOBOL contrib samples, and ~300 repositories from GitHub code search (filtered to an OSI licence
   and creation before 2023, ~80 left, the plausible ones smoke-tested). None beat the X-COBOL picks; see below.

Why these three: `cwxt-payroll` is the only candidate with real mainframe structure (main + two static
subprograms, shared copybook, record files, PARM linkage, COMP-3/REDEFINES) that the verifier can fully handle,
at the cost of a one-line, layout-preserving fix. `aoc2021-galoisgirl` gives eight GnuCOBOL-native file-processing
programs with non-trivial table logic and no changes to code. `cowol` is a tiny, unchanged, JCL-carrying set of
z/OS-contest programs to anchor the low end. We found nothing better: realistic multi-program batch repos in
public corpora are almost all CICS/DB2/IMS/VSAM, IBM-dialect, or use LINKAGE layouts the verifier cannot drive.

## Rejected candidates

X-COBOL (examined in depth):

| Repo | Why rejected |
|---|---|
| bmcsoftware/vscode-ispw, rest of folder | CWBW*/CWKT* are near-copies of CWXT (CWKTCOBX has the same REDEFINES error; CWBWCOBX has FILLER in its PARM record, so no driver); CWKTDB2X is DB2; DFSIVA34/DFSIVP34/IB4OP01 are IMS (`CBLTDLI`); TPROG01-10/TSUBR01-10 are ten copies of one pair whose input file is declared in the caller but opened only in the callee (the caller's T1 cannot be fed). |
| codetojoy/WarO_COBOL (Apache-2.0) | Nice CALL graph (9 programs) but `knuth-shuffle.cbl` does not compile (comment in column 8), the game is driven by `FUNCTION RANDOM` seeded from the clock, the main program has no input, and every subprogram's USING items are level-78/OCCURS (no drivers). |
| heddwch/WOPO (BSD-2) | Main programs use INDEXED/RELATIVE files; 5 of the 7 in-scope subprograms have OCCURS/REDEFINES in LINKAGE (no drivers). |
| navikt/DSF (MIT) | Real 1985 pension-system code, but 4 of 7 programs fail the parser/cobc, calls to programs not in the repo, IMS `CBLTDLI`. |
| etalab/taxe-fonciere (CeCILL-2.1) | CALLs to ~16 programs not published, missing copybooks, IMS. |
| lauryndbrown/Cisp (MIT) | INDEXED file, dynamic file names, command-line driven. |
| DoHITB/CryptoCobol (GPL-3.0) | Dynamic CALLs; AES/SHA code too large (~3.5k lines in scope). |
| neopragma/cobol-unit-test (GPL-3.0) | Samples for a unit-test framework: duplicate PROGRAM-ID (`MOCKDEMO` twice), a CICS driver that does not build, missing callee, dynamic file names; the framework's precompiler dominates the line count. |
| MarcoDSilva/Learning_Cobol (MIT) | Classroom exercises; 3 of 10 use `DISPLAY ... AT`/SCREEN SECTION or do not compile (word continuation), one loops forever on stdin. |
| Martinfx/Cobol, lucasrmagalhaes/learning-COBOL, gbeine/COBOLUnit, OlegKunitsyn/*, ktsmy, phe-sto, harshiljethava | Unrelated one-line exercises or unit-test frameworks; several use SCREEN SECTION, dynamic CALL or C library calls. |
| ibmdbbdev/Samples, edge05/MortgageApplication2, IBM/example-health-apis, cicsdev/*, zosconnect/*, walmartlabs/zECS, bhbandam/AZ-Legacy-Engineering | CICS/DB2/IMS online programs or missing copybooks. |
| abrignoli/COBSOFT, shamrice/*, ve3wwg/cobcurses, federico-priolo/GuiCOBOL, debinix/* | Interactive (SCREEN SECTION, curses, CGI) or missing copybooks. |

Outside X-COBOL:

| Source | Why rejected |
|---|---|
| Open Mainframe Project COBOL course (CC BY 4.0) | Course #2 labs: 14 of 25 programs omit the period after `PROGRAM-ID` (IBM accepts it, GnuCOBOL `-std=default` does not), the series is 12 near-copies of one program, and the data file is EBCDIC. Course #3 debugging programs have the same problem; course #4 has two 40-line programs with no input. |
| IBM/zopeneditor-sample (Apache-2.0) | `SAM1` calls `SAM2` dynamically (`CALL SAM2` with `SAM2 PIC X(8) VALUE 'SAM2'`); only 2-3 programs. |
| Apress/beg-cobol-for-programmers | Licence allows personal use only and forbids redistribution in educational material. |
| GnuCOBOL contrib samples (SourceForge) | Screen/CGI/C-library demos; the file-matching sample uses INDEXED files. |
| Jonscobolcrew/Destiny-Auto-Parts (BSD-3) | Good structure (6 programs, copybooks, JCL, data), but needs the LE service `CEEDAYS` and passes OCCURS tables in LINKAGE, so 4 of 6 programs could not be verified. Also not in a curated dataset. |
| OlegKunitsyn/entcobol-examples (GPL-3.0) | `PROCEDURE DIVISION ... RETURNING` (out of the verifier's scope); `COPY SALES` vs file `sales.cpy` (case). |
| Astalaseven/cobol (Unlicense) | Usable exercises with two small CALL pairs, but not in a dataset, and its lower-case PROGRAM-IDs break the verifier's subprogram drivers (see below). |
| fgregg/tax_extension, moderneinc/cobol-samples, mikebharris/* | No licence. |
| aws-samples carddemo, Micro Focus BankDemo, cics-genapp | CICS/VSAM. |
| NIST CCVS85 | Public domain, but compiler conformance tests (1-4k lines each), not applications. |

## Observations about the verifier (found while screening)

* `make_driver` CALLs the upper-cased PROGRAM-ID; for a subprogram declared in lower case (e.g.
  `PROGRAM-ID. entete.`) GnuCOBOL cannot resolve the CALL at run time, so every driver run fails. None of the
  staged repos is affected.
* Programs whose USING items are declared in WORKING-/LOCAL-STORAGE instead of LINKAGE (WarO) get "not a LINKAGE
  SECTION item" and no driver.
* A file declared in a caller but opened only in its callee (TPROG01/TSUBR01) is not generated for the caller's
  T1 runs.
