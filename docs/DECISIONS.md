# Decisions log

One entry per decision: context, decision, alternatives. Newest last.

### D1 — Spec inputs that are missing
*Context:* the spec refers to `docs/proposal.pdf` and `docs/verification_notes.md`. Only the proposal
existed (as `Project Proposal - Verified Migration Harness-1.pdf` at the repo root); the notes file
does not exist, and the `<MIDEVAL_DATE>`/`<YOUR_NAME>` placeholders were unfilled.
*Decision:* copied the proposal to `docs/proposal.pdf` (original left in place); proceeded from the
spec alone (the spec wins over the notes anyway); owner name taken from the repo's git identity
("Nandini"); mid-eval date left as TBD in PLAN.md.
*Alternatives:* block and ask — rejected (spec says work autonomously).

### D2 — Where things run
*Context:* the machine is Windows 11. Windows has no Docker CLI, no GnuCOBOL, only a Java 8 JRE.
WSL2 Ubuntu 24.04 has Docker 29 (user in `docker` group), JDK 21, Python 3.12, make; `sudo` needs a
password, so nothing can be apt-installed on the host.
*Decision:* the orchestrator runs in WSL (Python 3.12 venv in `~/.venvs/cobol-verifier`, outside
`/mnt/d` for speed); **every** tool (GnuCOBOL, JDK 17, JBMC, OpenJML, Go, CrossHair) lives in one
pinned Docker image, which is also the sandbox. Git is driven from WSL (`core.filemode=false`).
*Alternatives:* run the verifier itself inside the container with the Docker socket mounted —
rejected (nested sandboxing is fragile and gives the untrusted code's container a path to the
daemon); install tools on the host — impossible without sudo, and unpinned.

