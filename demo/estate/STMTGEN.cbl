       IDENTIFICATION DIVISION.
       PROGRAM-ID. STMTGEN.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - cycle end, step 2.
      * Member statements.  Reads the cycled member master (MEMBIN,
      * written by FEEASSES) and writes a short statement per member to
      * STMTOUT: the balance, the fees paid this year and next month's
      * projected fee, interest and balance (from FEECALC).  Members
      * whose projection is overdrawn or under 100.00 get a notice.
      * Closed accounts get a closing statement with no projection.
      * RETURN-CODE 4 when bad records were skipped, else 0.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT MEMBER-IN     ASSIGN TO MEMBIN
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT STATEMENTS    ASSIGN TO STMTOUT
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  MEMBER-IN.
           COPY MEMBREC.
       FD  STATEMENTS.
       01  STATEMENT-REC               PIC X(72).
       WORKING-STORAGE SECTION.
       01  WS-EOF                      PIC X VALUE 'N'.
      *    parameters for FEECALC (same pictures as its LINKAGE)
       01  WS-BALANCE                  PIC S9(7)V99 VALUE 0.
       01  WS-FEE                      PIC 9(3)V99 VALUE 0.
       01  WS-INTEREST                 PIC S9(5)V99 VALUE 0.
       01  WS-PROJECTED                PIC S9(8)V99 VALUE 0.
       01  WS-NOTICE                   PIC 9 VALUE 0.
       01  WS-READ-COUNT               PIC 9(5) VALUE 0.
       01  WS-BAD-COUNT                PIC 9(5) VALUE 0.
       01  WS-STMT-COUNT               PIC 9(5) VALUE 0.
       01  WS-NOTICE-COUNT             PIC 9(5) VALUE 0.
       01  WS-HEAD-LINE.
           05  FILLER                  PIC X(14) VALUE 'STATEMENT FOR'.
           05  HD-MEMBER               PIC X(6).
           05  FILLER                  PIC X VALUE SPACE.
           05  HD-NAME                 PIC X(16).
           05  FILLER                  PIC X(6) VALUE ' TIER'.
           05  HD-TIER                 PIC X.
           05  FILLER                  PIC X VALUE SPACE.
           05  HD-STATUS               PIC X(6).
       01  WS-BALANCE-LINE.
           05  FILLER                  PIC X(11) VALUE '  BALANCE'.
           05  BL-BALANCE              PIC Z,ZZZ,ZZ9.99-.
           05  FILLER                  PIC X(16)
                                       VALUE '  FEES THIS YEAR'.
           05  BL-YTD-FEES             PIC ZZ,ZZ9.99.
       01  WS-PROJECT-LINE.
           05  FILLER                  PIC X(11) VALUE '  NEXT FEE'.
           05  PJ-FEE                  PIC ZZ9.99.
           05  FILLER                  PIC X(11) VALUE '  INTEREST'.
           05  PJ-INTEREST             PIC ZZ,ZZ9.99-.
           05  FILLER                  PIC X(12) VALUE '  PROJECTED'.
           05  PJ-PROJECTED            PIC ZZ,ZZZ,ZZ9.99-.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT MEMBER-IN
                OUTPUT STATEMENTS
           PERFORM READ-MEMBER
           PERFORM UNTIL WS-EOF = 'Y'
               IF MB-BALANCE IS NUMERIC AND MB-YTD-FEES IS NUMERIC
                   PERFORM PRODUCE-STATEMENT
               ELSE
                   ADD 1 TO WS-BAD-COUNT
               END-IF
               PERFORM READ-MEMBER
           END-PERFORM
           CLOSE MEMBER-IN STATEMENTS
           DISPLAY 'STMTGEN READ ' WS-READ-COUNT ' STATEMENTS '
                   WS-STMT-COUNT ' NOTICES ' WS-NOTICE-COUNT
                   ' BAD ' WS-BAD-COUNT
           IF WS-BAD-COUNT > 0
               MOVE 4 TO RETURN-CODE
           ELSE
               MOVE 0 TO RETURN-CODE
           END-IF
           STOP RUN.
       READ-MEMBER.
           READ MEMBER-IN
               AT END
                   MOVE 'Y' TO WS-EOF
               NOT AT END
                   ADD 1 TO WS-READ-COUNT
           END-READ.
       PRODUCE-STATEMENT.
           COMPUTE WS-BALANCE = MB-BALANCE
           MOVE 0 TO WS-NOTICE
           MOVE MB-ID TO HD-MEMBER
           MOVE MB-NAME TO HD-NAME
           MOVE MB-TIER TO HD-TIER
           IF MB-ACTIVE
               MOVE 'ACTIVE' TO HD-STATUS
           ELSE
               MOVE 'CLOSED' TO HD-STATUS
           END-IF
           WRITE STATEMENT-REC FROM WS-HEAD-LINE
           MOVE WS-BALANCE TO BL-BALANCE
           MOVE MB-YTD-FEES TO BL-YTD-FEES
           WRITE STATEMENT-REC FROM WS-BALANCE-LINE
           IF MB-ACTIVE
               MOVE 0 TO WS-FEE WS-INTEREST
               CALL 'FEECALC' USING WS-BALANCE MB-TIER
                                    WS-FEE WS-INTEREST
               PERFORM PROJECT-BALANCE
               MOVE WS-FEE TO PJ-FEE
               MOVE WS-INTEREST TO PJ-INTEREST
               MOVE WS-PROJECTED TO PJ-PROJECTED
               WRITE STATEMENT-REC FROM WS-PROJECT-LINE
               PERFORM WRITE-NOTICE
           END-IF
           ADD 1 TO WS-STMT-COUNT.
      *    Notice: 1 = projected overdrawn, 2 = projected under 100.00.
       PROJECT-BALANCE.
           COMPUTE WS-PROJECTED = WS-BALANCE - WS-FEE + WS-INTEREST
           EVALUATE TRUE
               WHEN WS-PROJECTED < 0
                   MOVE 1 TO WS-NOTICE
               WHEN WS-PROJECTED < 100.00
                   MOVE 2 TO WS-NOTICE
               WHEN OTHER
                   MOVE 0 TO WS-NOTICE
           END-EVALUATE
           IF WS-NOTICE > 0
               ADD 1 TO WS-NOTICE-COUNT
           END-IF.
       WRITE-NOTICE.
           EVALUATE WS-NOTICE
               WHEN 1
                   MOVE '  NOTICE: YOUR ACCOUNT WILL BE OVERDRAWN'
                       TO STATEMENT-REC
                   WRITE STATEMENT-REC
               WHEN 2
                   MOVE '  NOTICE: LOW BALANCE - FEES MAY APPLY'
                       TO STATEMENT-REC
                   WRITE STATEMENT-REC
           END-EVALUATE.
