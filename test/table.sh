#!/bin/sh
# Markdown results table from the saved evidence.   test/table.sh [REPO]   (no argument: every dataset)
HERE=$(cd "$(dirname "$0")/.." && pwd)
PAT=${1:-*}
FILES=$(ls "$HERE"/test/results/$PAT/*/*/score.json 2>/dev/null)
[ -n "$FILES" ] || { echo "no results yet under test/results/"; exit 0; }
# shellcheck disable=SC2086
"$HERE/bin/migrate" table $FILES
