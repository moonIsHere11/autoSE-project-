# Replay translations for the LVMC demo estate

`java/<Class>.java` holds one hand-written, verifier-checked Java translation per in-scope program of
`demo/estate/`. The deterministic "replay" stand-in for the LLM uses them, so the demo runs without an
API key.

* Every file is `package app;`. The harness rewrites the package line to the module package chosen by
  the planner. FEEASSES and STMTGEN refer to the subprogram by its simple name `Feecalc`, so the
  harness adds an import when FEECALC lands in a different package.
* Each file is self-contained: it imports only `java.*`, and its small runtime helpers (LINE
  SEQUENTIAL read/write, zoned decimal, numeric editing) are private to the class.
* Numerics are scaled `long`s and alphanumerics `char[]`, so JBMC (T2b) can check the I/O-free
  paragraphs that don't divide.
* CALL convention: `Feecalc.call(byte[]... args)`. `args[i]` is the COBOL DISPLAY storage of the i-th
  USING item (zoned decimal, negative sign overpunched as `0x70 + digit` in the last byte). `call`
  decodes the items, runs the procedure on one persistent static instance, writes the items back and
  returns RETURN-CODE. The callers encode, call, decode, and set their RETURN-CODE from the result.

`bugs.json` holds the planted bugs for the demo, as `{"PROGRAM-ID": [{"file", "find", "replace"}]}`.
`find` occurs exactly once in `file`.

* **LOANAGE** `postPenalty`: the `ON SIZE ERROR` guard of `ADD WS-PENALTY TO LN-PRINCIPAL` is dropped,
  so the 9(7)V99 principal wraps around instead of being left unchanged. A loan of 9,999,999.00 that
  is 1 day late (penalty capped at 750.00) becomes 749.00, and the run returns RC 0 instead of 8.
  T1 catches it (13/134 generated cases fail). With gating off, T1u also gives a unit-level
  counterexample for `LOANAGE::POST-PENALTY`.
* **FEECALC** `roundScale`: ROUNDED is written as `(v + d/2) / d`. That is right for positive amounts,
  but negative ones (overdraft interest) round toward zero, so -0.035 becomes -0.03 instead of -0.04.
  The verifier can't check FEECALC until it supports CALL. `check_calls.py` catches the bug in 16 of
  20 runs: every input file with an overdrawn member, e.g. member R00002 (balance -2.00) gets interest
  -0.03 instead of -0.04 in FEERPT, MEMBOUT and STMTOUT.

`check_calls.py [JAVA_SRC_DIR]` is the differential test for FEEASSES/STMTGEN + FEECALC (GnuCOBOL
`cobc -x CALLER.cbl FEECALC.cbl` vs this Java). It runs crafted boundary, rounding, negative,
negative-zero and bad-record inputs plus 4 x 250 random members, and compares stdout, every output
file and the return code byte for byte.
