"""The frozen decisions every work package consumes (wave 0). One source of truth for AGENTS.md and the
engineer prompt. They mirror what the verifier derives its mapping from (corpus/README.md, docs/INTERFACE.md)."""

JAVA = """\
Java conventions (the independent verifier derives its program/paragraph/field mapping from these; code that
deviates cannot be verified):
- One public class per COBOL program, named PascalCase(PROGRAM-ID) (PAY-CALC -> PayCalc; PAYROLL -> Payroll),
  in the package the plan assigns, with `public static void main(String[] args)` (except subprograms, below).
  Running main must reproduce the COBOL program exactly: stdout bytes, files written, exit code (System.exit(RETURN-CODE)).
- Every WORKING-STORAGE / FILE SECTION / LINKAGE elementary item the program uses -> a non-private instance field
  named camelCase(name) (WS-TOTAL -> wsTotal). One non-private instance method per paragraph, camelCase(name),
  no parameters, operating on the fields; same control flow (PERFORM = call; fall-through where COBOL falls
  through; STOP RUN ends the program).
- Numerics: `long` holding value * 10^scale (preferred: the model checker can prove these), or BigDecimal with
  explicit PIC truncation. NEVER float/double. Alphanumerics: `char[]`/`byte[]` of exactly the PIC length
  (provable) or a String kept at exactly the PIC length (testable only).
- COBOL semantics: a store wider than the PIC silently drops high-order digits (no ON SIZE ERROR); without
  ROUNDED excess decimals are truncated, ROUNDED rounds half away from zero; unsigned fields keep the magnitude;
  DISPLAY prints numerics zero-padded to PIC width with a sign character for signed fields.
- I/O: stdin via BufferedReader(InputStreamReader(System.in, ISO_8859_1)); stdout bytes exact ("\\n", ISO-8859-1),
  flush before exit; open exactly the file names in the COBOL ASSIGN clauses, relative to the working directory.
- Forbidden: wall clock, randomness, reflection, processes, network; imports outside java.* and cobolrt.*;
  catch (Exception|Throwable|RuntimeException) that swallows; hard-coded expected outputs.
- Optional runtime library `cobolrt` (on the classpath at build and verification time): CobolDecimal, PicX,
  Display, Codec, Accept, Num, Alnum -- exact GnuCOBOL data semantics (docs/RUNTIME_API.md)."""

CALL = """\
CALL convention (programs calling programs; callees are always migrated and merged before their callers):
- A subprogram (PROCEDURE DIVISION USING ...) is a class PascalCase(PROGRAM-ID) whose LINKAGE elementary items are
  non-private instance fields, one method per paragraph as usual, and the entry point
      public static int call(byte[]... args)
  args[i] is the exact COBOL storage of the i-th USING item (its byte length; DISPLAY numerics are zoned decimal
  with the sign overpunched in the last byte for signed items; COMP/COMP-3 as in memory -- cobolrt.Codec encodes and
  decodes). On entry decode the LINKAGE items from the arrays, run the procedure, write the items back into the same
  arrays, and return RETURN-CODE. Keep one persistent static instance: WORKING-STORAGE survives between calls.
- A caller encodes each USING item into a byte[] of the item's length, calls Callee.call(a, b, ...), decodes the
  arrays back into its fields (not for BY CONTENT arguments), and sets its RETURN-CODE to the returned value.
  Import the callee class from its package (it is already on main; read it, never modify it)."""

LAYOUT = """\
Repository layout: src/main/java/<package path>/<Class>.java. One package per planned module. `verification/`
holds the evidence for every merged work package (verifier verdicts, counterexamples found and fixed).
Build: ./build.sh (javac with the cobolrt jar on the classpath)."""
