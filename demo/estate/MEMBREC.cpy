      *----------------------------------------------------------------
      * MEMBREC  Member account master record, 40 bytes, LINE
      *          SEQUENTIAL, in member-id order (LVMC.MEMBER.MASTER and
      *          its POSTED / CYCLED generations).
      *          MB-BALANCE is signed: an overdrawn account is negative.
      *----------------------------------------------------------------
       01  MEMBER-REC.
           05  MB-ID                   PIC X(6).
           05  MB-TIER                 PIC X.
               88  MB-GOLD             VALUE 'G'.
               88  MB-SAVER            VALUE 'S'.
               88  MB-BASIC            VALUE 'B'.
           05  MB-BALANCE              PIC S9(7)V99.
           05  MB-YTD-FEES             PIC 9(5)V99.
           05  MB-STATUS               PIC X.
               88  MB-ACTIVE           VALUE 'A'.
               88  MB-CLOSED           VALUE 'C'.
           05  MB-NAME                 PIC X(16).
