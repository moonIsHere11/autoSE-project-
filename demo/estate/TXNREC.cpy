      *----------------------------------------------------------------
      * TXNREC   Member transaction record, 30 bytes, LINE SEQUENTIAL.
      *          Written by the branch systems (LVMC.TXN.DAILY), checked
      *          by TXNVALID, posted by TXNPOST, summarised by TXNSUMM.
      *----------------------------------------------------------------
       01  TXN-REC.
           05  TXN-MEMBER-ID           PIC X(6).
           05  TXN-CODE                PIC X.
               88  TXN-DEPOSIT         VALUE 'D'.
               88  TXN-WITHDRAWAL      VALUE 'W'.
               88  TXN-CHARGE          VALUE 'C'.
           05  TXN-AMOUNT              PIC 9(7)V99.
           05  TXN-BRANCH              PIC 9(3).
           05  TXN-REF                 PIC X(11).
