       IDENTIFICATION DIVISION.
       PROGRAM-ID. FEECALC.
       AUTHOR. LVMC BATCH TEAM.
      *----------------------------------------------------------------
      * Larkspur Valley Members' Cooperative - fee and interest rules.
      * Called subprogram: works out one member's monthly maintenance
      * fee and interest from the balance and membership tier.
      * Called by FEEASSES (to charge them) and STMTGEN (to show the
      * projection on the statement):
      *     CALL 'FEECALC' USING balance tier fee interest
      * RETURN-CODE 0 ok, 4 unknown tier (basic fee charged),
      * 8 interest too large for LK-INTEREST (left unchanged).
      *----------------------------------------------------------------
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-CALL-COUNT               PIC 9(7) VALUE 0.
       01  WS-FEE-WORK                 PIC S9(7)V99 VALUE 0.
       LINKAGE SECTION.
       01  LK-BALANCE                  PIC S9(7)V99.
       01  LK-TIER                     PIC X.
       01  LK-FEE                      PIC 9(3)V99.
       01  LK-INTEREST                 PIC S9(5)V99.
       PROCEDURE DIVISION USING LK-BALANCE LK-TIER LK-FEE LK-INTEREST.
       MAIN-PARA.
           MOVE 0 TO RETURN-CODE
           ADD 1 TO WS-CALL-COUNT
           PERFORM CALC-FEE
           PERFORM CALC-INTEREST
           GOBACK.
      *    Monthly maintenance fee by tier.  Gold: none.  Saver: 3.00
      *    when the balance is under 1,000.00.  Basic: 4.50 plus 0.25%
      *    of an overdrawn balance, at most 35.00.  Unknown tier: the
      *    basic 4.50 and RETURN-CODE 4.
       CALC-FEE.
           EVALUATE LK-TIER
               WHEN 'G'
                   MOVE 0 TO LK-FEE
               WHEN 'S'
                   IF LK-BALANCE < 1000.00
                       MOVE 3.00 TO LK-FEE
                   ELSE
                       MOVE 0 TO LK-FEE
                   END-IF
               WHEN 'B'
                   IF LK-BALANCE < 0
                       COMPUTE WS-FEE-WORK ROUNDED =
                               4.50 - LK-BALANCE * 0.0025
                   ELSE
                       MOVE 4.50 TO WS-FEE-WORK
                   END-IF
                   IF WS-FEE-WORK > 35.00
                       MOVE 35.00 TO LK-FEE
                   ELSE
                       MOVE WS-FEE-WORK TO LK-FEE
                   END-IF
               WHEN OTHER
                   MOVE 4.50 TO LK-FEE
                   MOVE 4 TO RETURN-CODE
           END-EVALUATE.
      *    Monthly interest: credit interest by tier on a positive
      *    balance, overdraft interest of 1.75% on a negative one.
       CALC-INTEREST.
           EVALUATE TRUE
               WHEN LK-BALANCE < 0
                   COMPUTE LK-INTEREST ROUNDED = LK-BALANCE * 0.0175
                       ON SIZE ERROR
                           MOVE 8 TO RETURN-CODE
                   END-COMPUTE
               WHEN LK-TIER = 'G'
                   COMPUTE LK-INTEREST ROUNDED = LK-BALANCE * 0.0042
               WHEN LK-TIER = 'S'
                   COMPUTE LK-INTEREST ROUNDED = LK-BALANCE * 0.0031
               WHEN OTHER
                   COMPUTE LK-INTEREST ROUNDED = LK-BALANCE * 0.001
           END-EVALUATE.
