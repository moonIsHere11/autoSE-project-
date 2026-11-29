       IDENTIFICATION DIVISION.
       PROGRAM-ID. MEMBSYNC.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - nightly posting, step 4.
      * Copies the posted member master (MEMBIN) into the DB2 table
      * LVMC.MEMBER_ACCOUNT used by the branch and online systems:
      * existing members are updated, new members inserted.
      * Runs under IKJEFT01 (DSN RUN PROGRAM(MEMBSYNC)).
      * Needs the DB2 precompiler - not compiled by plain GnuCOBOL.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT MEMBER-IN     ASSIGN TO MEMBIN
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  MEMBER-IN.
           COPY MEMBREC.
       WORKING-STORAGE SECTION.
       01  WS-EOF                      PIC X VALUE 'N'.
       01  WS-READ-COUNT               PIC 9(5) VALUE 0.
       01  WS-UPDATED                  PIC 9(5) VALUE 0.
       01  WS-INSERTED                 PIC 9(5) VALUE 0.
       01  WS-SQL-ERRORS               PIC 9(5) VALUE 0.
           EXEC SQL INCLUDE SQLCA END-EXEC.
       01  HV-MEMBER-ID                PIC X(6).
       01  HV-TIER                     PIC X.
       01  HV-BALANCE                  PIC S9(7)V99 COMP-3.
       01  HV-YTD-FEES                 PIC S9(5)V99 COMP-3.
       01  HV-STATUS                   PIC X.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT MEMBER-IN
           PERFORM READ-MEMBER
           PERFORM UNTIL WS-EOF = 'Y'
               PERFORM SYNC-MEMBER
               PERFORM READ-MEMBER
           END-PERFORM
           CLOSE MEMBER-IN
           EXEC SQL COMMIT END-EXEC
           DISPLAY 'MEMBSYNC READ ' WS-READ-COUNT ' UPDATED '
                   WS-UPDATED ' INSERTED ' WS-INSERTED
                   ' SQL ERRORS ' WS-SQL-ERRORS
           IF WS-SQL-ERRORS > 0
               MOVE 8 TO RETURN-CODE
           END-IF
           STOP RUN.
       READ-MEMBER.
           READ MEMBER-IN
               AT END
                   MOVE 'Y' TO WS-EOF
               NOT AT END
                   ADD 1 TO WS-READ-COUNT
           END-READ.
       SYNC-MEMBER.
           MOVE MB-ID TO HV-MEMBER-ID
           MOVE MB-TIER TO HV-TIER
           MOVE MB-BALANCE TO HV-BALANCE
           MOVE MB-YTD-FEES TO HV-YTD-FEES
           MOVE MB-STATUS TO HV-STATUS
           EXEC SQL
               UPDATE LVMC.MEMBER_ACCOUNT
                  SET TIER     = :HV-TIER,
                      BALANCE  = :HV-BALANCE,
                      YTD_FEES = :HV-YTD-FEES,
                      STATUS   = :HV-STATUS
                WHERE MEMBER_ID = :HV-MEMBER-ID
           END-EXEC
           EVALUATE SQLCODE
               WHEN 0
                   ADD 1 TO WS-UPDATED
               WHEN 100
                   PERFORM INSERT-MEMBER
               WHEN OTHER
                   ADD 1 TO WS-SQL-ERRORS
           END-EVALUATE.
       INSERT-MEMBER.
           EXEC SQL
               INSERT INTO LVMC.MEMBER_ACCOUNT
                      (MEMBER_ID, TIER, BALANCE, YTD_FEES, STATUS)
               VALUES (:HV-MEMBER-ID, :HV-TIER, :HV-BALANCE,
                       :HV-YTD-FEES, :HV-STATUS)
           END-EXEC
           IF SQLCODE = 0
               ADD 1 TO WS-INSERTED
           ELSE
               ADD 1 TO WS-SQL-ERRORS
           END-IF.
