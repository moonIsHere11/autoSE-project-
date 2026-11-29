       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOANAGE.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - cycle end, loan aging.
      * Reads the loan master (LOANIN), puts every loan in an aging
      * bucket by days late, charges the late penalty for its bucket
      * into the principal and writes the aged loan file (LOANOUT).
      * Bucket counts and penalty totals go to the job log (stdout).
      * RETURN-CODE 8 if a penalty could not be added (principal would
      * overflow), 4 if bad records were skipped, else 0.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT LOAN-IN-FILE  ASSIGN TO LOANIN
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT LOAN-OUT-FILE ASSIGN TO LOANOUT
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  LOAN-IN-FILE.
           COPY LOANREC.
       FD  LOAN-OUT-FILE.
       01  LOAN-OUT-REC                PIC X(40).
       WORKING-STORAGE SECTION.
       01  WS-EOF                      PIC X VALUE 'N'.
       01  WS-BUCKET                   PIC 9 VALUE 0.
       01  WS-PENALTY-BP               PIC 9(3) VALUE 0.
       01  WS-FLAT-FEE                 PIC 9(3)V99 VALUE 0.
       01  WS-PENALTY                  PIC 9(7)V99 VALUE 0.
       01  WS-COUNTERS.
           05  WS-READ-COUNT           PIC 9(5) VALUE 0.
           05  WS-BAD-COUNT            PIC 9(5) VALUE 0.
           05  WS-OVERFLOW-COUNT       PIC 9(5) VALUE 0.
           05  WS-CNT-CURRENT          PIC 9(5) VALUE 0.
           05  WS-CNT-30               PIC 9(5) VALUE 0.
           05  WS-CNT-60               PIC 9(5) VALUE 0.
           05  WS-CNT-90               PIC 9(5) VALUE 0.
           05  WS-CNT-OVER-90          PIC 9(5) VALUE 0.
       01  WS-TOTAL-PENALTY            PIC 9(9)V99 VALUE 0.
       01  WS-BUCKET-LINE.
           05  BL-LABEL                PIC X(16).
           05  BL-COUNT                PIC ZZ,ZZ9.
       01  WS-TOTAL-LINE.
           05  FILLER                  PIC X(16) VALUE 'TOTAL PENALTY'.
           05  TL-PENALTY              PIC ZZZ,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT LOAN-IN-FILE
                OUTPUT LOAN-OUT-FILE
           PERFORM READ-LOAN
           PERFORM UNTIL WS-EOF = 'Y'
               IF LN-PRINCIPAL IS NUMERIC AND LN-DAYS-LATE IS NUMERIC
                   PERFORM CLASSIFY-AGE
                   PERFORM SET-PENALTY-RATE
                   PERFORM CALC-PENALTY
                   PERFORM POST-PENALTY
                   WRITE LOAN-OUT-REC FROM LOAN-REC
               ELSE
                   ADD 1 TO WS-BAD-COUNT
               END-IF
               PERFORM READ-LOAN
           END-PERFORM
           CLOSE LOAN-IN-FILE LOAN-OUT-FILE
           PERFORM PRINT-SUMMARY
           EVALUATE TRUE
               WHEN WS-OVERFLOW-COUNT > 0
                   MOVE 8 TO RETURN-CODE
               WHEN WS-BAD-COUNT > 0
                   MOVE 4 TO RETURN-CODE
               WHEN OTHER
                   MOVE 0 TO RETURN-CODE
           END-EVALUATE
           STOP RUN.
       READ-LOAN.
           READ LOAN-IN-FILE
               AT END
                   MOVE 'Y' TO WS-EOF
               NOT AT END
                   ADD 1 TO WS-READ-COUNT
           END-READ.
       CLASSIFY-AGE.
           EVALUATE TRUE
               WHEN LN-DAYS-LATE = 0
                   MOVE 0 TO WS-BUCKET
               WHEN LN-DAYS-LATE NOT > 30
                   MOVE 1 TO WS-BUCKET
               WHEN LN-DAYS-LATE NOT > 60
                   MOVE 2 TO WS-BUCKET
               WHEN LN-DAYS-LATE NOT > 90
                   MOVE 3 TO WS-BUCKET
               WHEN OTHER
                   MOVE 4 TO WS-BUCKET
           END-EVALUATE.
      *    Penalty rate for the bucket: basis points of the principal
      *    plus a flat collection fee for loans over 60 days late.
       SET-PENALTY-RATE.
           EVALUATE WS-BUCKET
               WHEN 0
                   MOVE 0 TO WS-PENALTY-BP
                   MOVE 0 TO WS-FLAT-FEE
               WHEN 1
                   MOVE 50 TO WS-PENALTY-BP
                   MOVE 0 TO WS-FLAT-FEE
               WHEN 2
                   MOVE 125 TO WS-PENALTY-BP
                   MOVE 0 TO WS-FLAT-FEE
               WHEN 3
                   MOVE 200 TO WS-PENALTY-BP
                   MOVE 15.00 TO WS-FLAT-FEE
               WHEN OTHER
                   MOVE 300 TO WS-PENALTY-BP
                   MOVE 25.00 TO WS-FLAT-FEE
           END-EVALUATE.
      *    Loans on a hardship plan pay half; no penalty above 750.00.
       CALC-PENALTY.
           COMPUTE WS-PENALTY ROUNDED =
                   LN-PRINCIPAL * WS-PENALTY-BP / 10000 + WS-FLAT-FEE
           IF LN-HARDSHIP
               COMPUTE WS-PENALTY ROUNDED = WS-PENALTY / 2
           END-IF
           IF WS-PENALTY > 750.00
               MOVE 750.00 TO WS-PENALTY
           END-IF.
       POST-PENALTY.
           ADD WS-PENALTY TO LN-PRINCIPAL
               ON SIZE ERROR
                   ADD 1 TO WS-OVERFLOW-COUNT END-ADD
               NOT ON SIZE ERROR
                   ADD WS-PENALTY TO WS-TOTAL-PENALTY END-ADD
           END-ADD
           EVALUATE WS-BUCKET
               WHEN 0
                   ADD 1 TO WS-CNT-CURRENT
               WHEN 1
                   ADD 1 TO WS-CNT-30
               WHEN 2
                   ADD 1 TO WS-CNT-60
               WHEN 3
                   ADD 1 TO WS-CNT-90
               WHEN OTHER
                   ADD 1 TO WS-CNT-OVER-90
           END-EVALUATE.
       PRINT-SUMMARY.
           DISPLAY 'LOANAGE READ ' WS-READ-COUNT ' BAD ' WS-BAD-COUNT
                   ' OVERFLOW ' WS-OVERFLOW-COUNT
           MOVE 'CURRENT' TO BL-LABEL
           MOVE WS-CNT-CURRENT TO BL-COUNT
           DISPLAY WS-BUCKET-LINE
           MOVE '1-30 DAYS' TO BL-LABEL
           MOVE WS-CNT-30 TO BL-COUNT
           DISPLAY WS-BUCKET-LINE
           MOVE '31-60 DAYS' TO BL-LABEL
           MOVE WS-CNT-60 TO BL-COUNT
           DISPLAY WS-BUCKET-LINE
           MOVE '61-90 DAYS' TO BL-LABEL
           MOVE WS-CNT-90 TO BL-COUNT
           DISPLAY WS-BUCKET-LINE
           MOVE 'OVER 90 DAYS' TO BL-LABEL
           MOVE WS-CNT-OVER-90 TO BL-COUNT
           DISPLAY WS-BUCKET-LINE
           MOVE WS-TOTAL-PENALTY TO TL-PENALTY
           DISPLAY WS-TOTAL-LINE.
