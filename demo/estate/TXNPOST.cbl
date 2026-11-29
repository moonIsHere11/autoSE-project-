       IDENTIFICATION DIVISION.
       PROGRAM-ID. TXNPOST.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - nightly posting, step 2.
      * Applies the validated transactions (TXNGOOD) to the member
      * master (MEMBIN) and writes the posted master (MEMBOUT).  Both
      * inputs are in member-id order (balance-line match).  Refused
      * and unmatched transactions are listed on POSTLOG.
      * Posting rules:
      *   deposits always post; charges always post, even into
      *   overdraft, and add to the year-to-date fees; a withdrawal is
      *   refused (NSF) if the balance would fall below the tier's
      *   overdraft limit (gold -500.00, saver -100.00, basic 0.00);
      *   nothing posts to a closed account; a balance may not exceed
      *   +/- 9,999,999.99.
      * RETURN-CODE 4 when any transaction was refused or unmatched.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT MEMBER-IN     ASSIGN TO MEMBIN
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT TXN-FILE      ASSIGN TO TXNGOOD
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT MEMBER-OUT    ASSIGN TO MEMBOUT
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT POST-LOG      ASSIGN TO POSTLOG
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  MEMBER-IN.
           COPY MEMBREC.
       FD  TXN-FILE.
           COPY TXNREC.
       FD  MEMBER-OUT.
       01  MEMBER-OUT-REC              PIC X(40).
       FD  POST-LOG.
       01  POST-LOG-REC                PIC X(48).
       WORKING-STORAGE SECTION.
       01  WS-MB-KEY                   PIC X(6).
       01  WS-TX-KEY                   PIC X(6).
       01  WS-GOT-RECORD               PIC X.
       01  WS-BALANCE                  PIC S9(8)V99 VALUE 0.
       01  WS-NEW-BALANCE              PIC S9(8)V99 VALUE 0.
       01  WS-OD-LIMIT                 PIC S9(5)V99 VALUE 0.
       01  WS-YTD-FEES                 PIC 9(5)V99 VALUE 0.
       01  WS-POST-RESULT              PIC 9 VALUE 0.
           88  WS-POSTED-OK            VALUE 0.
       01  WS-COUNTERS.
           05  WS-MB-READ              PIC 9(5) VALUE 0.
           05  WS-MB-BAD               PIC 9(5) VALUE 0.
           05  WS-MB-WRITTEN           PIC 9(5) VALUE 0.
           05  WS-TX-READ              PIC 9(5) VALUE 0.
           05  WS-TX-BAD               PIC 9(5) VALUE 0.
           05  WS-POSTED               PIC 9(5) VALUE 0.
           05  WS-REFUSED              PIC 9(5) VALUE 0.
           05  WS-UNMATCHED            PIC 9(5) VALUE 0.
       01  WS-LOG-LINE.
           05  LG-MEMBER               PIC X(6).
           05  FILLER                  PIC X VALUE SPACE.
           05  LG-CODE                 PIC X.
           05  FILLER                  PIC X VALUE SPACE.
           05  LG-AMOUNT               PIC Z,ZZZ,ZZ9.99.
           05  FILLER                  PIC X VALUE SPACE.
           05  LG-MESSAGE              PIC X(26).
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT MEMBER-IN TXN-FILE
                OUTPUT MEMBER-OUT POST-LOG
           PERFORM READ-MEMBER
           PERFORM READ-TXN
           PERFORM UNTIL WS-MB-KEY = HIGH-VALUES
                     AND WS-TX-KEY = HIGH-VALUES
               EVALUATE TRUE
                   WHEN WS-TX-KEY < WS-MB-KEY
                       MOVE 'NO SUCH MEMBER' TO LG-MESSAGE
                       PERFORM WRITE-LOG
                       ADD 1 TO WS-UNMATCHED
                       PERFORM READ-TXN
                   WHEN WS-TX-KEY = WS-MB-KEY
                       PERFORM APPLY-TXN
                       PERFORM LOG-RESULT
                       PERFORM READ-TXN
                   WHEN OTHER
                       PERFORM WRITE-MEMBER
                       PERFORM READ-MEMBER
               END-EVALUATE
           END-PERFORM
           CLOSE MEMBER-IN TXN-FILE MEMBER-OUT POST-LOG
           DISPLAY 'TXNPOST MEMBERS ' WS-MB-READ ' WRITTEN '
                   WS-MB-WRITTEN ' BAD ' WS-MB-BAD
           DISPLAY 'TXNPOST TXNS ' WS-TX-READ ' POSTED ' WS-POSTED
                   ' REFUSED ' WS-REFUSED ' UNMATCHED ' WS-UNMATCHED
                   ' BAD ' WS-TX-BAD
           IF WS-REFUSED > 0 OR WS-UNMATCHED > 0
               MOVE 4 TO RETURN-CODE
           ELSE
               MOVE 0 TO RETURN-CODE
           END-IF
           STOP RUN.
       READ-MEMBER.
           MOVE 'N' TO WS-GOT-RECORD
           PERFORM UNTIL WS-GOT-RECORD = 'Y'
               READ MEMBER-IN
                   AT END
                       MOVE HIGH-VALUES TO WS-MB-KEY
                       MOVE 'Y' TO WS-GOT-RECORD
                   NOT AT END
                       ADD 1 TO WS-MB-READ
                       IF MB-BALANCE IS NUMERIC
                          AND MB-YTD-FEES IS NUMERIC
                           MOVE MB-ID TO WS-MB-KEY
                           COMPUTE WS-BALANCE = MB-BALANCE
                           MOVE MB-YTD-FEES TO WS-YTD-FEES
                           MOVE 'Y' TO WS-GOT-RECORD
                       ELSE
                           ADD 1 TO WS-MB-BAD
                       END-IF
               END-READ
           END-PERFORM.
       READ-TXN.
           MOVE 'N' TO WS-GOT-RECORD
           PERFORM UNTIL WS-GOT-RECORD = 'Y'
               READ TXN-FILE
                   AT END
                       MOVE HIGH-VALUES TO WS-TX-KEY
                       MOVE 'Y' TO WS-GOT-RECORD
                   NOT AT END
                       ADD 1 TO WS-TX-READ
                       IF TXN-AMOUNT IS NUMERIC
                           MOVE TXN-MEMBER-ID TO WS-TX-KEY
                           MOVE 'Y' TO WS-GOT-RECORD
                       ELSE
                           ADD 1 TO WS-TX-BAD
                       END-IF
               END-READ
           END-PERFORM.
      *    Result: 0 posted, 1 NSF, 2 account closed, 3 balance limit,
      *    4 unknown transaction code.
       APPLY-TXN.
           MOVE 0 TO WS-POST-RESULT
           IF MB-CLOSED
               MOVE 2 TO WS-POST-RESULT
           ELSE
               EVALUATE TRUE
                   WHEN TXN-DEPOSIT
                       COMPUTE WS-NEW-BALANCE = WS-BALANCE + TXN-AMOUNT
                   WHEN TXN-WITHDRAWAL
                       COMPUTE WS-NEW-BALANCE = WS-BALANCE - TXN-AMOUNT
                       PERFORM SET-OD-LIMIT
                       IF WS-NEW-BALANCE < WS-OD-LIMIT
                           MOVE 1 TO WS-POST-RESULT
                       END-IF
                   WHEN TXN-CHARGE
                       COMPUTE WS-NEW-BALANCE = WS-BALANCE - TXN-AMOUNT
                   WHEN OTHER
                       MOVE 4 TO WS-POST-RESULT
               END-EVALUATE
           END-IF
           IF WS-POSTED-OK
               IF WS-NEW-BALANCE > 9999999.99
                  OR WS-NEW-BALANCE < -9999999.99
                   MOVE 3 TO WS-POST-RESULT
               ELSE
                   MOVE WS-NEW-BALANCE TO WS-BALANCE
                   IF TXN-CHARGE
                       ADD TXN-AMOUNT TO WS-YTD-FEES
                   END-IF
               END-IF
           END-IF.
       SET-OD-LIMIT.
           EVALUATE TRUE
               WHEN MB-GOLD
                   MOVE -500.00 TO WS-OD-LIMIT
               WHEN MB-SAVER
                   MOVE -100.00 TO WS-OD-LIMIT
               WHEN OTHER
                   MOVE 0 TO WS-OD-LIMIT
           END-EVALUATE.
       LOG-RESULT.
           EVALUATE WS-POST-RESULT
               WHEN 0
                   ADD 1 TO WS-POSTED
               WHEN 1
                   MOVE 'REFUSED - NSF' TO LG-MESSAGE
               WHEN 2
                   MOVE 'REFUSED - ACCOUNT CLOSED' TO LG-MESSAGE
               WHEN 3
                   MOVE 'REFUSED - BALANCE LIMIT' TO LG-MESSAGE
               WHEN OTHER
                   MOVE 'REFUSED - UNKNOWN CODE' TO LG-MESSAGE
           END-EVALUATE
           IF NOT WS-POSTED-OK
               ADD 1 TO WS-REFUSED
               PERFORM WRITE-LOG
           END-IF.
       WRITE-LOG.
           MOVE TXN-MEMBER-ID TO LG-MEMBER
           MOVE TXN-CODE TO LG-CODE
           MOVE TXN-AMOUNT TO LG-AMOUNT
           WRITE POST-LOG-REC FROM WS-LOG-LINE.
       WRITE-MEMBER.
           COMPUTE MB-BALANCE = WS-BALANCE
           MOVE WS-YTD-FEES TO MB-YTD-FEES
           WRITE MEMBER-OUT-REC FROM MEMBER-REC
           ADD 1 TO WS-MB-WRITTEN.