### D3 — Pinned versions
*Context:* spec asks for pinned versions; downloads must be reproducible.
*Decision:* base `ubuntu:24.04@sha256:fe8156…`; GnuCOBOL 3.2 (GNU tarball, sha256-checked, built
`--without-db --without-xml2 --without-json` since indexed files/XML/JSON are out of scope);
CBMC/JBMC 6.8.0 (official Ubuntu 24.04 .deb, which ships `jbmc`, `core-models.jar`,
`cprover-api.jar`); OpenJML 21.0.28 (bundles its own JDK 21, checks Java 17 sources); Go 1.22.12;
JDK 17 from Ubuntu; Python 3.12 (Ubuntu 24.04's; spec says 3.11+); crosshair-tool 0.0.111,
icontract 2.7.3, tree-sitter 0.26.0 with java 0.23.5 / python 0.25.0 / go 0.25.0 grammars.
*Alternatives:* CBMC 6.11 (newest) — chose 6.8.0, a year old and widely used; Python 3.11 via
deadsnakes — unnecessary, 3.12 satisfies "3.11+".

### D4 — Unit granularity
*Context:* the report example uses paragraph ids (`LOANCALC::CALC-INTEREST`) but T1 is program-level.
*Decision:* a unit is a paragraph. Program-level tiers (T0a, T1, T2a) are computed once per program
and copied into each unit with `scope.level = "program"`; T1u/T2b/T3 are per paragraph. Statements
before the first paragraph form the unit `PROGRAM::(MAIN)`.
*Alternatives:* program-only units (loses the per-function story of the proposal); mixing program
and paragraph units in one histogram (confusing).

### D5 — Tiers that were not selected
*Context:* the six statuses don't include "not run"; `fast` mode doesn't run T3.
*Decision:* unselected tiers are `SKIPPED` with reason "not selected"; acceptance only considers
selected tiers and the report lists `tiers_considered`. A `fast`-mode acceptance therefore never
claims T3.
*Alternatives:* `NOT_APPLICABLE` — rejected, it would claim the tier cannot apply.

### D6 — T2/T3 ERROR and TIMEOUT block acceptance
*Context:* the spec's acceptance allows "PASS or a reasoned NOT_APPLICABLE" in T2/T3.
*Decision:* follow it literally: ERROR/TIMEOUT in a selected T2/T3 means abstain. Configurable via
`acceptance.t2_t3_allowed`.

### D7 — Run commands and working directories
*Context:* the example manifest uses `java -cp target/classes …`, but programs must run with
cwd = a fresh per-case directory (their data files live there) and a read-only repo.
*Decision:* `run.command` runs via `sh -c` with cwd = case dir, `$TARGET_ROOT` = built repo
(read-only). Relative tokens (and `-cp` entries) that exist in the repo are rewritten to absolute
paths under `$TARGET_ROOT`; the rewritten command is recorded.
*Alternatives:* cwd = repo root — rejected (data files would mix with sources and the comparison of
the final working directory would be polluted).

### D8 — Comparing output files
*Context:* "compare every output file's bytes".
*Decision:* after each run, every file in the case working directory is captured; the target must
produce exactly the same set of files with the same bytes (extra or missing files are failures of
kind `MISSING_OR_EXTRA_OUTPUT`). Input files are part of that set, so unexpected in-place
modification is caught too.

### D9 — Gating details
*Context:* "cheapest checks first, with gating"; T0 bundles a build and static checks.
*Decision:* a T0a **build** failure gates T1–T3 (nothing can run). A T0b static ERROR (e.g. `double`
for a decimal field) does **not** gate T1: running T1 costs seconds and yields concrete
counterexamples for the repair loop. Any T0 or T1 FAIL/ERROR/TIMEOUT gates T2; T3 is gated only by T1
FAIL (spec). Acceptance still requires T0 PASS.
*Alternatives:* gate T1 on any T0 failure — rejected, it starves the repair loop of feedback.

### D10 — Parser: hand-written (spike S5)
*Context:* S5 compared ProLeap with a hand-written subset parser.
*Decision:* hand-written Python lexer + recursive-descent parser over `cobc -E` output. ProLeap is
not on Maven Central (build from a pinned commit), misnumbers lines after continuations/COPY, turns
`D` lines into statements, and would need a ~600–900-line Java→JSON bridge.
*Alternatives:* ProLeap — not clearly cheaper to integrate.

### D11 — OpenJML launcher (spike S3)
*Context:* inside Docker on WSL2 the stock `openjml` script believes it runs under WSL (kernel name
contains "microsoft") and fails (`wslpath: command not found`).
*Decision:* call the bundled JDK directly via the wrapper `docs/spikes/s3/openjml-linux`
(`OPENJML_INSTALL=/opt/openjml`, `--patch-module=jdk.compiler=…/jSMTLIB.jar`); always use
`-source 17` (not `--release 17`), `--check-feasibility=precondition`, a per-method `--timeout` and an
outer wall-clock limit. The wrapper moves into `verifier/langpacks/java/` in M5.

### D12 — CrossHair driver: assert-mode harness instead of `diffbehavior` (spike S4)
*Context:* the spec names `crosshair diffbehavior` for Python T2b. S4 found silent false PASSes in
`diffbehavior` (a state object without `__eq__` compares equal; guarded `str` inputs hid two bugs;
no preconditions).
*Decision:* generate one harness module per unit whose leading asserts restrict inputs to the PIC
domain and whose final assert compares `(outcome, all fields)` of reference vs candidate; run
`crosshair check --analysis_kind=asserts`. Results are still labelled `symbolic_search`, never proof,
and every counterexample is replayed concretely. This changes no teammate-facing interface.
*Alternatives:* `diffbehavior` as written in the spec — rejected: it violates "statuses are honest".

### D13 — Completeness severity
*Context:* T0b completeness ("every paragraph has a counterpart"). Idiomatic translations may inline
paragraphs.
*Decision:* a missing **program** counterpart is an ERROR. A missing paragraph counterpart is an
ERROR only when the manifest maps the paragraph to a symbol that does not exist; with conventions only
it is a WARNING, and that unit's unit-level tiers (T1u/T2b/T3) become NOT_APPLICABLE.

### D14 — Input generation does not emit invalid numeric text by default
*Context:* GnuCOBOL turns invalid ACCEPT text (`abc`, `1e3`) into 0 (spike S6). The spec asks for
boundary, overlong and alphanumeric edge cases, not malformed numerics.
*Decision:* the default strategies emit canonical numeric texts plus overlong forms (to provoke
truncation); an `invalid_text` strategy exists but is off by default (`t1.invalid_text = false`).

### D15 — JBMC scope for T2b (spike S2)
*Context:* S2: JBMC 6.8.0 proves add/subtract/MOVE and OCCURS-loop paragraphs on `long`-backed
decimals and `char[]` PIC X (16–90 s with CaDiCaL), but multiplication/division between two
variables did not finish in 900 s. JBMC silently stubs JDK methods it has no model for (`Math.abs`,
`System.arraycopy`, `BigDecimal`, `String` concatenation via `invokedynamic`), producing false
failures — or, worse, false passes.
*Decision:* (1) harness, reference and candidate are compiled with `javac --release 8`;
(2) run `jbmc … --unwind K --unwinding-assertions --sat-solver cadical --json-ui --trace` under an
outer timeout and memory cap; (3) before running, scan the candidate's bytecode for calls into
library methods outside an allowlist with real models; any hit ⇒ T2b `NOT_APPLICABLE`
("uses <method>, which JBMC does not model"); (4) a checker timeout ⇒ `TIMEOUT` (never PASS); a
counterexample found before the timeout is still a FAIL after concrete replay; (5) every PASS needs
the `assert false` reachability run to FAIL; (6) every counterexample is replayed with plain `java`
on both sides before it is reported as FAIL, otherwise `ERROR`.
*Consequence:* multiply/divide-heavy units will mostly end at TIMEOUT for T2b; T2a (exhaustive) and
T3 (contracts) are their routes to level 2/3. This is reported honestly in RESULTS.md.

### D16 — Scope narrowed to COBOL → Java (6 Nov)
*Context:* team decision before the deadline.
*Decision:* only the Java pipeline is finished and measured. Python/Go packs, runtimes, tests and
corpus translations stay in the repo untouched but are not re-validated; `make selftest` is run with
`--lang java`. No change to INTERFACE.md or RUNTIME_API.md conventions follows from this.

### D17 — How the T2b validation gate is implemented (spec T2b.4)
*Context:* the gate was a labelled stub; the spec asks that the IR interpreter and the emitted
reference both match GnuCOBOL on every T1 case. The reference is per paragraph, while T1 cases are
whole-program runs.
*Decision:* (a) per program, the interpreter is re-run in-process on every T1 bundle T1 already
recorded (`<out>/cases/<PROG>/*/expected`, real GnuCOBOL output) and compared byte for byte with
`tools.validate_interp.compare_case`; (b) per unit, the emitted reference and the interpreter's
`run_paragraph` are run on the same 200 random PIC-domain states and must agree on every field. A
disagreement is ERROR (our model's bug); an impossible check is NOT_APPLICABLE with the reason.
*Alternatives:* snapshotting the interpreter at paragraph boundaries during T1 runs (closer to the
letter of the spec, but needs instrumentation not available in time).

### D18 — T3 elides bodies of methods not under check (OpenJML crash)
*Context:* OpenJML 21.0.28 crashes (`isSameType DEFERRED`) while attributing ordinary candidate Java
(a reference-typed conditional passed as an argument), turning whole programs into T3 ERROR.
*Decision:* in the verification copy only, every method that is not a contracted unit gets the body
`{ throw new UnsupportedOperationException(...); }`. ESC is modular (callees are used through their
specs) and a unit calling an uncontracted method is already NOT_APPLICABLE, so no unit verdict
changes. The count is recorded in `details.elided_non_unit_method_bodies`.
*Alternatives:* report the crash as ERROR (correct but leaves T3 unusable on most programs).

### D19 — Several COBOL items mapped to one Java field
*Context:* PAYROLL's manifest maps both `WS-HOURS` and the record field `PR-HOURS` to `wsHours`; the
T2b harness loaded one value per COBOL item, so the frame alias overwrote the unit's input (a false
FAIL on a correct translation).
*Decision:* one harness slot per Java field. A frame-only alias of a unit field is skipped; two unit
fields sharing one Java field make the unit NOT_APPLICABLE.

### D20 — Unit-level tiers check every PIC-domain state
*Context:* after D19, `PAYROLL::SPLIT-HOURS` still failed T1u: for `WS-HOURS < 40`, COBOL stores
`WS-HOURS - 40` into an unsigned field (sign dropped) while the Java kept the negative value. The
program only performs the paragraph when hours > 40, so T1 passes.
*Decision:* keep the check (spec: T1u/T2b quantify over the PIC domain; "never weaken a check") and
fix the translation to drop the sign like COBOL. LIMITATIONS.md explains that unit-level tiers are
stricter than program context.

### D21 — Branch and ownership for the second phase (29 Nov)
*Context:* teammates built Phase 0 (`phase0` branch) and the harness/planner/adapter (`phase2`, which contains
`phase0`). Neither touched `verifier/`.
*Decision:* verifier work continues on `nan-v2`, branched from `phase2`. Changes outside the verifier are kept to
what integration needs, each covered by the owners' own tests (all suites green):
- Phase 0 `target.py`, `toolbox.py`, `cli.py`, two driver templates and the gap-id scan path;
- the adapter's verify call (one line: `config=`).

### D22 — One dialect rule for the KB and the oracle (Phase 0 TEAM_NOTES 2)
*Context:* the adapter ignored `config.yaml: source.dialect`; the verifier's layout model is validated for
`-std=default` only (`binary-size 1-2-4-8`), and other dialects change layouts.
*Decision:* `verifier.config.config_for_dialect` is the single function both sides use. `default` is unchanged;
any other dialect is refused with the reason (adapter: red `build_error`; `phase0 build`: exit 2).
*Alternatives:* pass any dialect through — rejected: the KB and the verifier's decoding would silently use the
wrong field sizes.

### D23 — CardDemo CBSTM03A is out of scope as written, not a parser bug
*Context:* TEAM_NOTES 6 reported a `datadiv` error. The copybook `CUSTREC.cpy` is TAB-indented.
*Decision:* GnuCOBOL 3.2 (`cobc -fsyntax-only -std=default -fformat=fixed`) itself rejects it, because tabs expand
past column 72 and `PIC X(25).` becomes `PIC X(2`. The verifier agrees with its oracle; nothing to fix. The
other report (qualified `OCCURS … DEPENDING ON X OF Y`, CSUTLDTC) was a real gap and is fixed.

### D24 — Binary floating point anywhere in program code is a T0 ERROR
*Context:* 8 of the 12 surviving planted bugs (6 Nov) did decimal arithmetic in `double`. T0 only warned on
floating-point *types*, and missed `.doubleValue()` and Java float literals.
*Decision:* any binary floating point in the program's code is an ERROR:
- Java: a `double`/`float` type or cast, a float literal, `doubleValue()`/`floatValue()`;
- Python: `float(...)` or a float literal;
- Go: `float32`/`float64`.

It stays allowed when the COBOL program itself has COMP-1/COMP-2 items. No correct corpus translation in any
language uses floating point.

### D25 — Self-test sampling covers every bug type
*Context:* `sample_mutants` round-robined categories in alphabetical order, so with 3 mutants per program only
branch_swap/comparison/double/loop_bound were ever sampled.
*Decision:* the category order is a seeded shuffle per program (still deterministic for seed and program). The
6 Nov numbers were produced with the old sampler and are not comparable mutant for mutant.

### D26 — Unit-level evidence for Python and Go: T1u against the validated COBOL interpreter
*Context:* the spec's Python T2b (CrossHair against an emitted Python reference) and any Go model checking were
out of reach tonight; Python and Go had no per-paragraph evidence at all.
*Decision:* `verifier/tiers/t1u_model.py` generates a harness in the target language that loads random
PIC-domain states into the candidate object, runs the unit's method, and compares every touched field with
`interp.run_paragraph`.
- The harness is a Python driver module, or a `_test.go` file in a copy of the Go package.
- The interpreter is trusted only after validation gate (a) (D17).
- The result is labelled `unit_differential` (testing, not proof).
- A failure makes the unit's T2b FAIL, as for Java.
- Python T2b itself stays NOT_APPLICABLE (STUB); Go T2b stays NOT_APPLICABLE by design.
- Fields under REDEFINES, FILE SECTION record fields and OCCURS tables are excluded with reasons. Random
  independent values there would be impossible COBOL states (found as 200/200 false mismatches on CHECKDIG and
  INVENTORY before the exclusion).

### D27 — INVENTORY totals truncate like COBOL (all three translations)
*Context:* the new Python T1u found `ADD WS-AMOUNT TO WS-TOTAL-VALUE` (no ON SIZE ERROR, `S9(11)V99`)
translated as an unbounded addition in Python, Go and Java. The program never reaches such totals (T1 passes),
but the paragraph is wrong for valid PIC states.
*Decision:* fix the translations (keep the low-order 13 digits, sign kept), as D20 did for PAYROLL. The check is
not weakened.

### D28 — Inter-program CALL: link the oracle, model the CALL, drive subprograms
*Context:* migration is leaf-first and the project needs proofs that compose to module scale, but the
verifier rejected every program with CALL or LINKAGE.
*Decision:* (1) callers' GnuCOBOL oracles are linked with their transitive literal-CALL closure
(`cobc -x main.cbl sub.cbl`), anything not linkable is NOT_APPLICABLE; (2) the interpreter executes
`CALL 'lit' USING [BY REFERENCE|BY CONTENT]` against the callee's IR with the RETURN-CODE rules
measured on GnuCOBOL 3.2 (per program, persistent, copied to the caller), so gate (a) holds and the
caller's other paragraphs get T2b; a paragraph that CALLs is never sent to JBMC (the callee is not
modelled there; T1 covers it); (3) subprograms are tested through a generated COBOL/Java driver pair
(one CALL per run) and get T1/T2a/T2b/T3 like any program. The Java CALL convention
(`call(byte[]... args)`, INTERFACE.md section 8) keeps the byte-level BY REFERENCE semantics exact.
