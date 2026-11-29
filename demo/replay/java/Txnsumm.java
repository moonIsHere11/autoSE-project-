package app;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

/**
 * TXNSUMM: daily transaction summary. ACCUMULATE and COMPUTE-NET are additions/comparisons on
 * scaled longs (JBMC-checkable); ESTIMATE-COST and COMPUTE-AVERAGE divide.
 */
public class Txnsumm {
    private static final int REC_LEN = 30;
    private static final long MOD11 = 100000000000L;

    // FD TXN-FILE (TXNREC)
    char[] txnMemberId = new char[6];
    char[] txnCode = new char[1];
    long txnAmount;                // 9(7)V99, scale 2
    long txnBranch;                // 9(3)
    char[] txnRef = new char[11];
    // FD SUMMARY-FILE
    char[] summaryRec = new char[50];

    // WORKING-STORAGE
    char[] wsEof = {'N'};
    long wsReadCount = 0;          // 9(5)
    long wsBadCount = 0;
    long wsDepCount = 0;
    long wsWdlCount = 0;
    long wsChgCount = 0;
    long wsOtherCount = 0;
    long wsDepTotal = 0;           // 9(9)V99, scale 2
    long wsWdlTotal = 0;
    long wsChgTotal = 0;
    long wsNetFlow = 0;            // S9(10)V99, scale 2
    long wsCostBp = 20;            // 9(3) VALUE 20, basis points
    long wsNetworkCost = 0;        // 9(7)V99
    long wsAvgDeposit = 0;         // 9(7)V99
    long wsMaxAmount = 0;          // 9(7)V99
    char[] wsMaxMember = {' ', ' ', ' ', ' ', ' ', ' '};
    char[] tyLabel = new char[12];
    String tyCount = "";           // ZZ,ZZ9
    String tyAmount = "";          // ZZZ,ZZZ,ZZ9.99
    char[] amLabel = new char[20];
    String amAmount = "";          // ---,---,---,--9.99
    char[] mxMember = new char[6];
    String mxAmount = "";          // Z,ZZZ,ZZ9.99
    int returnCode;

    private List<char[]> inRecs;
    private int inPos;
    private boolean amountNumeric;
    private final StringBuilder summaryFile = new StringBuilder();
    private final StringBuilder out = new StringBuilder();

    public static void main(String[] args) throws IOException {
        Txnsumm p = new Txnsumm();
        p.mainPara();
        System.out.write(p.out.toString().getBytes(StandardCharsets.ISO_8859_1));
        System.out.flush();
        System.exit(p.returnCode);
    }

    void mainPara() throws IOException {
        inRecs = lsRead("TXNGOOD", REC_LEN);
        inPos = 0;
        readTxn();
        while (wsEof[0] != 'Y') {
            if (amountNumeric) {
                accumulate();
            } else {
                wsBadCount = (wsBadCount + 1) % 100000;
            }
            readTxn();
        }
        computeNet();
        estimateCost();
        computeAverage();
        writeSummary();
        Files.write(Paths.get("SUMMRPT"), summaryFile.toString().getBytes(StandardCharsets.ISO_8859_1));
        line("TXNSUMM READ " + num(wsReadCount, 5) + " BAD " + num(wsBadCount, 5) + " OTHER " + num(wsOtherCount, 5));
        returnCode = wsBadCount > 0 ? 4 : 0;
    }

    void readTxn() {
        if (inPos >= inRecs.size()) {
            wsEof[0] = 'Y';
            return;
        }
        char[] r = inRecs.get(inPos++);
        copy(r, 0, txnMemberId);
        copy(r, 6, txnCode);
        copy(r, 19, txnRef);
        amountNumeric = isDigits(r, 7, 9);
        if (amountNumeric) {
            txnAmount = digitsValue(r, 7, 9);
        }
        wsReadCount = (wsReadCount + 1) % 100000;
    }

    void accumulate() {
        char c = txnCode[0];
        if (c == 'D') {
            wsDepCount = (wsDepCount + 1) % 100000;
            wsDepTotal = (wsDepTotal + txnAmount) % MOD11;
        } else if (c == 'W') {
            wsWdlCount = (wsWdlCount + 1) % 100000;
            wsWdlTotal = (wsWdlTotal + txnAmount) % MOD11;
        } else if (c == 'C') {
            wsChgCount = (wsChgCount + 1) % 100000;
            wsChgTotal = (wsChgTotal + txnAmount) % MOD11;
        } else {
            wsOtherCount = (wsOtherCount + 1) % 100000;
        }
        if (txnAmount > wsMaxAmount) {
            wsMaxAmount = txnAmount;
            copy(txnMemberId, 0, wsMaxMember);
        }
    }

    void computeNet() {
        wsNetFlow = wsDepTotal - wsWdlTotal - wsChgTotal;
    }

    void estimateCost() {
        // x bp / 10000 is exact at scale 6; ROUNDED to scale 2 (non-negative)
        wsNetworkCost = ((wsWdlTotal * wsCostBp + 5000) / 10000) % 1000000000L;
    }

    void computeAverage() {
        if (wsDepCount == 0) {
            wsAvgDeposit = 0;
        } else {
            long q = wsDepTotal / wsDepCount;
            long r = wsDepTotal % wsDepCount;
            if (2 * r >= wsDepCount) {
                q++;
            }
            wsAvgDeposit = q % 1000000000L;
        }
    }

    void writeSummary() {
        typeLine("DEPOSITS", wsDepCount, wsDepTotal);
        typeLine("WITHDRAWALS", wsWdlCount, wsWdlTotal);
        typeLine("CHARGES", wsChgCount, wsChgTotal);
        amountLine("NET CASH FLOW", wsNetFlow);
        amountLine("AVERAGE DEPOSIT", wsAvgDeposit);
        amountLine("NETWORK COST (EST)", wsNetworkCost);
        copy(wsMaxMember, 0, mxMember);
        mxAmount = edit(wsMaxAmount, 2, "Z,ZZZ,ZZ9.99");
        writeLine(summaryFile, pad("LARGEST ITEM", 20) + new String(mxMember) + " " + mxAmount);
    }

    private void typeLine(String label, long count, long amount) {
        moveX(tyLabel, label);
        tyCount = edit(count, 0, "ZZ,ZZ9");
        tyAmount = edit(amount, 2, "ZZZ,ZZZ,ZZ9.99");
        writeLine(summaryFile, new String(tyLabel) + tyCount + "  " + tyAmount);
    }

    private void amountLine(String label, long amount) {
        moveX(amLabel, label);
        amAmount = edit(amount, 2, "---,---,---,--9.99");
        writeLine(summaryFile, new String(amLabel) + amAmount);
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
