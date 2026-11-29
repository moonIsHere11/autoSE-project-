       IDENTIFICATION DIVISION.
       PROGRAM-ID. TXNSUMM.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - nightly posting, step 3.
      * Daily transaction summary for the operations desk.  Reads the
      * validated transactions (TXNGOOD) and writes SUMMRPT: count and
      * value per transaction type, the net cash flow of the day
      * (deposits less withdrawals and charges), the average deposit,
      * the estimated card-network cost of withdrawals (0.20% of their
      * value) and the largest single transaction.
      * RETURN-CODE 4 when bad records were skipped, else 0.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT TXN-FILE      ASSIGN TO TXNGOOD
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT SUMMARY-FILE  ASSIGN TO SUMMRPT
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  TXN-FILE.
           COPY TXNREC.
       FD  SUMMARY-FILE.
       01  SUMMARY-REC                 PIC X(50).
       WORKING-STORAGE SECTION.
       01  WS-EOF                      PIC X VALUE 'N'.
       01  WS-READ-COUNT               PIC 9(5) VALUE 0.
       01  WS-BAD-COUNT                PIC 9(5) VALUE 0.
       01  WS-DEP-COUNT                PIC 9(5) VALUE 0.
       01  WS-WDL-COUNT                PIC 9(5) VALUE 0.
       01  WS-CHG-COUNT                PIC 9(5) VALUE 0.
       01  WS-OTHER-COUNT              PIC 9(5) VALUE 0.
       01  WS-DEP-TOTAL                PIC 9(9)V99 VALUE 0.
       01  WS-WDL-TOTAL                PIC 9(9)V99 VALUE 0.
       01  WS-CHG-TOTAL                PIC 9(9)V99 VALUE 0.
       01  WS-NET-FLOW                 PIC S9(10)V99 VALUE 0.
       01  WS-COST-BP                  PIC 9(3) VALUE 20.
       01  WS-NETWORK-COST             PIC 9(7)V99 VALUE 0.
       01  WS-AVG-DEPOSIT              PIC 9(7)V99 VALUE 0.
       01  WS-MAX-AMOUNT               PIC 9(7)V99 VALUE 0.
       01  WS-MAX-MEMBER               PIC X(6) VALUE SPACES.
       01  WS-TYPE-LINE.
           05  TY-LABEL                PIC X(12).
           05  TY-COUNT                PIC ZZ,ZZ9.
           05  FILLER                  PIC X(2) VALUE SPACES.
           05  TY-AMOUNT               PIC ZZZ,ZZZ,ZZ9.99.
       01  WS-AMOUNT-LINE.
           05  AM-LABEL                PIC X(20).
           05  AM-AMOUNT               PIC ---,---,---,--9.99.
       01  WS-MAX-LINE.
           05  FILLER                  PIC X(20)
                                       VALUE 'LARGEST ITEM'.
           05  MX-MEMBER               PIC X(6).
           05  FILLER                  PIC X VALUE SPACE.
           05  MX-AMOUNT               PIC Z,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT TXN-FILE
                OUTPUT SUMMARY-FILE
           PERFORM READ-TXN
           PERFORM UNTIL WS-EOF = 'Y'
               IF TXN-AMOUNT IS NUMERIC
                   PERFORM ACCUMULATE
               ELSE
                   ADD 1 TO WS-BAD-COUNT
               END-IF
               PERFORM READ-TXN
           END-PERFORM
           PERFORM COMPUTE-NET
           PERFORM ESTIMATE-COST
           PERFORM COMPUTE-AVERAGE
           PERFORM WRITE-SUMMARY
           CLOSE TXN-FILE SUMMARY-FILE
           DISPLAY 'TXNSUMM READ ' WS-READ-COUNT ' BAD ' WS-BAD-COUNT
                   ' OTHER ' WS-OTHER-COUNT
           IF WS-BAD-COUNT > 0
               MOVE 4 TO RETURN-CODE
           ELSE
               MOVE 0 TO RETURN-CODE
           END-IF
           STOP RUN.
       READ-TXN.
           READ TXN-FILE
               AT END
                   MOVE 'Y' TO WS-EOF
               NOT AT END
                   ADD 1 TO WS-READ-COUNT
           END-READ.
       ACCUMULATE.
           EVALUATE TRUE
               WHEN TXN-DEPOSIT
                   ADD 1 TO WS-DEP-COUNT
                   ADD TXN-AMOUNT TO WS-DEP-TOTAL
               WHEN TXN-WITHDRAWAL
                   ADD 1 TO WS-WDL-COUNT
                   ADD TXN-AMOUNT TO WS-WDL-TOTAL
               WHEN TXN-CHARGE
                   ADD 1 TO WS-CHG-COUNT
                   ADD TXN-AMOUNT TO WS-CHG-TOTAL
               WHEN OTHER
                   ADD 1 TO WS-OTHER-COUNT
           END-EVALUATE
           IF TXN-AMOUNT > WS-MAX-AMOUNT
               MOVE TXN-AMOUNT TO WS-MAX-AMOUNT
               MOVE TXN-MEMBER-ID TO WS-MAX-MEMBER
           END-IF.
       COMPUTE-NET.
           COMPUTE WS-NET-FLOW = WS-DEP-TOTAL - WS-WDL-TOTAL
                               - WS-CHG-TOTAL.
       ESTIMATE-COST.
           COMPUTE WS-NETWORK-COST ROUNDED =
                   WS-WDL-TOTAL * WS-COST-BP / 10000.
       COMPUTE-AVERAGE.
           IF WS-DEP-COUNT = 0
               MOVE 0 TO WS-AVG-DEPOSIT
           ELSE
               DIVIDE WS-DEP-TOTAL BY WS-DEP-COUNT
                   GIVING WS-AVG-DEPOSIT ROUNDED
           END-IF.
       WRITE-SUMMARY.
           MOVE 'DEPOSITS' TO TY-LABEL
           MOVE WS-DEP-COUNT TO TY-COUNT
           MOVE WS-DEP-TOTAL TO TY-AMOUNT
           WRITE SUMMARY-REC FROM WS-TYPE-LINE
           MOVE 'WITHDRAWALS' TO TY-LABEL
           MOVE WS-WDL-COUNT TO TY-COUNT
           MOVE WS-WDL-TOTAL TO TY-AMOUNT
           WRITE SUMMARY-REC FROM WS-TYPE-LINE
           MOVE 'CHARGES' TO TY-LABEL
           MOVE WS-CHG-COUNT TO TY-COUNT
           MOVE WS-CHG-TOTAL TO TY-AMOUNT
           WRITE SUMMARY-REC FROM WS-TYPE-LINE
           MOVE 'NET CASH FLOW' TO AM-LABEL
           MOVE WS-NET-FLOW TO AM-AMOUNT
           WRITE SUMMARY-REC FROM WS-AMOUNT-LINE
           MOVE 'AVERAGE DEPOSIT' TO AM-LABEL
           MOVE WS-AVG-DEPOSIT TO AM-AMOUNT
           WRITE SUMMARY-REC FROM WS-AMOUNT-LINE
           MOVE 'NETWORK COST (EST)' TO AM-LABEL
           MOVE WS-NETWORK-COST TO AM-AMOUNT
           WRITE SUMMARY-REC FROM WS-AMOUNT-LINE
           MOVE WS-MAX-MEMBER TO MX-MEMBER
           MOVE WS-MAX-AMOUNT TO MX-AMOUNT
           WRITE SUMMARY-REC FROM WS-MAX-LINE.
