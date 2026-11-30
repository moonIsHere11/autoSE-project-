#!/bin/sh
# Run ONE arm of the ablation on ONE dataset, score it, and save the evidence under test/results/.
#
#   test/run_arm.sh REPO ARM [REP]
#     REPO  a directory name under bench/repos/   (cwxt-payroll | cowol | aoc2021-galoisgirl | ...)
#     ARM   harness | no-kb | no-verifier | claude-code
#     REP   repetition number, default 1 (use 2, 3 for repeats; runs are not deterministic)
#
# Environment (all optional):
#   MEMBER=name   recorded in meta.json (who ran it)
#   WORKERS=4     parallel work packages for the harness arms (keep the same for every arm)
#   ATTEMPTS=3    verifier/QA submissions per work package (same for every arm)
# Every harness arm runs the lean configuration: no reviewer agent (advisory only, it never changes a verdict) and
# no planner agent (deterministic plan, which is also reproducible); notes off. Neither affects what is merged.
#   MODEL=claude-haiku-5-5   model for every arm (do not change between arms)
#   OUTROOT=out/ablation     where the full run directories go (not committed)
#   DRY=1         print what would run and stop
#
# Run directory:   $OUTROOT/REPO/ARM/rREP/          (full run, big, not committed)
# Evidence saved:  test/results/REPO/ARM/rREP/       (score.json, meta.json, REPORT.md, ledger.json; committed)
set -u
REPO=${1:?usage: test/run_arm.sh REPO ARM [REP]}; ARM=${2:?usage: test/run_arm.sh REPO ARM [REP]}; REP=${3:-1}
HERE=$(cd "$(dirname "$0")/.." && pwd)
MODEL=${MODEL:-claude-haiku-5-5}; WORKERS=${WORKERS:-4}; ATTEMPTS=${ATTEMPTS:-3}; MEMBER=${MEMBER:-unknown}
OUTROOT=${OUTROOT:-$HERE/out/ablation}
SRC=$HERE/bench/repos/$REPO
RUN=$OUTROOT/$REPO/$ARM/r$REP
SAVE=$HERE/test/results/$REPO/$ARM/r$REP
LABEL="$REPO/$ARM/r$REP"

[ -d "$SRC" ] || { echo "no such dataset: $SRC"; exit 2; }
case "$ARM" in
  harness)     FLAGS="" ;;
  no-kb)       FLAGS="--no-kb" ;;
  no-verifier) FLAGS="--no-verifier" ;;
  claude-code) FLAGS="" ;;
  *) echo "unknown arm '$ARM' (harness | no-kb | no-verifier | claude-code)"; exit 2 ;;
esac
[ ! -e "$RUN" ] || { echo "$RUN already exists. Remove it to redo this arm, or use another REP."; exit 2; }

if [ "$ARM" = claude-code ]; then
  RUNCMD="$HERE/bench/claude_code_arm.sh $SRC $RUN $MODEL low"
  SCORECMD="$HERE/bin/migrate score --source $RUN/source --target $RUN/migrated --out $RUN/score --arm $LABEL"
else
  RUNCMD="$HERE/bin/migrate run $SRC --out $RUN --llm claudecode:$MODEL --workers $WORKERS --attempts $ATTEMPTS --no-reviewer --no-plan-agent --no-notes --yes $FLAGS"
  SCORECMD="$HERE/bin/migrate score $RUN --arm $LABEL"
fi
if [ -n "${DRY:-}" ]; then echo "run:   $RUNCMD"; echo "score: $SCORECMD"; echo "save:  $SAVE"; exit 0; fi

# Preflight: the things that fail late and expensively.
command -v claude >/dev/null || { echo "claude CLI not found (see test/README.md, Setup)"; exit 2; }
command -v docker >/dev/null || { echo "docker not found"; exit 2; }
docker image inspect cobol-verifier-toolchain:0.1.0 >/dev/null 2>&1 || { echo "missing image: run 'make image'"; exit 2; }
[ -x "$HOME/.venvs/cobol-verifier/bin/python" ] || { echo "missing venv: run 'make venv'"; exit 2; }
[ -f "$HERE/runtimes/build/java/cobolrt.jar" ] || { echo "missing runtime jar: run 'make runtimes'"; exit 2; }
# The verifier bind-mounts runtimes/build into its container; a symlink there dangles inside the container, every
# subprogram driver then fails to compile ("cannot find symbol Display") and looks like a model failure.
[ ! -L "$HERE/runtimes/build/java" ] && [ ! -L "$HERE/runtimes/build" ] || { echo "runtimes/build/java must be a real directory, not a symlink: run 'make runtimes' in this checkout"; exit 2; }

mkdir -p "$OUTROOT/$REPO/$ARM" "$SAVE"
LOG=$SAVE/run.log
START=$(date +%s)
echo "[$LABEL] running (log: $LOG)"
sh -c "$RUNCMD" > "$LOG" 2>&1; RUNRC=$?
MID=$(date +%s)
# A run cut short by the account's usage limit (or any model-call error) is not a result: packages fail instantly with
# llm_error and the scorer would record zeros. Discard it, keep the log aside, and stop so the caller can retry later.
if grep -qE "llm_error|hit your .*limit" "$LOG" 2>/dev/null || grep -q '"is_error": *true' "$RUN/claude_result.json" 2>/dev/null; then
  mv "$LOG" "$OUTROOT/$REPO/$ARM/r$REP.discarded.log" 2>/dev/null; rm -rf "$SAVE" "$RUN"
  echo "[$LABEL] DISCARDED: model calls failed (usage limit or API error). Log: $OUTROOT/$REPO/$ARM/r$REP.discarded.log"
  echo "         Wait for the limit to reset, then rerun the same command."
  exit 3
fi
echo "[$LABEL] run finished, exit $RUNRC after $((MID - START))s; scoring ..."
sh -c "$SCORECMD" >> "$LOG" 2>&1; SCORERC=$?
END=$(date +%s)
STATFLAG=""; [ "$ARM" = claude-code ] && STATFLAG="--build"
python3 "$HERE/test/stats.py" "$RUN" "$SAVE/stats.json" $STATFLAG >> "$LOG" 2>&1

cp "$RUN/score/score.json" "$SAVE/" 2>/dev/null
for f in REPORT.md ledger.json claude_result.json claude_time.json; do [ -f "$RUN/$f" ] && cp "$RUN/$f" "$SAVE/"; done
SHA=$(git -C "$HERE" rev-parse --short HEAD 2>/dev/null || echo unknown)
cat > "$SAVE/meta.json" <<EOF
{"label": "$LABEL", "repo": "$REPO", "arm": "$ARM", "rep": $REP, "member": "$MEMBER", "model": "$MODEL",
 "workers": $WORKERS, "attempts": $ATTEMPTS, "lean": true, "harness_commit": "$SHA", "run_exit": $RUNRC, "score_exit": $SCORERC,
 "run_seconds": $((MID - START)), "score_seconds": $((END - MID)), "finished": "$(date -Is)"}
EOF
[ -f "$SAVE/score.json" ] && echo "[$LABEL] saved to $SAVE" || echo "[$LABEL] NO score.json: see $LOG"
