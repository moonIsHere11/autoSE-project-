#!/bin/sh
# Run all four arms on one dataset, one after the other. Arms that already have saved evidence are skipped, so you
# can stop (Ctrl-C) and rerun this command to continue.
#
#   test/run_dataset.sh REPO [REP]
#
# Order: harness, no-kb, no-verifier, claude-code. One arm at a time keeps the machine free for the verifier
# (JBMC is memory-hungry); do not run two datasets at once on a machine with less than about 16 GB.
REPO=${1:?usage: test/run_dataset.sh REPO [REP]}; REP=${2:-1}
HERE=$(cd "$(dirname "$0")" && pwd)
for ARM in harness no-kb no-verifier claude-code; do
  if [ -f "$HERE/results/$REPO/$ARM/r$REP/score.json" ]; then echo "[$REPO/$ARM/r$REP] already done, skipping"; continue; fi
  if [ -d "${OUTROOT:-$HERE/../out/ablation}/$REPO/$ARM/r$REP" ]; then
    echo "[$REPO/$ARM/r$REP] a run directory exists without saved evidence (interrupted?)."
    echo "   continue it:  bin/migrate resume <that dir> --llm claudecode:claude-haiku-5-5   then  bin/migrate score <that dir>"
    echo "   or delete it and rerun this command."
    exit 1
  fi
  "$HERE/run_arm.sh" "$REPO" "$ARM" "$REP" || exit $?
done
"$HERE/table.sh" "$REPO"
