package app;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

/**
 * STMTGEN: member statements with next month's projection from FEECALC (project CALL convention:
 * USING items travel as their COBOL DISPLAY storage bytes). PROJECT-BALANCE is pure arithmetic.
 */
public class Stmtgen {
    private static final int REC_LEN = 40;

    // FD MEMBER-IN (MEMBREC)
    char[] mbId = new char[6];
    char[] mbTier = new char[1];
    long mbBalance;                // S9(7)V99, scale 2
    long mbYtdFees;                // 9(5)V99, scale 2
    char[] mbStatus = new char[1];
    char[] mbName = new char[16];
    // FD STATEMENTS
    char[] statementRec = new char[72];

    // WORKING-STORAGE
    char[] wsEof = {'N'};
    long wsBalance = 0;            // S9(7)V99, scale 2
    long wsFee = 0;                // 9(3)V99, scale 2
    long wsInterest = 0;           // S9(5)V99, scale 2
    long wsProjected = 0;          // S9(8)V99, scale 2
    long wsNotice = 0;             // 9
    long wsReadCount = 0;          // 9(5)
    long wsBadCount = 0;
    long wsStmtCount = 0;
    long wsNoticeCount = 0;
    char[] hdMember = new char[6];
    char[] hdName = new char[16];
    char[] hdTier = new char[1];
    char[] hdStatus = new char[6];
    String blBalance = "";         // Z,ZZZ,ZZ9.99-
    String blYtdFees = "";         // ZZ,ZZ9.99
    String pjFee = "";             // ZZ9.99
    String pjInterest = "";        // ZZ,ZZ9.99-
    String pjProjected = "";       // ZZ,ZZZ,ZZ9.99-
    int returnCode;

    private List<char[]> inRecs;
    private int inPos;
    private boolean fieldsNumeric;
    private final StringBuilder stmtFile = new StringBuilder();
    private final StringBuilder out = new StringBuilder();

    public static void main(String[] args) throws IOException {
        Stmtgen p = new Stmtgen();
        p.mainPara();
        System.out.write(p.out.toString().getBytes(StandardCharsets.ISO_8859_1));
        System.out.flush();
        System.exit(p.returnCode);
    }

    void mainPara() throws IOException {
        inRecs = lsRead("MEMBIN", REC_LEN);
        inPos = 0;
        readMember();
        while (wsEof[0] != 'Y') {
            if (fieldsNumeric) {
                produceStatement();
            } else {
                wsBadCount = (wsBadCount + 1) % 100000;
            }
            readMember();
        }
        Files.write(Paths.get("STMTOUT"), stmtFile.toString().getBytes(StandardCharsets.ISO_8859_1));
        line("STMTGEN READ " + num(wsReadCount, 5) + " STATEMENTS " + num(wsStmtCount, 5) + " NOTICES "
                + num(wsNoticeCount, 5) + " BAD " + num(wsBadCount, 5));
        returnCode = wsBadCount > 0 ? 4 : 0;
    }

    void readMember() {
        if (inPos >= inRecs.size()) {
            wsEof[0] = 'Y';
            return;
        }
        char[] r = inRecs.get(inPos++);
        copy(r, 0, mbId);
        copy(r, 6, mbTier);
        copy(r, 23, mbStatus);
        copy(r, 24, mbName);
        fieldsNumeric = isSignedZoned(r, 7, 9) && isDigits(r, 16, 7);
        if (fieldsNumeric) {
            mbBalance = signedZonedValue(r, 7, 9);
            mbYtdFees = digitsValue(r, 16, 7);
        }
        wsReadCount = (wsReadCount + 1) % 100000;
    }

    void produceStatement() {
        wsBalance = mbBalance;
        wsNotice = 0;
        copy(mbId, 0, hdMember);
        copy(mbName, 0, hdName);
        copy(mbTier, 0, hdTier);
        moveX(hdStatus, mbStatus[0] == 'A' ? "ACTIVE" : "CLOSED");
        writeLine(stmtFile, pad("STATEMENT FOR", 14) + new String(hdMember) + " " + new String(hdName)
                + pad(" TIER", 6) + new String(hdTier) + " " + new String(hdStatus));
        blBalance = edit(wsBalance, 2, "Z,ZZZ,ZZ9.99-");
        blYtdFees = edit(mbYtdFees, 2, "ZZ,ZZ9.99");
        writeLine(stmtFile, pad("  BALANCE", 11) + blBalance + "  FEES THIS YEAR" + blYtdFees);
        if (mbStatus[0] == 'A') {
            wsFee = 0;
            wsInterest = 0;
            callFeecalc();
            projectBalance();
            pjFee = edit(wsFee, 2, "ZZ9.99");
            pjInterest = edit(wsInterest, 2, "ZZ,ZZ9.99-");
            pjProjected = edit(wsProjected, 2, "ZZ,ZZZ,ZZ9.99-");
            writeLine(stmtFile, pad("  NEXT FEE", 11) + pjFee + pad("  INTEREST", 11) + pjInterest
                    + pad("  PROJECTED", 12) + pjProjected);
            writeNotice();
        }
        wsStmtCount = (wsStmtCount + 1) % 100000;
    }

    /** CALL 'FEECALC' USING WS-BALANCE MB-TIER WS-FEE WS-INTEREST. */
    private void callFeecalc() {
        byte[] a0 = new byte[9];
        byte[] a1 = new byte[1];
        byte[] a2 = new byte[5];
        byte[] a3 = new byte[7];
        encodeZoned(wsBalance, a0, true);
        a1[0] = (byte) mbTier[0];
        encodeZoned(wsFee, a2, false);
        encodeZoned(wsInterest, a3, true);
        returnCode = Feecalc.call(a0, a1, a2, a3);
        wsBalance = decodeZoned(a0, true);
        mbTier[0] = (char) (a1[0] & 0xFF);
        wsFee = decodeZoned(a2, false);
        wsInterest = decodeZoned(a3, true);
    }

    void projectBalance() {
        wsProjected = wsBalance - wsFee + wsInterest;
        if (wsProjected < 0) {
            wsNotice = 1;
        } else if (wsProjected < 10000) {
            wsNotice = 2;
        } else {
            wsNotice = 0;
        }
        if (wsNotice > 0) {
            wsNoticeCount = (wsNoticeCount + 1) % 100000;
        }
    }

    void writeNotice() {
        if (wsNotice == 1) {
            writeLine(stmtFile, "  NOTICE: YOUR ACCOUNT WILL BE OVERDRAWN");
        } else if (wsNotice == 2) {
            writeLine(stmtFile, "  NOTICE: LOW BALANCE - FEES MAY APPLY");
        }
    }

    // ---------------------------------------------------------------- zoned decimals

    static boolean isSignedZoned(char[] r, int off, int len) {
        char last = r[off + len - 1];
        return isDigits(r, off, len - 1) && ((last >= '0' && last <= '9') || (last >= 'p' && last <= 'y'));
    }

    static long signedZonedValue(char[] r, int off, int len) {
        long v = digitsValue(r, off, len - 1);
        char last = r[off + len - 1];
        boolean neg = last >= 'p';
        v = v * 10 + (neg ? last - 'p' : last - '0');
        return neg ? -v : v;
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
