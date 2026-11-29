package app;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

/**
 * TXNPOST: balance-line posting of validated transactions to the member master. APPLY-TXN and
 * SET-OD-LIMIT are pure field arithmetic (scaled longs, char[]), checkable by JBMC.
 */
public class Txnpost {
    private static final int MB_LEN = 40;
    private static final int TX_LEN = 30;
    private static final char HIGH = (char) 0xFF;

    // FD MEMBER-IN (MEMBREC)
    char[] mbId = new char[6];
    char[] mbTier = new char[1];
    long mbBalance;                // S9(7)V99, scale 2
    long mbYtdFees;                // 9(5)V99, scale 2
    char[] mbStatus = new char[1];
    char[] mbName = new char[16];
    // FD TXN-FILE (TXNREC)
    char[] txnMemberId = new char[6];
    char[] txnCode = new char[1];
    long txnAmount;                // 9(7)V99, scale 2
    long txnBranch;                // 9(3)
    char[] txnRef = new char[11];
    // FD MEMBER-OUT / POST-LOG
    char[] memberOutRec = new char[40];
    char[] postLogRec = new char[48];

    // WORKING-STORAGE
    char[] wsMbKey = new char[6];
    char[] wsTxKey = new char[6];
    char[] wsGotRecord = new char[1];
    long wsBalance = 0;            // S9(8)V99, scale 2
    long wsNewBalance = 0;         // S9(8)V99, scale 2
    long wsOdLimit = 0;            // S9(5)V99, scale 2
    long wsYtdFees = 0;            // 9(5)V99, scale 2
    long wsPostResult = 0;         // 9
    long wsMbRead = 0;             // 9(5)
    long wsMbBad = 0;
    long wsMbWritten = 0;
    long wsTxRead = 0;
    long wsTxBad = 0;
    long wsPosted = 0;
    long wsRefused = 0;
    long wsUnmatched = 0;
    char[] lgMember = new char[6];
    char[] lgCode = new char[1];
    String lgAmount = "";          // Z,ZZZ,ZZ9.99
    char[] lgMessage = new char[26];
    int returnCode;

    private List<char[]> mbRecs;
    private int mbPos;
    private List<char[]> txRecs;
    private int txPos;
    private final StringBuilder memberOutFile = new StringBuilder();
    private final StringBuilder postLogFile = new StringBuilder();
    private final StringBuilder out = new StringBuilder();

    public static void main(String[] args) throws IOException {
        Txnpost p = new Txnpost();
        p.mainPara();
        System.out.write(p.out.toString().getBytes(StandardCharsets.ISO_8859_1));
        System.out.flush();
        System.exit(p.returnCode);
    }

    void mainPara() throws IOException {
        mbRecs = lsRead("MEMBIN", MB_LEN);
        txRecs = lsRead("TXNGOOD", TX_LEN);
        readMember();
        readTxn();
        while (!(isHigh(wsMbKey) && isHigh(wsTxKey))) {
            int c = compareKeys(wsTxKey, wsMbKey);
            if (c < 0) {
                moveX(lgMessage, "NO SUCH MEMBER");
                writeLog();
                wsUnmatched = (wsUnmatched + 1) % 100000;
                readTxn();
            } else if (c == 0) {
                applyTxn();
                logResult();
                readTxn();
            } else {
                writeMember();
                readMember();
            }
        }
        Files.write(Paths.get("MEMBOUT"), memberOutFile.toString().getBytes(StandardCharsets.ISO_8859_1));
        Files.write(Paths.get("POSTLOG"), postLogFile.toString().getBytes(StandardCharsets.ISO_8859_1));
        line("TXNPOST MEMBERS " + num(wsMbRead, 5) + " WRITTEN " + num(wsMbWritten, 5) + " BAD " + num(wsMbBad, 5));
        line("TXNPOST TXNS " + num(wsTxRead, 5) + " POSTED " + num(wsPosted, 5) + " REFUSED " + num(wsRefused, 5)
                + " UNMATCHED " + num(wsUnmatched, 5) + " BAD " + num(wsTxBad, 5));
        returnCode = (wsRefused > 0 || wsUnmatched > 0) ? 4 : 0;
    }

    void readMember() {
        wsGotRecord[0] = 'N';
        while (wsGotRecord[0] != 'Y') {
            if (mbPos >= mbRecs.size()) {
                fillHigh(wsMbKey);
                wsGotRecord[0] = 'Y';
            } else {
                char[] r = mbRecs.get(mbPos++);
                copy(r, 0, mbId);
                copy(r, 6, mbTier);
                copy(r, 23, mbStatus);
                copy(r, 24, mbName);
                wsMbRead = (wsMbRead + 1) % 100000;
                if (isSignedZoned(r, 7, 9) && isDigits(r, 16, 7)) {
                    mbBalance = signedZonedValue(r, 7, 9);
                    mbYtdFees = digitsValue(r, 16, 7);
                    copy(mbId, 0, wsMbKey);
                    wsBalance = mbBalance;
                    wsYtdFees = mbYtdFees;
                    wsGotRecord[0] = 'Y';
                } else {
                    wsMbBad = (wsMbBad + 1) % 100000;
                }
            }
        }
    }

