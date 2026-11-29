package corpus;

import cobolrt.CobolDecimal;
import cobolrt.Codec;
import cobolrt.Pic;
import cobolrt.Usage;

/**
 * Hand translation of the subprogram FEECALC, following the CALL convention (docs/INTERFACE.md
 * section 8): {@code call(byte[]... args)} receives the exact COBOL storage of the USING items,
 * decodes the LINKAGE items, runs the procedure, writes the items it may modify back into the same
 * arrays and returns RETURN-CODE. WORKING-STORAGE and RETURN-CODE live in one instance that persists
 * across calls, like the COBOL program's storage.
 */
public class Feecalc {
    private static Feecalc instance;

    long wsCalls = 0;           // 9(5) VALUE 0
    long lAmount;               // LINKAGE S9(7)V99, scale 2
    char[] lTier = {' '};       // LINKAGE X
    long lFee;                  // LINKAGE S9(5)V99, scale 2
    int returnCode;             // per program, persistent across calls (GnuCOBOL)

    private static Pic amountPic() {
        return new Pic(9, 2, true, Usage.DISPLAY);
    }

    private static Pic feePic() {
        return new Pic(7, 2, true, Usage.DISPLAY);
    }

    public static int call(byte[]... args) {
        if (instance == null) {
            instance = new Feecalc();
        }
        Feecalc p = instance;
        p.lAmount = decode(args[0], amountPic());
        p.lTier[0] = (char) (args[1][0] & 0xFF);
        p.lFee = decode(args[2], feePic());
        p.mainPara();
        // L-AMOUNT and L-TIER are never modified: their bytes are left as they are.
        byte[] fee = Codec.encode(p.lFee, feePic());
        System.arraycopy(fee, 0, args[2], 0, fee.length);
        return p.returnCode;
    }

    void mainPara() {
        wsCalls = (wsCalls + 1) % 100000;
        computeFee();
        adjustFee();
        // GOBACK
    }

    void computeFee() {
        if (lTier[0] == 'P') {
            lFee = roundScale3(lAmount * 15) % 10000000L;   // * 0.015, ROUNDED, S9(5)V99
        } else if (lTier[0] == 'S') {
            lFee = roundScale3(lAmount * 25) % 10000000L;   // * 0.025, ROUNDED
        } else {
            lFee = 0;
            returnCode = 4;
        }
    }

    void adjustFee() {
        if (lTier[0] == 'S') {
            lFee = (lFee + 150) % 10000000L;                // ADD 1.50: high-order truncation
        }
        if (lFee > 99999) {
            lFee = 99999;
        }
    }

    /** Scale-5 value to scale 2, rounded half away from zero. */
    static long roundScale3(long v) {
        long q = v / 1000;
        long r = v % 1000;
        if (r >= 500) {
            q = q + 1;
        } else if (r <= -500) {
            q = q - 1;
        }
        return q;
    }

    private static long decode(byte[] data, Pic pic) {
        CobolDecimal d = new CobolDecimal(pic);
        Codec.decode(data, d);
        return d.unscaled();
    }
}
