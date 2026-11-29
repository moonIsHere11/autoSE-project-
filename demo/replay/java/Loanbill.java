package app;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

/**
 * LOANBILL: monthly interest and minimum payment per loan. Scaled longs and char[] fields keep
 * SET-RATE and ADD-TOTALS checkable by JBMC (CALC-INTEREST and CALC-MINIMUM divide).
 */
public class Loanbill {
    private static final int REC_LEN = 40;

    // FD LOAN-FILE (LOANREC)
    char[] lnId = new char[8];
    char[] lnMemberId = new char[6];
    long lnPrincipal;              // 9(7)V99, scale 2
    long lnDaysLate;               // 9(3)
    char[] lnRateCode = new char[1];
    char[] lnProduct = new char[13];
    // FD BILL-FILE
    char[] billRec = new char[72];

    // WORKING-STORAGE
    char[] wsEof = {'N'};
    char[] wsRateFlag = {'N'};
    long wsRateBp = 0;             // 9(3), basis points
    long wsInterest = 0;           // 9(6)V99, scale 2
    long wsMinDue = 0;             // 9(7)V99, scale 2
    long wsPayoff = 0;             // 9(8)V99, scale 2
    long wsReadCount = 0;          // 9(5)
    long wsBilledCount = 0;
    long wsBadCount = 0;
    long wsDefaultRateCount = 0;
    long wsTotalInterest = 0;      // 9(9)V99
    long wsTotalDue = 0;           // 9(9)V99
    char[] blLoanId = new char[8];
    char[] blMemberId = new char[6];
    String blPrincipal = "";       // Z,ZZZ,ZZ9.99
    String blInterest = "";        // ZZZ,ZZ9.99
    String blMinDue = "";          // Z,ZZZ,ZZ9.99
    char[] blNote = new char[18];
    String tlInterest = "";        // ZZZ,ZZZ,ZZ9.99
    String tlDue = "";             // ZZZ,ZZZ,ZZ9.99
    int returnCode;

    private List<char[]> inRecs;
    private int inPos;
    private boolean principalNumeric;
    private final StringBuilder billFile = new StringBuilder();
    private final StringBuilder out = new StringBuilder();

    public static void main(String[] args) throws IOException {
        Loanbill p = new Loanbill();
        p.mainPara();
        System.out.write(p.out.toString().getBytes(StandardCharsets.ISO_8859_1));
        System.out.flush();
        System.exit(p.returnCode);
    }

    void mainPara() throws IOException {
        inRecs = lsRead("LOANIN", REC_LEN);
        inPos = 0;
        readLoan();
        while (wsEof[0] != 'Y') {
            if (principalNumeric) {
                setRate();
                calcInterest();
                calcMinimum();
                addTotals();
                writeBill();
            } else {
                wsBadCount = (wsBadCount + 1) % 100000;
            }
            readLoan();
        }
        Files.write(Paths.get("BILLOUT"), billFile.toString().getBytes(StandardCharsets.ISO_8859_1));
        line("LOANBILL READ " + num(wsReadCount, 5) + " BILLED " + num(wsBilledCount, 5) + " BAD "
                + num(wsBadCount, 5) + " DEFAULT RATE " + num(wsDefaultRateCount, 5));
        tlInterest = edit(wsTotalInterest, 2, "ZZZ,ZZZ,ZZ9.99");
        tlDue = edit(wsTotalDue, 2, "ZZZ,ZZZ,ZZ9.99");
        line(pad("INTEREST", 10) + tlInterest + pad("  DUE", 10) + tlDue);
        if (wsBadCount > 0 || wsDefaultRateCount > 0) {
            returnCode = 4;
        } else {
            returnCode = 0;
        }
    }

