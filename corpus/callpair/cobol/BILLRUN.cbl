       IDENTIFICATION DIVISION.
       PROGRAM-ID. BILLRUN.
      *----------------------------------------------------------------
      * Caller: prices bills read from stdin by CALLing FEECALC.
      * stdin: per bill a tier line (PIC X) then an amount line
      * (PIC S9(7)V99); a blank tier line or end of input ends the run.
      * Targets: static CALL with BY CONTENT and BY REFERENCE arguments,
      * RETURN-CODE set by the CALL (the callee's value), the callee's
      * persistent RETURN-CODE, a loop around the CALL.
      *----------------------------------------------------------------
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-TIER            PIC X VALUE SPACE.
       01 WS-AMOUNT          PIC S9(7)V99 VALUE 0.
       01 WS-FEE             PIC S9(5)V99 VALUE 0.
       01 WS-COUNT           PIC 9(4) VALUE 0.
       01 WS-ERRORS          PIC 9(4) VALUE 0.
       01 WS-TOTAL-FEE       PIC S9(7)V99 VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM READ-BILL
           PERFORM UNTIL WS-TIER = SPACE
               PERFORM PRICE-BILL
               PERFORM ACCUMULATE
               PERFORM SHOW-BILL
               PERFORM READ-BILL
           END-PERFORM
           PERFORM SHOW-TOTALS
           STOP RUN.
       READ-BILL.
           ACCEPT WS-TIER
           IF WS-TIER NOT = SPACE
               ACCEPT WS-AMOUNT
           END-IF.
       PRICE-BILL.
           MOVE 0 TO WS-FEE
           CALL 'FEECALC' USING BY CONTENT WS-AMOUNT WS-TIER
                                BY REFERENCE WS-FEE
           END-CALL.
       ACCUMULATE.
           ADD 1 TO WS-COUNT
           ADD WS-FEE TO WS-TOTAL-FEE
           IF RETURN-CODE NOT = 0
               ADD 1 TO WS-ERRORS
           END-IF.
       SHOW-BILL.
           DISPLAY "BILL " WS-COUNT " " WS-TIER " " WS-AMOUNT
                   " FEE " WS-FEE " RC " RETURN-CODE.
       SHOW-TOTALS.
           DISPLAY "COUNT " WS-COUNT " ERRORS " WS-ERRORS
                   " TOTAL " WS-TOTAL-FEE.
