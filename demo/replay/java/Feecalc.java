package app;

/**
 * FEECALC: called subprogram computing one member's monthly fee and interest.
 *
 * <p>CALL convention: {@link #call(byte[]...)} receives the exact COBOL storage of each USING item
 * (LK-BALANCE S9(7)V99, LK-TIER X, LK-FEE 9(3)V99, LK-INTEREST S9(5)V99, all USAGE DISPLAY:
 * zoned decimal, negative sign overpunched in the last byte as 0x70 + digit). It decodes them into
 * the LINKAGE fields, runs the procedure on one persistent instance (WORKING-STORAGE survives
 * between calls), writes the items back and returns RETURN-CODE.
 */
public class Feecalc {
    // LINKAGE SECTION
    long lkBalance;                // S9(7)V99, scale 2
    char[] lkTier = new char[1];   // X
    long lkFee;                    // 9(3)V99, scale 2
    long lkInterest;               // S9(5)V99, scale 2

    // WORKING-STORAGE (persists across calls)
    long wsCallCount = 0;          // 9(7)
    long wsFeeWork = 0;            // S9(7)V99, scale 2
    int returnCode;

    private static final Feecalc INSTANCE = new Feecalc();

    public static int call(byte[]... args) {
        Feecalc p = INSTANCE;
        p.lkBalance = decodeZoned(args[0], true);
        p.lkTier[0] = (char) (args[1][0] & 0xFF);
        p.lkFee = decodeZoned(args[2], false);
        p.lkInterest = decodeZoned(args[3], true);
        p.mainPara();
        encodeZoned(p.lkBalance, args[0], true);
        args[1][0] = (byte) p.lkTier[0];
        encodeZoned(p.lkFee, args[2], false);
        encodeZoned(p.lkInterest, args[3], true);
        return p.returnCode;
    }

    void mainPara() {
        returnCode = 0;
        wsCallCount = (wsCallCount + 1) % 10000000L;
        calcFee();
        calcInterest();
    }

    void calcFee() {
        char t = lkTier[0];
        if (t == 'G') {
            lkFee = 0;
        } else if (t == 'S') {
            if (lkBalance < 100000) {
                lkFee = 300;
            } else {
                lkFee = 0;
            }
        } else if (t == 'B') {
            if (lkBalance < 0) {
                // 4.50 - balance x 0.0025: scale 6, ROUNDED to scale 2
                wsFeeWork = roundScale(4500000L - lkBalance * 25, 10000) % 1000000000L;
            } else {
                wsFeeWork = 450;
            }
            if (wsFeeWork > 3500) {
                lkFee = 3500;
            } else {
                lkFee = (wsFeeWork < 0 ? -wsFeeWork : wsFeeWork) % 100000;
            }
        } else {
            lkFee = 450;
            returnCode = 4;
        }
    }

    void calcInterest() {
        if (lkBalance < 0) {
            long r = roundScale(lkBalance * 175, 10000);              // x 0.0175, scale 6 -> 2
            if (r > 9999999L || r < -9999999L) {
                returnCode = 8;                                         // ON SIZE ERROR: unchanged
            } else {
                lkInterest = r;
            }
        } else if (lkTier[0] == 'G') {
            lkInterest = roundScale(lkBalance * 42, 10000) % 10000000L; // x 0.0042
        } else if (lkTier[0] == 'S') {
            lkInterest = roundScale(lkBalance * 31, 10000) % 10000000L; // x 0.0031
        } else {
            lkInterest = roundScale(lkBalance, 1000) % 10000000L;       // x 0.001, scale 5 -> 2
        }
    }

    /** v / d rounded half away from zero (COBOL ROUNDED). */
    static long roundScale(long v, long d) {
        long q = v / d;
        long r = v % d;
        if ((r < 0 ? -r : r) * 2 >= d) {
            q += v < 0 ? -1 : 1;
        }
        return q;
    }

    static long decodeZoned(byte[] b, boolean signed) {
        long v = 0;
        boolean neg = false;
        for (int i = 0; i < b.length; i++) {
            int c = b[i] & 0xFF;
            if (signed && i == b.length - 1 && c >= 0x70 && c <= 0x79) {
                neg = true;
                c -= 0x40;
            }
            v = v * 10 + ((c - '0') & 0x0F);
        }
        return neg ? -v : v;
    }

    static void encodeZoned(long v, byte[] b, boolean signed) {
        long a = v < 0 ? -v : v;
        for (int i = b.length - 1; i >= 0; i--) {
            b[i] = (byte) ('0' + (a % 10));
            a /= 10;
        }
        if (signed && v < 0) {
            b[b.length - 1] = (byte) (b[b.length - 1] + 0x40);
        }
    }
}
