       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOANBILL.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - cycle end, loan billing.
      * Reads the aged loan file (LOANIN, written by LOANAGE), works
      * out the month's interest from the loan's rate band and the
      * minimum payment due, and writes one bill line per loan to
      * BILLOUT.  Run totals go to the job log.
      * Minimum due = 2% of principal + interest, at least 25.00, but
      * never more than the payoff amount (principal + interest).
      * RETURN-CODE 4 when bad records were skipped or a loan carries
      * an unknown rate code (billed at the default rate), else 0.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT LOAN-FILE     ASSIGN TO LOANIN
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT BILL-FILE     ASSIGN TO BILLOUT
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  LOAN-FILE.
           COPY LOANREC.
       FD  BILL-FILE.
       01  BILL-REC                    PIC X(72).
       WORKING-STORAGE SECTION.
       01  WS-EOF                      PIC X VALUE 'N'.
       01  WS-RATE-FLAG                PIC X VALUE 'N'.
       01  WS-RATE-BP                  PIC 9(3) VALUE 0.
       01  WS-INTEREST                 PIC 9(6)V99 VALUE 0.
       01  WS-MIN-DUE                  PIC 9(7)V99 VALUE 0.
       01  WS-PAYOFF                   PIC 9(8)V99 VALUE 0.
       01  WS-READ-COUNT               PIC 9(5) VALUE 0.
       01  WS-BILLED-COUNT             PIC 9(5) VALUE 0.
       01  WS-BAD-COUNT                PIC 9(5) VALUE 0.
       01  WS-DEFAULT-RATE-COUNT       PIC 9(5) VALUE 0.
       01  WS-TOTAL-INTEREST           PIC 9(9)V99 VALUE 0.
       01  WS-TOTAL-DUE                PIC 9(9)V99 VALUE 0.
       01  WS-BILL-LINE.
           05  BL-LOAN-ID              PIC X(8).
           05  FILLER                  PIC X VALUE SPACE.
           05  BL-MEMBER-ID            PIC X(6).
           05  FILLER                  PIC X VALUE SPACE.
           05  BL-PRINCIPAL            PIC Z,ZZZ,ZZ9.99.
           05  FILLER                  PIC X VALUE SPACE.
           05  BL-INTEREST             PIC ZZZ,ZZ9.99.
           05  FILLER                  PIC X VALUE SPACE.
           05  BL-MIN-DUE              PIC Z,ZZZ,ZZ9.99.
           05  FILLER                  PIC X VALUE SPACE.
           05  BL-NOTE                 PIC X(18).
       01  WS-TOTAL-LINE.
           05  FILLER                  PIC X(10) VALUE 'INTEREST'.
           05  TL-INTEREST             PIC ZZZ,ZZZ,ZZ9.99.
           05  FILLER                  PIC X(10) VALUE '  DUE'.
           05  TL-DUE                  PIC ZZZ,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT LOAN-FILE
                OUTPUT BILL-FILE
           PERFORM READ-LOAN
           PERFORM UNTIL WS-EOF = 'Y'
               IF LN-PRINCIPAL IS NUMERIC
                   PERFORM SET-RATE
                   PERFORM CALC-INTEREST
                   PERFORM CALC-MINIMUM
                   PERFORM ADD-TOTALS
                   PERFORM WRITE-BILL
               ELSE
                   ADD 1 TO WS-BAD-COUNT
               END-IF
               PERFORM READ-LOAN
           END-PERFORM
           CLOSE LOAN-FILE BILL-FILE
           DISPLAY 'LOANBILL READ ' WS-READ-COUNT ' BILLED '
                   WS-BILLED-COUNT ' BAD ' WS-BAD-COUNT
                   ' DEFAULT RATE ' WS-DEFAULT-RATE-COUNT
           MOVE WS-TOTAL-INTEREST TO TL-INTEREST
           MOVE WS-TOTAL-DUE TO TL-DUE
           DISPLAY WS-TOTAL-LINE
           IF WS-BAD-COUNT > 0 OR WS-DEFAULT-RATE-COUNT > 0
               MOVE 4 TO RETURN-CODE
           ELSE
               MOVE 0 TO RETURN-CODE
           END-IF
           STOP RUN.
       READ-LOAN.
           READ LOAN-FILE
               AT END
                   MOVE 'Y' TO WS-EOF
               NOT AT END
                   ADD 1 TO WS-READ-COUNT
           END-READ.
      *    Monthly rate in basis points by rate band; hardship loans
      *    are interest free; an unknown band is billed at 1.5%.
       SET-RATE.
           MOVE 'N' TO WS-RATE-FLAG
           EVALUATE TRUE
               WHEN LN-RATE-A
                   MOVE 54 TO WS-RATE-BP
               WHEN LN-RATE-B
                   MOVE 79 TO WS-RATE-BP
               WHEN LN-RATE-C
                   MOVE 113 TO WS-RATE-BP
               WHEN LN-HARDSHIP
                   MOVE 0 TO WS-RATE-BP
               WHEN OTHER
                   MOVE 150 TO WS-RATE-BP
                   MOVE 'Y' TO WS-RATE-FLAG
           END-EVALUATE.
       CALC-INTEREST.
           COMPUTE WS-INTEREST ROUNDED =
                   LN-PRINCIPAL * WS-RATE-BP / 10000.
       CALC-MINIMUM.
           COMPUTE WS-PAYOFF = LN-PRINCIPAL + WS-INTEREST
           COMPUTE WS-MIN-DUE ROUNDED =
                   LN-PRINCIPAL * 2 / 100 + WS-INTEREST
           IF WS-MIN-DUE < 25.00
               MOVE 25.00 TO WS-MIN-DUE
           END-IF
           IF WS-MIN-DUE > WS-PAYOFF
               MOVE WS-PAYOFF TO WS-MIN-DUE
           END-IF.
       ADD-TOTALS.
           ADD 1 TO WS-BILLED-COUNT
           ADD WS-INTEREST TO WS-TOTAL-INTEREST
           ADD WS-MIN-DUE TO WS-TOTAL-DUE
           IF WS-RATE-FLAG = 'Y'
               ADD 1 TO WS-DEFAULT-RATE-COUNT
           END-IF.
       WRITE-BILL.
           MOVE LN-ID TO BL-LOAN-ID
           MOVE LN-MEMBER-ID TO BL-MEMBER-ID
           MOVE LN-PRINCIPAL TO BL-PRINCIPAL
           MOVE WS-INTEREST TO BL-INTEREST
           MOVE WS-MIN-DUE TO BL-MIN-DUE
           EVALUATE TRUE
               WHEN WS-PAYOFF = 0
                   MOVE 'NOTHING DUE' TO BL-NOTE
               WHEN WS-MIN-DUE = WS-PAYOFF
                   MOVE 'FINAL PAYMENT' TO BL-NOTE
               WHEN WS-RATE-FLAG = 'Y'
                   MOVE 'CHECK RATE CODE' TO BL-NOTE
               WHEN OTHER
                   MOVE SPACES TO BL-NOTE
           END-EVALUATE
           WRITE BILL-REC FROM WS-BILL-LINE.
