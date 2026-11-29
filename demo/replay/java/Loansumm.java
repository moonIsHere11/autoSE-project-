package app;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

/**
 * LOANSUMM: loan portfolio summary. ACCUMULATE is additions and comparisons only (JBMC-checkable);
 * COMPUTE-RATIOS divides, so it is left to differential testing.
 */
public class Loansumm {
    private static final int REC_LEN = 40;

    // FD LOAN-FILE (LOANREC)
    char[] lnId = new char[8];
    char[] lnMemberId = new char[6];
    long lnPrincipal;              // 9(7)V99, scale 2
    long lnDaysLate;               // 9(3)
    char[] lnRateCode = new char[1];
    char[] lnProduct = new char[13];
    // FD REPORT-FILE
    char[] reportRec = new char[48];

    // WORKING-STORAGE
    char[] wsEof = {'N'};
    long wsReadCount = 0;          // 9(5)
    long wsBadCount = 0;
    long wsLoanCount = 0;
    long wsDelinqCount = 0;
    long wsUnknownBand = 0;
    long wsTotalPrincipal = 0;     // 9(9)V99, scale 2
    long wsBandA = 0;
    long wsBandB = 0;
    long wsBandC = 0;
    long wsBandH = 0;
    long wsDelinqPrincipal = 0;
    long wsLargest = 0;            // 9(7)V99
    char[] wsLargestId = {' ', ' ', ' ', ' ', ' ', ' ', ' ', ' '};
    long wsDelinqPct = 0;          // 9(3)V99
    long wsAvgPrincipal = 0;       // 9(7)V99
    char[] alLabel = new char[20];
    String alAmount = "";          // ZZZ,ZZZ,ZZ9.99
    String plPct = "";             // ZZ9.99
    char[] llId = new char[8];
    String llAmount = "";          // Z,ZZZ,ZZ9.99
    int returnCode;

    private static final long MOD11 = 100000000000L;
    private List<char[]> inRecs;
    private int inPos;
    private boolean fieldsNumeric;
    private final StringBuilder reportFile = new StringBuilder();
    private final StringBuilder out = new StringBuilder();

    public static void main(String[] args) throws IOException {
        Loansumm p = new Loansumm();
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
            if (fieldsNumeric) {
                accumulate();
            } else {
                wsBadCount = (wsBadCount + 1) % 100000;
            }
            readLoan();
        }
        computeRatios();
        writeReport();
        Files.write(Paths.get("PORTRPT"), reportFile.toString().getBytes(StandardCharsets.ISO_8859_1));
        line("LOANSUMM READ " + num(wsReadCount, 5) + " LOANS " + num(wsLoanCount, 5) + " DELINQUENT "
                + num(wsDelinqCount, 5) + " BAD " + num(wsBadCount, 5));
        returnCode = wsBadCount > 0 ? 4 : 0;
    }

    void readLoan() {
        if (inPos >= inRecs.size()) {
            wsEof[0] = 'Y';
            return;
        }
        char[] r = inRecs.get(inPos++);
        copy(r, 0, lnId);
        copy(r, 8, lnMemberId);
        fieldsNumeric = isDigits(r, 14, 9) && isDigits(r, 23, 3);
        if (fieldsNumeric) {
            lnPrincipal = digitsValue(r, 14, 9);
            lnDaysLate = digitsValue(r, 23, 3);
        }
        copy(r, 26, lnRateCode);
        copy(r, 27, lnProduct);
        wsReadCount = (wsReadCount + 1) % 100000;
    }

    void accumulate() {
        wsLoanCount = (wsLoanCount + 1) % 100000;
        wsTotalPrincipal = (wsTotalPrincipal + lnPrincipal) % MOD11;
        char rc = lnRateCode[0];
        if (rc == 'A') {
            wsBandA = (wsBandA + lnPrincipal) % MOD11;
        } else if (rc == 'B') {
            wsBandB = (wsBandB + lnPrincipal) % MOD11;
        } else if (rc == 'C') {
            wsBandC = (wsBandC + lnPrincipal) % MOD11;
        } else if (rc == 'H') {
            wsBandH = (wsBandH + lnPrincipal) % MOD11;
        } else {
            wsUnknownBand = (wsUnknownBand + 1) % 100000;
        }
        if (lnDaysLate > 30) {
            wsDelinqCount = (wsDelinqCount + 1) % 100000;
            wsDelinqPrincipal = (wsDelinqPrincipal + lnPrincipal) % MOD11;
        }
        if (lnPrincipal > wsLargest) {
            wsLargest = lnPrincipal;
            copy(lnId, 0, wsLargestId);
        }
    }

    void computeRatios() {
        if (wsTotalPrincipal == 0) {
            wsDelinqPct = 0;
        } else {
            // exact quotient (delinquent x 100 / total) rounded half away from zero to scale 2
            long n = wsDelinqPrincipal * 100 * 100;
            long q = n / wsTotalPrincipal;
            long r = n % wsTotalPrincipal;
            if (2 * r >= wsTotalPrincipal) {
                q++;
            }
            wsDelinqPct = q % 100000;
        }
        if (wsLoanCount == 0) {
            wsAvgPrincipal = 0;
        } else {
            long q = wsTotalPrincipal / wsLoanCount;
            long r = wsTotalPrincipal % wsLoanCount;
            if (2 * r >= wsLoanCount) {
                q++;
            }
            wsAvgPrincipal = q % 1000000000L;
        }
    }

    void writeReport() {
        amountLine("BAND A", wsBandA);
        amountLine("BAND B", wsBandB);
        amountLine("BAND C", wsBandC);
        amountLine("HARDSHIP PLANS", wsBandH);
        amountLine("TOTAL BOOK", wsTotalPrincipal);
        amountLine("AVERAGE LOAN", wsAvgPrincipal);
        plPct = edit(wsDelinqPct, 2, "ZZ9.99");
        writeLine(reportFile, pad("DELINQUENT SHARE", 20) + plPct + " %");
        copy(wsLargestId, 0, llId);
        llAmount = edit(wsLargest, 2, "Z,ZZZ,ZZ9.99");
        writeLine(reportFile, pad("LARGEST LOAN", 14) + new String(llId) + " " + llAmount);
    }

    private void amountLine(String label, long amount) {
        moveX(alLabel, label);
        alAmount = edit(amount, 2, "ZZZ,ZZZ,ZZ9.99");
        writeLine(reportFile, new String(alLabel) + alAmount);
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