    void readTxn() {
        wsGotRecord[0] = 'N';
        while (wsGotRecord[0] != 'Y') {
            if (txPos >= txRecs.size()) {
                fillHigh(wsTxKey);
                wsGotRecord[0] = 'Y';
            } else {
                char[] r = txRecs.get(txPos++);
                copy(r, 0, txnMemberId);
                copy(r, 6, txnCode);
                copy(r, 19, txnRef);
                wsTxRead = (wsTxRead + 1) % 100000;
                if (isDigits(r, 7, 9)) {
                    txnAmount = digitsValue(r, 7, 9);
                    copy(txnMemberId, 0, wsTxKey);
                    wsGotRecord[0] = 'Y';
                } else {
                    wsTxBad = (wsTxBad + 1) % 100000;
                }
            }
        }
    }

    void applyTxn() {
        wsPostResult = 0;
        if (mbStatus[0] == 'C') {
            wsPostResult = 2;
        } else {
            char c = txnCode[0];
            if (c == 'D') {
                wsNewBalance = (wsBalance + txnAmount) % 10000000000L;
            } else if (c == 'W') {
                wsNewBalance = (wsBalance - txnAmount) % 10000000000L;
                setOdLimit();
                if (wsNewBalance < wsOdLimit) {
                    wsPostResult = 1;
                }
            } else if (c == 'C') {
                wsNewBalance = (wsBalance - txnAmount) % 10000000000L;
            } else {
                wsPostResult = 4;
            }
        }
        if (wsPostResult == 0) {
            if (wsNewBalance > 999999999L || wsNewBalance < -999999999L) {
                wsPostResult = 3;
            } else {
                wsBalance = wsNewBalance;
                if (txnCode[0] == 'C') {
                    wsYtdFees = (wsYtdFees + txnAmount) % 10000000L;
                }
            }
        }
    }

    void setOdLimit() {
        if (mbTier[0] == 'G') {
            wsOdLimit = -50000;
        } else if (mbTier[0] == 'S') {
            wsOdLimit = -10000;
        } else {
            wsOdLimit = 0;
        }
    }

    void logResult() {
        if (wsPostResult == 0) {
            wsPosted = (wsPosted + 1) % 100000;
        } else if (wsPostResult == 1) {
            moveX(lgMessage, "REFUSED - NSF");
        } else if (wsPostResult == 2) {
            moveX(lgMessage, "REFUSED - ACCOUNT CLOSED");
        } else if (wsPostResult == 3) {
            moveX(lgMessage, "REFUSED - BALANCE LIMIT");
        } else {
            moveX(lgMessage, "REFUSED - UNKNOWN CODE");
        }
        if (wsPostResult != 0) {
            wsRefused = (wsRefused + 1) % 100000;
            writeLog();
        }
    }

    void writeLog() {
        copy(txnMemberId, 0, lgMember);
        copy(txnCode, 0, lgCode);
        lgAmount = edit(txnAmount, 2, "Z,ZZZ,ZZ9.99");
        writeLine(postLogFile, new String(lgMember) + " " + new String(lgCode) + " " + lgAmount + " "
                + new String(lgMessage));
    }

    void writeMember() {
        mbBalance = wsBalance % 1000000000L;
        mbYtdFees = wsYtdFees;
        writeLine(memberOutFile, new String(mbId) + new String(mbTier) + signedZoned(mbBalance, 9)
                + num(mbYtdFees, 7) + new String(mbStatus) + new String(mbName));
        wsMbWritten = (wsMbWritten + 1) % 100000;
    }

    // ---------------------------------------------------------------- keys and zoned decimals

    static boolean isHigh(char[] k) {
        for (char c : k) {
            if (c != HIGH) {
                return false;
            }
        }
        return true;
    }

    static void fillHigh(char[] k) {
        for (int i = 0; i < k.length; i++) {
            k[i] = HIGH;
        }
    }

    static int compareKeys(char[] a, char[] b) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] != b[i]) {
                return a[i] < b[i] ? -1 : 1;
            }
        }
        return 0;
    }

    /** IS NUMERIC for a signed zoned field: digits, the last one possibly overpunched (0x70 + d). */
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

    /** DISPLAY storage of a signed zoned value: trailing overpunched sign for negatives. */
    static String signedZoned(long v, int len) {
        String d = num(v, len);
        if (v >= 0) {
            return d;
        }
        return d.substring(0, len - 1) + (char) ('p' + (d.charAt(len - 1) - '0'));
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
