package testkit;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/** Minimal test helpers for QA tests (no external libraries). A test class's main ends with Check.exit(). */
public final class Check {
    private static final List<String> failures = new ArrayList<>();
    private static int passed = 0;

    private Check() {}

    /** Runs one named test; any exception or failed check marks it failed. */
    public static void test(String name, Runnable body) {
        int before = failures.size();
        try {
            body.run();
        } catch (Throwable t) {
            failures.add(name + ": threw " + t);
        }
        if (failures.size() == before) {
            passed++;
        } else if (!failures.get(failures.size() - 1).startsWith(name + ":")) {
            failures.set(failures.size() - 1, name + ": " + failures.get(failures.size() - 1));
        }
    }

    public static void eq(String what, Object expected, Object actual) {
        if (!Objects.equals(expected, actual)) {
            failures.add(what + ": expected <" + expected + "> but was <" + actual + ">");
        }
    }

    public static void isTrue(String what, boolean condition) {
        if (!condition) {
            failures.add(what + ": expected true");
        }
    }

    /** Runs body with System.out captured (ISO-8859-1, like the COBOL programs' stdout). */
    public static String stdout(Runnable body) {
        PrintStream old = System.out;
        ByteArrayOutputStream buf = new ByteArrayOutputStream();
        System.setOut(new PrintStream(buf, true, StandardCharsets.ISO_8859_1));
        try {
            body.run();
        } finally {
            System.out.flush();
            System.setOut(old);
        }
        return buf.toString(StandardCharsets.ISO_8859_1);
    }

    /** Prints the summary and exits 0 when every test passed, 1 otherwise. */
    public static void exit() {
        for (String f : failures) {
            System.out.println("FAIL " + f);
        }
        System.out.println("passed " + passed + ", failed " + failures.size());
        System.exit(failures.isEmpty() ? 0 : 1);
    }
}
