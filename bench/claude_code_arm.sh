#!/bin/sh
# Claude Code arm of the ablation: same input, same conventions, no harness.
#   bench/claude_code_arm.sh INPUT_DIR RUN_DIR [MODEL (claude-haiku-5-5)] [EFFORT (low)]  -- same model/effort as the harness arms
# Then score it like every other arm:
#   bin/migrate score --source RUN_DIR/source --target RUN_DIR/migrated --out RUN_DIR/score --arm claude-code
set -e
IN=$(cd "$1" && pwd); RUN=$2; MODEL=${3:-claude-haiku-5-5}; EFFORT=${4:-low}
HERE=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$RUN"; RUN=$(cd "$RUN" && pwd)
[ -e "$RUN/source" ] || cp -r "$IN" "$RUN/source"
mkdir -p "$RUN/migrated"
PYTHONPATH="$HERE" python3 -c "
from migrate import conventions
print('# Task\n\nMigrate every COBOL program in ../source to Java 17 in this directory (src/main/java/app/...).')
print('Programs using EXEC SQL / EXEC CICS / indexed files may be skipped. Build with ./build.sh (JDK 17 with the')
print('cobolrt jar on the classpath, the same toolchain the checker uses; output goes to build/).\n')
print(conventions.JAVA); print(); print(conventions.CALL)
print('\nYour Java will be judged by an independent checker that runs each program against the real COBOL')
print('(GnuCOBOL) on many inputs and compares stdout, output files and exit code byte for byte.')
" > "$RUN/migrated/CLAUDE.md"
# Same JDK as the harness arms and the verifier (the host javac may be older, e.g. Java 8).
cat > "$RUN/migrated/build.sh" <<EOF
#!/bin/sh
# JDK 17 from the verifier's toolchain image, cobolrt jar on the classpath, no network.
cd "\$(dirname "\$0")" && mkdir -p build && docker run --rm --network none --user "\$(id -u):\$(id -g)" \\
  -v "\$PWD:/w" -v "$HERE/runtimes/build/java:/opt/cobolrt-jar:ro" -w /w \\
  ${IMAGE:-cobol-verifier-toolchain:0.1.0} sh -c 'javac -nowarn -encoding ISO-8859-1 -cp /opt/cobolrt-jar/cobolrt.jar -d build \$(find src -name "*.java")'
EOF
chmod +x "$RUN/migrated/build.sh"
[ -z "$PREPARE_ONLY" ] || { echo "prepared: $RUN/migrated (PREPARE_ONLY set, not running Claude Code)"; exit 0; }
cd "$RUN/migrated"
START=$(date +%s)
claude -p "Read CLAUDE.md and do the task it describes, completely, for every program. Work autonomously." \
  --output-format json --permission-mode acceptEdits \
  --allowedTools "Read" "Write" "Edit" "Glob" "Grep" "Bash" --model "$MODEL" --effort "$EFFORT" > "$RUN/claude_result.json"
echo "{\"seconds\": $(( $(date +%s) - START ))}" > "$RUN/claude_time.json"
echo "done: $RUN (score it with bin/migrate score --source $RUN/source --target $RUN/migrated --out $RUN/score --arm claude-code)"
