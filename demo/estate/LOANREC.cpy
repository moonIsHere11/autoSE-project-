      *----------------------------------------------------------------
      * LOANREC  Member loan record, 40 bytes, LINE SEQUENTIAL
      *          (LVMC.LOAN.MASTER, and LVMC.LOAN.AGED after LOANAGE).
      *          LN-RATE-CODE selects the monthly interest rate band;
      *          'H' marks a loan on a hardship repayment plan.
      *----------------------------------------------------------------
       01  LOAN-REC.
           05  LN-ID                   PIC X(8).
           05  LN-MEMBER-ID            PIC X(6).
           05  LN-PRINCIPAL            PIC 9(7)V99.
           05  LN-DAYS-LATE            PIC 9(3).
           05  LN-RATE-CODE            PIC X.
               88  LN-RATE-A           VALUE 'A'.
               88  LN-RATE-B           VALUE 'B'.
               88  LN-RATE-C           VALUE 'C'.
               88  LN-HARDSHIP         VALUE 'H'.
           05  LN-PRODUCT              PIC X(13).
