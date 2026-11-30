package app;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

/**
 * TXNVALID: validates the day's member transactions. VALIDATE-TXN and TALLY-GOOD touch only
 * scaled longs and char[] fields, so JBMC can check them.
 */
public class Txnvalid {
    private static final int REC_LEN = 30;

    // FD TXN-IN-FILE (TXNREC)
    char[] txnMemberId = new char[6];
    char[] txnCode = new char[1];
    long txnAmount;                // 9(7)V99, scale 2
    long txnBranch;                // 9(3)
    char[] txnRef = new char[11];
    // FD TXN-GOOD-FILE / TXN-REJ-FILE
    char[] goodRec = new char[30];
    char[] rejRec = new char[56];

    // WORKING-STORAGE
    char[] wsEof = {'N'};
    char[] wsFieldsOk = {'Y'};
    long wsRejCode = 0;            // 9
    long wsWdlLimit = 250000;      // 9(5)V99 VALUE 2500.00
    long wsLargeLimit = 1000000;   // 9(5)V99 VALUE 10000.00
    long wsReadCount = 0;          // 9(5)
    long wsGoodCount = 0;
    long wsRejCount = 0;
    long wsLargeCount = 0;
    long wsGoodTotal = 0;          // 9(9)V99, scale 2
    char[] rjTxn = new char[30];
    char[] rjReason = new char[24];
    String tlTotal = "";           // ZZZ,ZZZ,ZZ9.99
    int returnCode;

    private List<char[]> inRecs;
    private int inPos;
    private char[] txnRec = new char[REC_LEN];
    private final StringBuilder goodFile = new StringBuilder();
    private final StringBuilder rejFile = new StringBuilder();
    private final StringBuilder out = new StringBuilder();

    public static void main(String[] args) throws IOException {
        Txnvalid p = new Txnvalid();
        p.mainPara();
        System.out.write(p.out.toString().getBytes(StandardCharsets.ISO_8859_1));
        System.out.flush();
        System.exit(p.returnCode);
    }

    void mainPara() throws IOException {
        inRecs = lsRead("TXNIN", REC_LEN);
        inPos = 0;
        readTxn();
        while (wsEof[0] != 'Y') {
            validateTxn();
            if (wsRejCode == 0) {
                tallyGood();
                copy(txnRec, 0, goodRec);
                writeLine(goodFile, new String(goodRec));
            } else {
                writeReject();
            }
            readTxn();
        }
        Files.write(Paths.get("TXNGOOD"), goodFile.toString().getBytes(StandardCharsets.ISO_8859_1));
        Files.write(Paths.get("TXNREJ"), rejFile.toString().getBytes(StandardCharsets.ISO_8859_1));
        showTotals();
    }

    void readTxn() {
        if (inPos >= inRecs.size()) {
            wsEof[0] = 'Y';
            return;
        }
        txnRec = inRecs.get(inPos++);
        copy(txnRec, 0, txnMemberId);
        copy(txnRec, 6, txnCode);
        copy(txnRec, 19, txnRef);
        wsReadCount = (wsReadCount + 1) % 100000;
        if (isDigits(txnRec, 7, 9) && isDigits(txnRec, 16, 3)) {
            txnAmount = digitsValue(txnRec, 7, 9);
            txnBranch = digitsValue(txnRec, 16, 3);
            wsFieldsOk[0] = 'Y';
        } else {
            wsFieldsOk[0] = 'N';
        }
    }

    void validateTxn() {
        wsRejCode = 0;
        boolean blankId = true;
        for (int i = 0; i < 6; i++) {
            if (txnMemberId[i] != ' ') {
                blankId = false;
            }
        }
        char c = txnCode[0];
        if (blankId) {
            wsRejCode = 1;
        } else if (!(c == 'D' || c == 'W' || c == 'C')) {
            wsRejCode = 2;
        } else if (wsFieldsOk[0] != 'Y') {
            wsRejCode = 3;
        } else if (txnAmount == 0) {
            wsRejCode = 4;
        } else if (txnBranch == 0) {
            wsRejCode = 5;
        } else if (c == 'W' && txnAmount > wsWdlLimit) {
            wsRejCode = 6;
        }
    }

    void tallyGood() {
        wsGoodCount = (wsGoodCount + 1) % 100000;
        wsGoodTotal = (wsGoodTotal + txnAmount) % 100000000000L;
        if (txnAmount >= wsLargeLimit) {
            wsLargeCount = (wsLargeCount + 1) % 100000;
        }
    }

    void writeReject() {
        wsRejCount = (wsRejCount + 1) % 100000;
        if (wsRejCode == 1) {
            moveX(rjReason, "MISSING MEMBER ID");
        } else if (wsRejCode == 2) {
            moveX(rjReason, "UNKNOWN TXN CODE");
        } else if (wsRejCode == 3) {
            moveX(rjReason, "NON-NUMERIC FIELD");
        } else if (wsRejCode == 4) {
            moveX(rjReason, "ZERO AMOUNT");
        } else if (wsRejCode == 5) {
            moveX(rjReason, "NO BRANCH");
        } else {
            moveX(rjReason, "OVER WITHDRAWAL LIMIT");
        }
        copy(txnRec, 0, rjTxn);
        writeLine(rejFile, new String(rjTxn) + "  " + new String(rjReason));
    }

    void showTotals() {
        line("TXNVALID READ " + num(wsReadCount, 5) + " ACCEPTED " + num(wsGoodCount, 5) + " REJECTED "
                + num(wsRejCount, 5) + " LARGE " + num(wsLargeCount, 5));
        tlTotal = edit(wsGoodTotal, 2, "ZZZ,ZZZ,ZZ9.99");
        line(pad("ACCEPTED AMOUNT", 16) + tlTotal);
        returnCode = wsRejCount > 0 ? 4 : 0;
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
