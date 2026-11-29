       IDENTIFICATION DIVISION.
       PROGRAM-ID. FEEASSES.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - cycle end, step 1.
      * Charges the monthly maintenance fee and pays (or charges)
      * interest on every active member account.  Reads the posted
      * member master (MEMBIN), asks FEECALC for the fee and interest,
      * writes the cycled master (MEMBOUT) and a fee register (FEERPT).
      * Closed accounts are copied unchanged.  A new balance outside
      * +/- 9,999,999.99 is not applied (counted as a limit hit).
      * RETURN-CODE 4 when FEECALC reported a problem, a balance limit
      * was hit or bad records were skipped, else 0.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT MEMBER-IN     ASSIGN TO MEMBIN
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT MEMBER-OUT    ASSIGN TO MEMBOUT
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT FEE-REGISTER  ASSIGN TO FEERPT
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  MEMBER-IN.
           COPY MEMBREC.
       FD  MEMBER-OUT.
       01  MEMBER-OUT-REC              PIC X(40).
       FD  FEE-REGISTER.
       01  FEE-REGISTER-REC            PIC X(64).
       WORKING-STORAGE SECTION.
       01  WS-EOF                      PIC X VALUE 'N'.
      *    parameters for FEECALC (same pictures as its LINKAGE)
       01  WS-BALANCE                  PIC S9(7)V99 VALUE 0.
       01  WS-FEE                      PIC 9(3)V99 VALUE 0.
       01  WS-INTEREST                 PIC S9(5)V99 VALUE 0.
       01  WS-FEE-RC                   PIC 9 VALUE 0.
       01  WS-OLD-BALANCE              PIC S9(7)V99 VALUE 0.
       01  WS-NEW-BALANCE              PIC S9(8)V99 VALUE 0.
       01  WS-COUNTERS.
           05  WS-READ-COUNT           PIC 9(5) VALUE 0.
           05  WS-BAD-COUNT            PIC 9(5) VALUE 0.
           05  WS-ASSESSED-COUNT       PIC 9(5) VALUE 0.
           05  WS-CLOSED-COUNT         PIC 9(5) VALUE 0.
           05  WS-TIER-UNKNOWN         PIC 9(5) VALUE 0.
           05  WS-INT-OVERFLOW         PIC 9(5) VALUE 0.
           05  WS-LIMIT-COUNT          PIC 9(5) VALUE 0.
       01  WS-TOTAL-FEES               PIC 9(7)V99 VALUE 0.
       01  WS-TOTAL-CREDIT             PIC 9(7)V99 VALUE 0.
       01  WS-TOTAL-DEBIT              PIC 9(7)V99 VALUE 0.
       01  WS-REGISTER-LINE.
           05  RG-MEMBER               PIC X(6).
           05  FILLER                  PIC X VALUE SPACE.
           05  RG-TIER                 PIC X.
           05  FILLER                  PIC X VALUE SPACE.
           05  RG-OLD-BALANCE          PIC Z,ZZZ,ZZ9.99-.
           05  FILLER                  PIC X VALUE SPACE.
           05  RG-FEE                  PIC ZZ9.99.
           05  FILLER                  PIC X VALUE SPACE.
           05  RG-INTEREST             PIC ZZ,ZZ9.99-.
           05  FILLER                  PIC X VALUE SPACE.
           05  RG-NEW-BALANCE          PIC Z,ZZZ,ZZ9.99-.
           05  FILLER                  PIC X VALUE SPACE.
           05  RG-FLAG                 PIC X(8).
       01  WS-TOTAL-LINE.
           05  FILLER                  PIC X(5) VALUE 'FEES'.
           05  TL-FEES                 PIC Z,ZZZ,ZZ9.99.
           05  FILLER                  PIC X(9) VALUE '  CREDIT'.
           05  TL-CREDIT               PIC Z,ZZZ,ZZ9.99.
           05  FILLER                  PIC X(8) VALUE '  DEBIT'.
           05  TL-DEBIT                PIC Z,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT MEMBER-IN
                OUTPUT MEMBER-OUT FEE-REGISTER
           PERFORM READ-MEMBER
           PERFORM UNTIL WS-EOF = 'Y'
               IF MB-BALANCE IS NUMERIC AND MB-YTD-FEES IS NUMERIC
                   PERFORM ASSESS-MEMBER
               ELSE
                   ADD 1 TO WS-BAD-COUNT
               END-IF
               PERFORM READ-MEMBER
           END-PERFORM
           CLOSE MEMBER-IN MEMBER-OUT FEE-REGISTER
           DISPLAY 'FEEASSES READ ' WS-READ-COUNT ' ASSESSED '
                   WS-ASSESSED-COUNT ' CLOSED ' WS-CLOSED-COUNT
                   ' BAD ' WS-BAD-COUNT
           DISPLAY 'FEEASSES UNKNOWN TIER ' WS-TIER-UNKNOWN
                   ' INTEREST OVERFLOW ' WS-INT-OVERFLOW
                   ' LIMIT ' WS-LIMIT-COUNT
           MOVE WS-TOTAL-FEES TO TL-FEES
           MOVE WS-TOTAL-CREDIT TO TL-CREDIT
           MOVE WS-TOTAL-DEBIT TO TL-DEBIT
           DISPLAY WS-TOTAL-LINE
           IF WS-TIER-UNKNOWN > 0 OR WS-INT-OVERFLOW > 0
              OR WS-LIMIT-COUNT > 0 OR WS-BAD-COUNT > 0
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
       ASSESS-MEMBER.
           COMPUTE WS-BALANCE = MB-BALANCE
           MOVE WS-BALANCE TO WS-OLD-BALANCE
           IF MB-ACTIVE
               MOVE 0 TO WS-FEE WS-INTEREST
               CALL 'FEECALC' USING WS-BALANCE MB-TIER
                                    WS-FEE WS-INTEREST
               MOVE RETURN-CODE TO WS-FEE-RC
               ADD 1 TO WS-ASSESSED-COUNT
               PERFORM CHECK-FEE-RC
               PERFORM APPLY-FEE
               PERFORM WRITE-REGISTER
           ELSE
               ADD 1 TO WS-CLOSED-COUNT
           END-IF
           PERFORM WRITE-MEMBER.
       CHECK-FEE-RC.
           EVALUATE WS-FEE-RC
               WHEN 4
                   ADD 1 TO WS-TIER-UNKNOWN
               WHEN 8
                   ADD 1 TO WS-INT-OVERFLOW
           END-EVALUATE.
       APPLY-FEE.
           COMPUTE WS-NEW-BALANCE = WS-BALANCE - WS-FEE + WS-INTEREST
           IF WS-NEW-BALANCE > 9999999.99
              OR WS-NEW-BALANCE < -9999999.99
               ADD 1 TO WS-LIMIT-COUNT
           ELSE
               MOVE WS-NEW-BALANCE TO WS-BALANCE
               ADD WS-FEE TO MB-YTD-FEES
               ADD WS-FEE TO WS-TOTAL-FEES
               IF WS-INTEREST < 0
                   SUBTRACT WS-INTEREST FROM WS-TOTAL-DEBIT
               ELSE
                   ADD WS-INTEREST TO WS-TOTAL-CREDIT
               END-IF
           END-IF.
       WRITE-REGISTER.
           MOVE MB-ID TO RG-MEMBER
           MOVE MB-TIER TO RG-TIER
           MOVE WS-OLD-BALANCE TO RG-OLD-BALANCE
           MOVE WS-FEE TO RG-FEE
           MOVE WS-INTEREST TO RG-INTEREST
           MOVE WS-BALANCE TO RG-NEW-BALANCE
           EVALUATE WS-FEE-RC
               WHEN 4
                   MOVE 'TIER?' TO RG-FLAG
               WHEN 8
                   MOVE 'INT OVFL' TO RG-FLAG
               WHEN OTHER
                   MOVE SPACES TO RG-FLAG
           END-EVALUATE
           WRITE FEE-REGISTER-REC FROM WS-REGISTER-LINE.
       WRITE-MEMBER.
           COMPUTE MB-BALANCE = WS-BALANCE
           WRITE MEMBER-OUT-REC FROM MEMBER-REC.
