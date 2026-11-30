# Progress

> **Interface notice (29 Nov 2026):** `INTERFACE.md` gains section 8, *Inter-program CALL*: the Java
> CALL convention for subprograms (`public static int call(byte[]... args)`, LINKAGE items as fields,
> per-program persistent RETURN-CODE returned to the caller) and what the verifier checks for callers
> and subprograms (DECISIONS D28). Nothing else in v1.0 changed.

> **Interface notice (29 Nov):** no change to `INTERFACE.md` (v1.0) or `RUNTIME_API.md` conventions. The changes
> other modules see:
> - `config.yaml: source.dialect` other than `default` is now refused, by both Phase 0 and the adapter (D22);
> - Phase 0 accepts `target.language: python | go`;
> - Python/Go reports now carry `T1u` unit evidence (existing report field).

## 29 Nov 2026: integration with Phase 0, Java hardening, Python and Go

Branch `nan-v2` (from `phase2`). Details: `docs/PHASE0_INTEGRATION.md`, DECISIONS D21–D27.

**What works (measured, see RESULTS.md):**
* **Integration:** Phase 0 → submission → adapter → verifier runs end to end for Java, Python and Go
  (`tools.chain_demo`, e2e test). On each language, the correct DIVREM is green and a seeded bug is red, with
  `kb_refs`.
* **Phase 0 requests:**
  * 3 front-end fixes (SECTION paragraph ends, qualified OCCURS DEPENDING ON, free-format detection);
  * one dialect rule shared by Phase 0 and the adapter;
  * encoding fixtures cross-checked;
  * Phase 0 Python/Go targets with driver templates;
  * the API Phase 0 imports pinned by a test;
  * Phase 0's stale catalogue test repaired.

  All suites in the repo are green (337 fast tests).
* **Java:**
  * T0 flags binary floating point inside expressions. It now catches all 9 of the 6 Nov `double` mutants
    (previously 1/9 overall) and 4/4 in tonight's new sample;
  * the self-test samples every bug type;
  * JBMC runs with its own 5 GB cap, verdict-only vacuity runs;
  * T3 no longer errors on INVENTORY (uncontracted callee → NOT_APPLICABLE);
  * the runtime library's OpenJML run works (37/57 methods verified);
  * full-mode self-test: **0 false positives, 75% of planted bugs caught (80% of the ones that change behaviour)**.
* **Python and Go:** T0/T1/T2a validated on 6 programs each, plus a new **T1u** against the validated COBOL
  interpreter (D26). Self-test numbers are in RESULTS.md.
* Two corpus translations corrected after unit-level checks exposed real COBOL-semantics gaps: PAYROLL
  `SPLIT-HOURS` (D20) and INVENTORY totals in all three languages (D27).

**What doesn't work / isn't done:** see LIMITATIONS.md.
* No Python T2b/T3 (CrossHair).
* Java T2b still applies to few paragraphs, and the 4 MERGE2 exit paragraphs exceed JBMC's memory.
* Agent profiles for Python/Go are harness-side work.

**Next steps:**
1. Python T2b/T3 via CrossHair (a Python reference emitter from the IR).
2. Review the surviving mutants for equivalence.
3. `extras/cobol_python` and `extras/cobol_go` profiles with the harness team.
4. Bigger corpus.

## 6 Nov 2026: Java pipeline end to end (M4/M5 for Java)

**What works (measured, see RESULTS.md):**
* All four tiers run end to end on Java: T0 (build + static), T1 (differential vs GnuCOBOL),
  T2 (T2a exhaustive, T2b JBMC with T1u and vacuity checks), T3 (OpenJML contracts).
* 14-program corpus, 101 paragraphs: **0 false positives**. Every program passes T0 and T1.
  18 paragraphs reach level 2 or 3.
* T2b validation gate implemented (it was a stub): the COBOL model is checked against GnuCOBOL on all
  T1 cases, and the emitted reference against the model on random states (D17).
* First real T2b proofs (complete, vacuity-checked): DIVREM and INVENTORY `SET-RETURN`, PAYROLL
  `SPLIT-HOURS`. An e2e test shows T2b catching a bug T1 cannot see.
* T3 fixed: String fields in frames, and the OpenJML `isSameType DEFERRED` crash worked around (D18).
  T3 now passes on 7 programs.
* Bugs fixed on the way:
  * field aliases in the T2b harness gave a false FAIL (D19);
  * PAYROLL translation didn't drop the sign on an unsigned store (D20);
  * non-deterministic T1u seed;
  * a misleading vacuity message;
  * self-test crashed on an empty corpus folder.
* ruff and mypy clean; 93 fast tests plus Docker/e2e tests green (3 new e2e tests for T2b/T3).
* Docs: STATUS.md (plain language), RESULTS.md, LIMITATIONS.md, RUNTIME_API.md, DECISIONS D16–D20,
  PLAN.md ticks.

**What doesn't work / isn't done (details in LIMITATIONS.md):**
* Planted-bug catch rate is **71%** (target ≥ 90%). The weak spot is `double` used inside arithmetic
  expressions (T0 only checks field types).
* T2b applies to only 7/101 paragraphs (I/O, division, `String`/`BigDecimal`, REDEFINES …). Four
  MERGE2 units hit the 3 GB JBMC memory cap.
* T3: 3 PAYROLL units TIMEOUT; INVENTORY `VALIDATE-RECORD` ERROR (infeasible precondition, not
  diagnosed). There are no automatic PERFORM VARYING loop invariants, only the hint hook.
* OpenJML proof of the runtime library: script broken, not run.
* Not started: integration with the teammates' manifests/bundles (M6); spike S7 write-up.
* Python and Go: deferred.

**Next steps:**
1. T0 rule for `double`/`float` arithmetic on decimal fields (would target the main group of survivors).
2. Review the 12 surviving mutants for equivalence.
3. Raise the JBMC memory cap and re-run MERGE2.
4. Diagnose the INVENTORY T3 infeasibility.
5. Integrate the teammates' manifests and bundles.
