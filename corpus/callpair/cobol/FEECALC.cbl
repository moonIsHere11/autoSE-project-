       IDENTIFICATION DIVISION.
       PROGRAM-ID. FEECALC.
      *----------------------------------------------------------------
      * Subprogram: the fee for one bill.
      * USING  L-AMOUNT  PIC S9(7)V99  bill amount (in)
      *        L-TIER    PIC X         P premium, S standard (in)
      *        L-FEE     PIC S9(5)V99  fee (out)
      * P: amount * 1.5 % ROUNDED; S: amount * 2.5 % ROUNDED + 1.50;
      * other tiers: fee 0 and RETURN-CODE 4. RETURN-CODE is never
      * reset, so (GnuCOBOL: per-program, persistent across CALLs) it
      * stays 4 for every later CALL of the run. The fee is capped.
      * Targets: COMPUTE ROUNDED (half away from zero), silent high-order
      * truncation into L-FEE, ADD of a literal, a cap, WORKING-STORAGE
      * that persists across CALLs, GOBACK.
      *----------------------------------------------------------------
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-CALLS           PIC 9(5) VALUE 0.
       LINKAGE SECTION.
       01 L-AMOUNT           PIC S9(7)V99.
       01 L-TIER             PIC X.
       01 L-FEE              PIC S9(5)V99.
       PROCEDURE DIVISION USING L-AMOUNT L-TIER L-FEE.
       MAIN-PARA.
           ADD 1 TO WS-CALLS
           PERFORM COMPUTE-FEE
           PERFORM ADJUST-FEE
           GOBACK.
       COMPUTE-FEE.
           IF L-TIER = "P"
               COMPUTE L-FEE ROUNDED = L-AMOUNT * 0.015
           ELSE
               IF L-TIER = "S"
                   COMPUTE L-FEE ROUNDED = L-AMOUNT * 0.025
               ELSE
                   MOVE 0 TO L-FEE
                   MOVE 4 TO RETURN-CODE
               END-IF
           END-IF.
       ADJUST-FEE.
           IF L-TIER = "S"
               ADD 1.50 TO L-FEE
           END-IF
           IF L-FEE > 999.99
               MOVE 999.99 TO L-FEE
           END-IF.
