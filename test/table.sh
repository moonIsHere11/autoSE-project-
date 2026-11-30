#!/bin/sh
# Results summary from the saved evidence.   test/table.sh [DATASET]   (no argument: every dataset)
# Columns are explained at the top of test/summarize.py. Verifier-only table (small verified-lane datasets):
#   bin/migrate table test/results/DATASET/*/*/score.json
HERE=$(cd "$(dirname "$0")" && pwd)
python3 "$HERE/summarize.py" "$@"
