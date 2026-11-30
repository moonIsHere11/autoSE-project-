#!/bin/bash
# p0.sh SRC NAME : phase0 build on a copy of SRC; workspace in scratch/ws/NAME
REPO=/home/mohit/Acads/sem_5/autose/autoSE-project-/.claude/worktrees/agent-aa5742b16899c5b9f
SC=/tmp/claude-1000/-home-mohit-Acads-sem-5-autose-autoSE-project-/c72bf3bd-b4be-4311-8719-ead3c7002a09/scratchpad
W=$SC/ws/$2
rm -rf "$W"; mkdir -p "$W"
cp -r "$1" "$W/source"
cat > "$W/config.yaml" <<EOF
run: {id: R-001}
source: {dir: source, dialect: default}
target: {language: java, version: "21"}
EOF
cd "$W"
"$REPO/phase0/bin/phase0" build --workspace "$W" > "$W/p0.out" 2> "$W/p0.err"
echo "exit=$?"
tail -3 "$W/p0.err"
python3 -I "$SC/tools/inv.py" "$W/kb/source/inventory.json"
