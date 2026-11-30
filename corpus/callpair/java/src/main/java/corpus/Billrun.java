package corpus;

import cobolrt.Accept;
import cobolrt.CobolDecimal;
import cobolrt.Codec;
import cobolrt.Display;
import cobolrt.Pic;
import cobolrt.PicX;
import cobolrt.Usage;

/**
 * Hand translation of BILLRUN, the caller of FEECALC. The CALL follows the convention of
 * docs/INTERFACE.md section 8: each USING item is encoded to its exact COBOL storage, passed to
 * {@link Feecalc#call}, BY REFERENCE items are decoded back afterwards (BY CONTENT ones are not),
 * and RETURN-CODE becomes the value the callee returns.
 */
public class Billrun {
    char[] wsTier = {' '};      // X VALUE SPACE
    long wsAmount = 0;          // S9(7)V99, scale 2
    long wsFee = 0;             // S9(5)V99, scale 2
    long wsCount = 0;           // 9(4)
    long wsErrors = 0;          // 9(4)
    long wsTotalFee = 0;        // S9(7)V99, scale 2
    int returnCode;

    private Accept in;

    public static void main(String[] args) {
        Billrun p = new Billrun();
        p.in = new Accept(System.in);
        p.mainPara();
        System.out.flush();
        System.exit(p.returnCode);
    }

    void mainPara() {
        readBill();
        while (wsTier[0] != ' ') {
            priceBill();
            accumulate();
            showBill();
            readBill();
        }
        showTotals();
    }

    void readBill() {
        PicX t = new PicX(1);
        in.into(t);
        wsTier[0] = (char) (t.bytes()[0] & 0xFF);
        if (wsTier[0] != ' ') {
            CobolDecimal a = new CobolDecimal(amountPic());
            in.into(a);
            wsAmount = a.unscaled();
        }
    }

    void priceBill() {
        wsFee = 0;
        byte[] amount = Codec.encode(wsAmount, amountPic());   // BY CONTENT
        byte[] tier = {(byte) wsTier[0]};                    // BY CONTENT
        byte[] fee = Codec.encode(wsFee, feePic());           // BY REFERENCE
        returnCode = Feecalc.call(amount, tier, fee);
        CobolDecimal f = new CobolDecimal(feePic());
        Codec.decode(fee, f);
        wsFee = f.unscaled();
    }

    void accumulate() {
        wsCount = (wsCount + 1) % 10000;
        wsTotalFee = (wsTotalFee + wsFee) % 1000000000L;
        if (returnCode != 0) {
            wsErrors = (wsErrors + 1) % 10000;
        }
    }

    void showBill() {
        Display.print(System.out, "BILL ", Display.numeric(wsCount, new Pic(4, 0, false, Usage.DISPLAY)), " ",
                new byte[] {(byte) wsTier[0]}, " ", Display.numeric(wsAmount, amountPic()),
                " FEE ", Display.numeric(wsFee, feePic()),
                " RC ", Display.numeric(returnCode, new Pic(9, 0, true, Usage.COMP)));
    }

    void showTotals() {
        Pic count = new Pic(4, 0, false, Usage.DISPLAY);
        Display.print(System.out, "COUNT ", Display.numeric(wsCount, count), " ERRORS ",
                Display.numeric(wsErrors, count), " TOTAL ", Display.numeric(wsTotalFee, amountPic()));
    }

    private static Pic amountPic() {
        return new Pic(9, 2, true, Usage.DISPLAY);
    }

    private static Pic feePic() {
        return new Pic(7, 2, true, Usage.DISPLAY);
    }
}
