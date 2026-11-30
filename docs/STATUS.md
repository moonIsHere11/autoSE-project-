# Verifier: status in plain words

*Last updated: 29 Nov 2026 (branch `nan-v2`). Targets: Java, Python and Go.*

## What the verifier does (one line)

You give it a COBOL program and a translation (Java, Python or Go) that claims to do the same thing. It tells
you whether they really behave the same, and how strong that evidence is. When they differ, it shows an exact
input that proves it.

It never translates anything and never uses AI. Real COBOL (GnuCOBOL 3.2) is always the judge.

## The checks, per language

| Check | In simple words | Java | Python | Go |
|---|---|---|---|---|
| **T0** build + code checks | Does it compile? Any banned things (floating point for money, network, clock, hard-coded answers)? | ✅ | ✅ | ✅ |
| **T1** side-by-side testing | Run COBOL and the translation on hundreds of inputs; compare every output byte | ✅ | ✅ | ✅ |
| **T2a** try every input | Small programs: try all possible inputs (a real proof) | ✅ | ✅ | ✅ |
| **T1u** per-paragraph testing | Random values through one paragraph on both sides | ✅ (vs our Java copy of the COBOL) | ✅ **new** (vs our COBOL model) | ✅ **new** (vs our COBOL model) |
| **T2b** math proof per paragraph | A tool proves one paragraph equal for *all* values | ⚠️ works, few paragraphs qualify | ❌ not built | ❌ no tool exists |
| **T3** rule proofs | Rules taken from the COBOL, proved on the code | ⚠️ works on suitable paragraphs | ❌ not built | ❌ no tool exists |

## Works with the rest of the team's system

* Phase 0 (the knowledge base) can now be built for Java, Python **and** Go targets.
* Full chain tested in all three languages on DIVREM: Phase 0 → submission → adapter → verifier.
  * The correct code comes back green.
  * A planted bug comes back red, with the failing field and the gap ids (`G-TRUNCATE`, …) the agent uses.
* All seven requests in Phase 0's team notes are answered (`docs/PHASE0_INTEGRATION.md`):
  * 3 parser bugs fixed (one turned out to be a CardDemo file GnuCOBOL itself rejects);
  * a shared COBOL-dialect rule;
  * encoding fixtures reviewed;
  * the verifier API they import is now pinned by a test.
* Every test suite in the repo passes (verifier, Phase 0, planner, harness).

## What we can guarantee

* **T1 PASS:** on hundreds of generated inputs, the translation's output is byte-for-byte identical to real
  COBOL. This is strong testing, **not** a proof for every input.
* **T2a PASS:** identical on **every possible input** in the declared range. A proof.
* **T1u PASS:** the paragraph agrees with COBOL on hundreds of random values. Testing, not proof.
* **T2b PASS (Java):** that paragraph is identical for **all** values. A mathematical proof, checked to be
  non-empty and able to catch planted bugs.
* **T3 PASS (Java):** the method provably obeys rules taken from the COBOL.
* **Every FAIL** comes with an exact input you can re-run. A crash or a missing tool is never a PASS.
  Unfinished parts are labelled STUB or NOT_APPLICABLE with the reason.

## Measured results (full tables in `RESULTS.md`)

| | Java | Python | Go |
|---|---|---|---|
| False alarms on correct translations | **0** (14 programs) | **0** (6 programs) | **0** (6 programs) |
| Planted bugs caught | 75% (41/55) | 75% (18/24) | 88% (21/24) |
| …counting only bugs that change behaviour | **80%** | **90%** | **91%** |
| Paragraphs with a real proof (level 2–3) | 18 of 101 | 16 of 39 | 16 of 39 |

"Bugs that change behaviour": some planted bugs were *proven* harmless, because trying every possible input gave
the same output as real COBOL. No checker could ever catch those.

## What is not done

* Python math proofs (T2b) and rule proofs (T3), using CrossHair.
* Agent prompt profiles for writing Python/Go (harness side). The verifier, Phase 0 and the adapter are ready.
* Most paragraphs still can't get a Java math proof (I/O, division, `String` fields; see `LIMITATIONS.md`).
* The runtime library is tested on 10,000 random cases; its formal proof is partial (37 of 57 methods).
