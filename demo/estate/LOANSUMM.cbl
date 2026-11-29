       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOANSUMM.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - cycle end, loan
      * portfolio summary for the credit committee.
      * Reads the aged loan file (LOANIN) and writes PORTRPT: principal
      * by rate band, the delinquent share of the book (loans more than
      * 30 days late), the average loan and the largest loan.
      * RETURN-CODE 4 when bad records were skipped, else 0.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT LOAN-FILE     ASSIGN TO LOANIN
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT REPORT-FILE   ASSIGN TO PORTRPT
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  LOAN-FILE.
           COPY LOANREC.
       FD  REPORT-FILE.
       01  REPORT-REC                  PIC X(48).
       WORKING-STORAGE SECTION.
       01  WS-EOF                      PIC X VALUE 'N'.
       01  WS-READ-COUNT               PIC 9(5) VALUE 0.
       01  WS-BAD-COUNT                PIC 9(5) VALUE 0.
       01  WS-LOAN-COUNT               PIC 9(5) VALUE 0.
       01  WS-DELINQ-COUNT             PIC 9(5) VALUE 0.
       01  WS-UNKNOWN-BAND             PIC 9(5) VALUE 0.
       01  WS-TOTAL-PRINCIPAL          PIC 9(9)V99 VALUE 0.
       01  WS-BAND-A                   PIC 9(9)V99 VALUE 0.
       01  WS-BAND-B                   PIC 9(9)V99 VALUE 0.
       01  WS-BAND-C                   PIC 9(9)V99 VALUE 0.
       01  WS-BAND-H                   PIC 9(9)V99 VALUE 0.
       01  WS-DELINQ-PRINCIPAL         PIC 9(9)V99 VALUE 0.
       01  WS-LARGEST                  PIC 9(7)V99 VALUE 0.
       01  WS-LARGEST-ID               PIC X(8) VALUE SPACES.
       01  WS-DELINQ-PCT               PIC 9(3)V99 VALUE 0.
       01  WS-AVG-PRINCIPAL            PIC 9(7)V99 VALUE 0.
       01  WS-AMOUNT-LINE.
           05  AL-LABEL                PIC X(20).
           05  AL-AMOUNT               PIC ZZZ,ZZZ,ZZ9.99.
       01  WS-PCT-LINE.
           05  FILLER                  PIC X(20)
                                       VALUE 'DELINQUENT SHARE'.
           05  PL-PCT                  PIC ZZ9.99.
           05  FILLER                  PIC X(2) VALUE ' %'.
       01  WS-LARGEST-LINE.
           05  FILLER                  PIC X(14) VALUE 'LARGEST LOAN'.
           05  LL-ID                   PIC X(8).
           05  FILLER                  PIC X VALUE SPACE.
           05  LL-AMOUNT               PIC Z,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT LOAN-FILE
                OUTPUT REPORT-FILE
           PERFORM READ-LOAN
           PERFORM UNTIL WS-EOF = 'Y'
               IF LN-PRINCIPAL IS NUMERIC AND LN-DAYS-LATE IS NUMERIC
                   PERFORM ACCUMULATE
               ELSE
                   ADD 1 TO WS-BAD-COUNT
               END-IF
               PERFORM READ-LOAN
           END-PERFORM
           PERFORM COMPUTE-RATIOS
           PERFORM WRITE-REPORT
           CLOSE LOAN-FILE REPORT-FILE
           DISPLAY 'LOANSUMM READ ' WS-READ-COUNT ' LOANS '
                   WS-LOAN-COUNT ' DELINQUENT ' WS-DELINQ-COUNT
                   ' BAD ' WS-BAD-COUNT
           IF WS-BAD-COUNT > 0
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
       ACCUMULATE.
           ADD 1 TO WS-LOAN-COUNT
           ADD LN-PRINCIPAL TO WS-TOTAL-PRINCIPAL
           EVALUATE TRUE
               WHEN LN-RATE-A
                   ADD LN-PRINCIPAL TO WS-BAND-A
               WHEN LN-RATE-B
                   ADD LN-PRINCIPAL TO WS-BAND-B
               WHEN LN-RATE-C
                   ADD LN-PRINCIPAL TO WS-BAND-C
               WHEN LN-HARDSHIP
                   ADD LN-PRINCIPAL TO WS-BAND-H
               WHEN OTHER
                   ADD 1 TO WS-UNKNOWN-BAND
           END-EVALUATE
           IF LN-DAYS-LATE > 30
               ADD 1 TO WS-DELINQ-COUNT
               ADD LN-PRINCIPAL TO WS-DELINQ-PRINCIPAL
           END-IF
           IF LN-PRINCIPAL > WS-LARGEST
               MOVE LN-PRINCIPAL TO WS-LARGEST
               MOVE LN-ID TO WS-LARGEST-ID
           END-IF.
       COMPUTE-RATIOS.
           IF WS-TOTAL-PRINCIPAL = 0
               MOVE 0 TO WS-DELINQ-PCT
           ELSE
               COMPUTE WS-DELINQ-PCT ROUNDED =
                       WS-DELINQ-PRINCIPAL * 100 / WS-TOTAL-PRINCIPAL
           END-IF
           IF WS-LOAN-COUNT = 0
               MOVE 0 TO WS-AVG-PRINCIPAL
           ELSE
               DIVIDE WS-TOTAL-PRINCIPAL BY WS-LOAN-COUNT
                   GIVING WS-AVG-PRINCIPAL ROUNDED
           END-IF.
       WRITE-REPORT.
           MOVE 'BAND A' TO AL-LABEL
           MOVE WS-BAND-A TO AL-AMOUNT
           WRITE REPORT-REC FROM WS-AMOUNT-LINE
           MOVE 'BAND B' TO AL-LABEL
           MOVE WS-BAND-B TO AL-AMOUNT
           WRITE REPORT-REC FROM WS-AMOUNT-LINE
           MOVE 'BAND C' TO AL-LABEL
           MOVE WS-BAND-C TO AL-AMOUNT
           WRITE REPORT-REC FROM WS-AMOUNT-LINE
           MOVE 'HARDSHIP PLANS' TO AL-LABEL
           MOVE WS-BAND-H TO AL-AMOUNT
           WRITE REPORT-REC FROM WS-AMOUNT-LINE
           MOVE 'TOTAL BOOK' TO AL-LABEL
           MOVE WS-TOTAL-PRINCIPAL TO AL-AMOUNT
           WRITE REPORT-REC FROM WS-AMOUNT-LINE
           MOVE 'AVERAGE LOAN' TO AL-LABEL
           MOVE WS-AVG-PRINCIPAL TO AL-AMOUNT
           WRITE REPORT-REC FROM WS-AMOUNT-LINE
           MOVE WS-DELINQ-PCT TO PL-PCT
           WRITE REPORT-REC FROM WS-PCT-LINE
           MOVE WS-LARGEST-ID TO LL-ID
           MOVE WS-LARGEST TO LL-AMOUNT
           WRITE REPORT-REC FROM WS-LARGEST-LINE.
