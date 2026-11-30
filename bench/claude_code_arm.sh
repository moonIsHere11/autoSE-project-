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
print('# Task\n\nMigrate every COBOL program in ../source to Java 21 in this directory (src/main/java/app/...).')
print('Programs using EXEC SQL / EXEC CICS / indexed files may be skipped. Build with:')
print('javac -cp $HERE/runtimes/build/java/cobolrt.jar -d build \$(find src -name \"*.java\")\n')
print(conventions.JAVA); print(); print(conventions.CALL)
print('\nYour Java will be judged by an independent checker that runs each program against the real COBOL')
print('(GnuCOBOL) on many inputs and compares stdout, output files and exit code byte for byte.')
" > "$RUN/migrated/CLAUDE.md"
cd "$RUN/migrated"
START=$(date +%s)
claude -p "Read CLAUDE.md and do the task it describes, completely, for every program. Work autonomously." \
  --output-format json --permission-mode acceptEdits \
  --allowedTools "Read" "Write" "Edit" "Glob" "Grep" "Bash" --model "$MODEL" --effort "$EFFORT" > "$RUN/claude_result.json"
echo "{\"seconds\": $(( $(date +%s) - START ))}" > "$RUN/claude_time.json"
echo "done: $RUN (score it with bin/migrate score --source $RUN/source --target $RUN/migrated --out $RUN/score --arm claude-code)"
