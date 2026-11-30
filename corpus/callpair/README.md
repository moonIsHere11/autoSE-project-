# callpair — inter-program CALL (caller + subprogram)

* `FEECALC` (subprogram, `PROCEDURE DIVISION USING L-AMOUNT L-TIER L-FEE`): the fee for one bill.
  P tier: `amount * 0.015` ROUNDED; S tier: `amount * 0.025` ROUNDED, then `ADD 1.50`; other tiers: fee 0
  and RETURN-CODE 4 (COMPUTE-FEE). The fee is silently truncated to `S9(5)V99`; ADJUST-FEE adds the
  S surcharge and caps the fee at 999.99.
  RETURN-CODE is never reset, so once an unknown tier was seen it stays 4 for every later CALL of
  the run (GnuCOBOL keeps RETURN-CODE per program, persistent across CALLs).
* `BILLRUN` (caller): reads `tier` / `amount` line pairs from stdin until a blank tier line or end of
  input, `CALL 'FEECALC' USING BY CONTENT WS-AMOUNT WS-TIER BY REFERENCE WS-FEE` per bill, displays
  each bill with the callee's RETURN-CODE, and the totals. Exit code = RETURN-CODE (the last
  callee's).

Semantics targeted: static CALL with linked callee (T1 oracle `cobc -x BILLRUN.cbl FEECALC.cbl`),
BY CONTENT vs BY REFERENCE, RETURN-CODE propagation and persistence, callee WORKING-STORAGE
persistence, ROUNDED vs truncation, high-order truncation.

The Java translations follow the CALL convention of `docs/INTERFACE.md` section 8:
`Feecalc.call(byte[]... args)` decodes the LINKAGE items from the argument arrays (`cobolrt.Codec`),
runs, writes back what it may modify and returns RETURN-CODE; `Billrun` encodes its arguments,
calls, decodes the BY REFERENCE one and sets its RETURN-CODE to the returned value.

`FEECALC` cannot run on its own: the verifier tests it through a generated driver pair (COBOL and
Java) that ACCEPTs every LINKAGE item, CALLs it and DISPLAYs every item and RETURN-CODE.
