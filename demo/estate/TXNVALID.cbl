       IDENTIFICATION DIVISION.
       PROGRAM-ID. TXNVALID.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - nightly posting, step 1.
      * Checks the day's member transactions from the branches (TXNIN).
      * Good transactions are copied unchanged to TXNGOOD for posting;
      * bad ones go to TXNREJ with the reason.  Counts and the total
      * accepted amount are written to the job log.
      * Rules: member id present; code D (deposit), W (withdrawal) or
      * C (charge); amount and branch numeric and not zero; a single
      * withdrawal may not exceed the counter limit of 2,500.00.
      * RETURN-CODE 4 when at least one transaction was rejected.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT TXN-IN-FILE   ASSIGN TO TXNIN
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT TXN-GOOD-FILE ASSIGN TO TXNGOOD
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT TXN-REJ-FILE  ASSIGN TO TXNREJ
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  TXN-IN-FILE.
           COPY TXNREC.
       FD  TXN-GOOD-FILE.
       01  GOOD-REC                    PIC X(30).
       FD  TXN-REJ-FILE.
       01  REJ-REC                     PIC X(56).
       WORKING-STORAGE SECTION.
       01  WS-EOF                      PIC X VALUE 'N'.
       01  WS-FIELDS-OK                PIC X VALUE 'Y'.
       01  WS-REJ-CODE                 PIC 9 VALUE 0.
           88  WS-TXN-OK               VALUE 0.
       01  WS-WDL-LIMIT                PIC 9(5)V99 VALUE 2500.00.
       01  WS-LARGE-LIMIT              PIC 9(5)V99 VALUE 10000.00.
       01  WS-READ-COUNT               PIC 9(5) VALUE 0.
       01  WS-GOOD-COUNT               PIC 9(5) VALUE 0.
       01  WS-REJ-COUNT                PIC 9(5) VALUE 0.
       01  WS-LARGE-COUNT              PIC 9(5) VALUE 0.
       01  WS-GOOD-TOTAL               PIC 9(9)V99 VALUE 0.
       01  WS-REJ-LINE.
           05  RJ-TXN                  PIC X(30).
           05  FILLER                  PIC X(2) VALUE SPACES.
           05  RJ-REASON               PIC X(24).
       01  WS-TOTAL-LINE.
           05  FILLER                  PIC X(16)
                                       VALUE 'ACCEPTED AMOUNT'.
           05  TL-TOTAL                PIC ZZZ,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT TXN-IN-FILE
                OUTPUT TXN-GOOD-FILE TXN-REJ-FILE
           PERFORM READ-TXN
           PERFORM UNTIL WS-EOF = 'Y'
               PERFORM VALIDATE-TXN
               IF WS-TXN-OK
                   PERFORM TALLY-GOOD
                   WRITE GOOD-REC FROM TXN-REC
               ELSE
                   PERFORM WRITE-REJECT
               END-IF
               PERFORM READ-TXN
           END-PERFORM
           CLOSE TXN-IN-FILE TXN-GOOD-FILE TXN-REJ-FILE
           PERFORM SHOW-TOTALS
           STOP RUN.
       READ-TXN.
           READ TXN-IN-FILE
               AT END
                   MOVE 'Y' TO WS-EOF
               NOT AT END
                   ADD 1 TO WS-READ-COUNT
                   IF TXN-AMOUNT IS NUMERIC AND TXN-BRANCH IS NUMERIC
                       MOVE 'Y' TO WS-FIELDS-OK
                   ELSE
                       MOVE 'N' TO WS-FIELDS-OK
                   END-IF
           END-READ.
      *    Sets WS-REJ-CODE: 0 = good, else the first rule broken.
       VALIDATE-TXN.
           MOVE 0 TO WS-REJ-CODE
           EVALUATE TRUE
               WHEN TXN-MEMBER-ID = SPACES
                   MOVE 1 TO WS-REJ-CODE
               WHEN NOT (TXN-DEPOSIT OR TXN-WITHDRAWAL OR TXN-CHARGE)
                   MOVE 2 TO WS-REJ-CODE
               WHEN WS-FIELDS-OK NOT = 'Y'
                   MOVE 3 TO WS-REJ-CODE
               WHEN TXN-AMOUNT = ZERO
                   MOVE 4 TO WS-REJ-CODE
               WHEN TXN-BRANCH = ZERO
                   MOVE 5 TO WS-REJ-CODE
               WHEN TXN-WITHDRAWAL AND TXN-AMOUNT > WS-WDL-LIMIT
                   MOVE 6 TO WS-REJ-CODE
           END-EVALUATE.
       TALLY-GOOD.
           ADD 1 TO WS-GOOD-COUNT
           ADD TXN-AMOUNT TO WS-GOOD-TOTAL
           IF TXN-AMOUNT NOT < WS-LARGE-LIMIT
               ADD 1 TO WS-LARGE-COUNT
           END-IF.
       WRITE-REJECT.
           ADD 1 TO WS-REJ-COUNT
           EVALUATE WS-REJ-CODE
               WHEN 1
                   MOVE 'MISSING MEMBER ID' TO RJ-REASON
               WHEN 2
                   MOVE 'UNKNOWN TXN CODE' TO RJ-REASON
               WHEN 3
                   MOVE 'NON-NUMERIC FIELD' TO RJ-REASON
               WHEN 4
                   MOVE 'ZERO AMOUNT' TO RJ-REASON
               WHEN 5
                   MOVE 'NO BRANCH' TO RJ-REASON
               WHEN OTHER
                   MOVE 'OVER WITHDRAWAL LIMIT' TO RJ-REASON
           END-EVALUATE
           MOVE TXN-REC TO RJ-TXN
           WRITE REJ-REC FROM WS-REJ-LINE.
       SHOW-TOTALS.
           DISPLAY 'TXNVALID READ ' WS-READ-COUNT ' ACCEPTED '
                   WS-GOOD-COUNT ' REJECTED ' WS-REJ-COUNT
                   ' LARGE ' WS-LARGE-COUNT
           MOVE WS-GOOD-TOTAL TO TL-TOTAL
           DISPLAY WS-TOTAL-LINE
           IF WS-REJ-COUNT > 0
               MOVE 4 TO RETURN-CODE
           ELSE
               MOVE 0 TO RETURN-CODE
           END-IF.