    void readLoan() {
        if (inPos >= inRecs.size()) {
            wsEof[0] = 'Y';
            return;
        }
        char[] r = inRecs.get(inPos++);
        copy(r, 0, lnId);
        copy(r, 8, lnMemberId);
        principalNumeric = isDigits(r, 14, 9);
        if (principalNumeric) {
            lnPrincipal = digitsValue(r, 14, 9);
        }
        copy(r, 26, lnRateCode);
        copy(r, 27, lnProduct);
        wsReadCount = (wsReadCount + 1) % 100000;
    }

    void setRate() {
        wsRateFlag[0] = 'N';
        char rc = lnRateCode[0];
        if (rc == 'A') {
            wsRateBp = 54;
        } else if (rc == 'B') {
            wsRateBp = 79;
        } else if (rc == 'C') {
            wsRateBp = 113;
        } else if (rc == 'H') {
            wsRateBp = 0;
        } else {
            wsRateBp = 150;
            wsRateFlag[0] = 'Y';
        }
    }

    void calcInterest() {
        // principal (scale 2) x bp / 10000 is exact at scale 6; ROUNDED to scale 2 (non-negative)
        wsInterest = ((lnPrincipal * wsRateBp + 5000) / 10000) % 100000000L;
    }

    void calcMinimum() {
        wsPayoff = lnPrincipal + wsInterest;
        wsMinDue = (lnPrincipal * 2 + wsInterest * 100 + 50) / 100; // x 2 / 100 + interest, scale 4 -> 2
        if (wsMinDue < 2500) {
            wsMinDue = 2500;
        }
        if (wsMinDue > wsPayoff) {
            wsMinDue = wsPayoff % 1000000000L;                     // MOVE 9(8)V99 -> 9(7)V99
        }
    }

    void addTotals() {
        wsBilledCount = (wsBilledCount + 1) % 100000;
        wsTotalInterest = (wsTotalInterest + wsInterest) % 100000000000L;
        wsTotalDue = (wsTotalDue + wsMinDue) % 100000000000L;
        if (wsRateFlag[0] == 'Y') {
            wsDefaultRateCount = (wsDefaultRateCount + 1) % 100000;
        }
    }

    void writeBill() {
        copy(lnId, 0, blLoanId);
        copy(lnMemberId, 0, blMemberId);
        blPrincipal = edit(lnPrincipal, 2, "Z,ZZZ,ZZ9.99");
        blInterest = edit(wsInterest, 2, "ZZZ,ZZ9.99");
        blMinDue = edit(wsMinDue, 2, "Z,ZZZ,ZZ9.99");
        if (wsPayoff == 0) {
            moveX(blNote, "NOTHING DUE");
        } else if (wsMinDue == wsPayoff) {
            moveX(blNote, "FINAL PAYMENT");
        } else if (wsRateFlag[0] == 'Y') {
            moveX(blNote, "CHECK RATE CODE");
        } else {
            moveX(blNote, "");
        }
        writeLine(billFile, new String(blLoanId) + " " + new String(blMemberId) + " " + blPrincipal + " "
                + blInterest + " " + blMinDue + " " + new String(blNote));
    }

    // ---------------------------------------------------------------- runtime helpers

    /**
     * GnuCOBOL 3.2 LINE SEQUENTIAL READ: bytes up to '\n' fill the record (short lines are space
     * padded); a full record reads one more byte: '\n' is consumed, anything else (or end of file)
     * steps back one byte, so overlong lines split and a full last line without '\n' yields one
     * extra record holding its last byte.
     */
    static List<char[]> lsRead(String name, int recLen) throws IOException {
        byte[] data = Files.readAllBytes(Paths.get(name));
        List<char[]> recs = new ArrayList<>();
        int n = data.length;
        int pos = 0;
        while (pos < n) {
            int start = pos;
            while (pos < n && data[pos] != '\n' && pos - start < recLen) {
                pos++;
            }
            int len = pos - start;
            if (len < recLen) {
                if (pos < n) {
                    pos++;
                }
            } else if (pos < n && data[pos] == '\n') {
                pos++;
            } else if (pos >= n) {
                pos = n - 1;
            }
            char[] rec = new char[recLen];
            for (int i = 0; i < recLen; i++) {
                rec[i] = i < len ? (char) (data[start + i] & 0xFF) : ' ';
            }
            recs.add(rec);
        }
        return recs;
    }

