package app;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

/**
 * LOANAGE: loan aging and late penalties. Numerics are scaled longs, alphanumerics char[], so the
 * I/O-free paragraphs without division (CLASSIFY-AGE, SET-PENALTY-RATE, POST-PENALTY) can be checked by JBMC.
 */
public class Loanage {
    private static final int REC_LEN = 40;

    // FD LOAN-IN-FILE (LOANREC)
    char[] lnId = new char[8];
    char[] lnMemberId = new char[6];
    long lnPrincipal;              // 9(7)V99, scale 2
    long lnDaysLate;               // 9(3)
    char[] lnRateCode = new char[1];
    char[] lnProduct = new char[13];
    // FD LOAN-OUT-FILE
    char[] loanOutRec = new char[40];

    // WORKING-STORAGE
    char[] wsEof = {'N'};
    long wsBucket = 0;             // 9
    long wsPenaltyBp = 0;          // 9(3), basis points
    long wsFlatFee = 0;            // 9(3)V99, scale 2
    long wsPenalty = 0;            // 9(7)V99, scale 2
    long wsReadCount = 0;          // 9(5)
    long wsBadCount = 0;
    long wsOverflowCount = 0;
    long wsCntCurrent = 0;
    long wsCnt30 = 0;
    long wsCnt60 = 0;
    long wsCnt90 = 0;
    long wsCntOver90 = 0;
    long wsTotalPenalty = 0;       // 9(9)V99, scale 2
    char[] blLabel = new char[16];
    String blCount = "      ";     // ZZ,ZZ9
    String tlPenalty = "";         // ZZZ,ZZZ,ZZ9.99
    int returnCode;

    private List<char[]> inRecs;
    private int inPos;
    private char[] rawRec = new char[REC_LEN];
    private boolean principalNumeric;
    private boolean daysNumeric;
    private final StringBuilder outFile = new StringBuilder();
    private final StringBuilder out = new StringBuilder();

    public static void main(String[] args) throws IOException {
        Loanage p = new Loanage();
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
            if (principalNumeric && daysNumeric) {
                classifyAge();
                setPenaltyRate();
                calcPenalty();
                postPenalty();
                writeLine(outFile, encodeLoan());
            } else {
                wsBadCount = (wsBadCount + 1) % 100000;
            }
            readLoan();
        }
        Files.write(Paths.get("LOANOUT"), outFile.toString().getBytes(StandardCharsets.ISO_8859_1));
        printSummary();
        if (wsOverflowCount > 0) {
            returnCode = 8;
        } else if (wsBadCount > 0) {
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
        rawRec = inRecs.get(inPos++);
        copy(rawRec, 0, lnId);
        copy(rawRec, 8, lnMemberId);
        principalNumeric = isDigits(rawRec, 14, 9);
        daysNumeric = isDigits(rawRec, 23, 3);
        if (principalNumeric) {
            lnPrincipal = digitsValue(rawRec, 14, 9);
        }
        if (daysNumeric) {
            lnDaysLate = digitsValue(rawRec, 23, 3);
        }
        copy(rawRec, 26, lnRateCode);
        copy(rawRec, 27, lnProduct);
        wsReadCount = (wsReadCount + 1) % 100000;
    }

    void classifyAge() {
        if (lnDaysLate == 0) {
            wsBucket = 0;
        } else if (lnDaysLate <= 30) {
            wsBucket = 1;
        } else if (lnDaysLate <= 60) {
            wsBucket = 2;
        } else if (lnDaysLate <= 90) {
            wsBucket = 3;
        } else {
            wsBucket = 4;
        }
    }

    void setPenaltyRate() {
        if (wsBucket == 0) {
            wsPenaltyBp = 0;
            wsFlatFee = 0;
        } else if (wsBucket == 1) {
            wsPenaltyBp = 50;
            wsFlatFee = 0;
        } else if (wsBucket == 2) {
            wsPenaltyBp = 125;
            wsFlatFee = 0;
        } else if (wsBucket == 3) {
            wsPenaltyBp = 200;
            wsFlatFee = 1500;
        } else {
            wsPenaltyBp = 300;
            wsFlatFee = 2500;
        }
    }

    void calcPenalty() {
        // principal (scale 2) x bp / 10000 is exact at scale 6; + flat fee; ROUNDED to scale 2
        // (half away from zero; every term is non-negative)
        wsPenalty = (lnPrincipal * wsPenaltyBp + wsFlatFee * 10000 + 5000) / 10000;
        if (lnRateCode[0] == 'H') {
            wsPenalty = (wsPenalty * 5 + 5) / 10;                  // / 2, scale 3 -> 2, ROUNDED
        }
        if (wsPenalty > 75000) {
            wsPenalty = 75000;
        }
    }

    void postPenalty() {
        long sum = lnPrincipal + wsPenalty;
        if (sum > 999999999L) {
            wsOverflowCount = (wsOverflowCount + 1) % 100000;     // ON SIZE ERROR: principal unchanged
        } else {
            lnPrincipal = sum;
            wsTotalPenalty = (wsTotalPenalty + wsPenalty) % 100000000000L;
        }
        if (wsBucket == 0) {
            wsCntCurrent = (wsCntCurrent + 1) % 100000;
        } else if (wsBucket == 1) {
            wsCnt30 = (wsCnt30 + 1) % 100000;
        } else if (wsBucket == 2) {
            wsCnt60 = (wsCnt60 + 1) % 100000;
        } else if (wsBucket == 3) {
            wsCnt90 = (wsCnt90 + 1) % 100000;
        } else {
            wsCntOver90 = (wsCntOver90 + 1) % 100000;
        }
    }

    void printSummary() {
        line("LOANAGE READ " + num(wsReadCount, 5) + " BAD " + num(wsBadCount, 5) + " OVERFLOW "
                + num(wsOverflowCount, 5));
        bucketLine("CURRENT", wsCntCurrent);
        bucketLine("1-30 DAYS", wsCnt30);
        bucketLine("31-60 DAYS", wsCnt60);
        bucketLine("61-90 DAYS", wsCnt90);
        bucketLine("OVER 90 DAYS", wsCntOver90);
        tlPenalty = edit(wsTotalPenalty, 2, "ZZZ,ZZZ,ZZ9.99");
        line(pad("TOTAL PENALTY", 16) + tlPenalty);
    }

    private void bucketLine(String label, long count) {
        moveX(blLabel, label);
        blCount = edit(count, 0, "ZZ,ZZ9");
        line(new String(blLabel) + blCount);
    }

    private String encodeLoan() {
        return new String(lnId) + new String(lnMemberId) + num(lnPrincipal, 9) + num(lnDaysLate, 3)
                + new String(lnRateCode) + new String(lnProduct);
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