    static void copy(char[] src, int off, char[] dst) {
        for (int i = 0; i < dst.length; i++) {
            dst[i] = src[off + i];
        }
    }

    static boolean isDigits(char[] r, int off, int len) {
        for (int i = off; i < off + len; i++) {
            if (r[i] < '0' || r[i] > '9') {
                return false;
            }
        }
        return true;
    }

    static long digitsValue(char[] r, int off, int len) {
        long v = 0;
        for (int i = off; i < off + len; i++) {
            v = v * 10 + (r[i] - '0');
        }
        return v;
    }

    static void moveX(char[] dst, String s) {
        for (int i = 0; i < dst.length; i++) {
            dst[i] = i < s.length() ? s.charAt(i) : ' ';
        }
    }

    static String pad(String s, int n) {
        StringBuilder b = new StringBuilder(s);
        while (b.length() < n) {
            b.append(' ');
        }
        return b.substring(0, n);
    }

    static String num(long v, int digits) {
        StringBuilder s = new StringBuilder(Long.toString(v < 0 ? -v : v));
        while (s.length() < digits) {
            s.insert(0, '0');
        }
        return s.substring(s.length() - digits);
    }

    /**
     * Numeric editing for pictures made of Z, 9, ',', '.', a floating '-' string (the first '-'
     * holds only the sign) and an optional trailing '-'. The value is held at {@code scale}.
     */
    static String edit(long v, int scale, String pic) {
        boolean neg = v < 0;
        long a = neg ? -v : v;
        boolean trailingSign = pic.length() > 1 && pic.endsWith("-") && pic.charAt(pic.length() - 2) != '-';
        String body = trailingSign ? pic.substring(0, pic.length() - 1) : pic;
        int dot = body.indexOf('.');
        String ip = dot < 0 ? body : body.substring(0, dot);
        String fp = dot < 0 ? "" : body.substring(dot + 1);
        boolean floating = ip.startsWith("-");
        int intSlots = 0;
        for (int i = 0; i < ip.length(); i++) {
            char c = ip.charAt(i);
            if (c == 'Z' || c == '9' || c == '-') {
                intSlots++;
            }
        }
        if (floating) {
            intSlots--;
        }
        String ds = num(a, intSlots + fp.length());
        StringBuilder sb = new StringBuilder();
        int d = 0;
        boolean started = false;
        boolean firstMinus = floating;
        for (int i = 0; i < ip.length(); i++) {
            char c = ip.charAt(i);
            if (c == '-' && firstMinus) {
                sb.append(' ');
                firstMinus = false;
            } else if (c == 'Z' || c == '-') {
                char dc = ds.charAt(d++);
                if (!started && dc == '0') {
                    sb.append(' ');
                } else {
                    started = true;
                    sb.append(dc);
                }
            } else if (c == '9') {
                started = true;
                sb.append(ds.charAt(d++));
            } else if (c == ',') {
                sb.append(started ? ',' : ' ');
            } else {
                sb.append(c);
            }
        }
        if (floating && neg) {
            int k = 0;
            while (k < sb.length() && sb.charAt(k) == ' ') {
                k++;
            }
            sb.setCharAt(k - 1, '-');
        }
        if (dot >= 0) {
            sb.append('.').append(ds.substring(intSlots));
        }
        if (trailingSign) {
            sb.append(neg ? '-' : ' ');
        }
        return sb.toString();
    }

    private void line(String s) {
        out.append(s).append('\n');
    }

    /** LINE SEQUENTIAL WRITE: trailing spaces are removed and a newline appended. */
    static void writeLine(StringBuilder file, String rec) {
        int end = rec.length();
        while (end > 0 && rec.charAt(end - 1) == ' ') {
            end--;
        }
        file.append(rec, 0, end).append('\n');
    }
}
