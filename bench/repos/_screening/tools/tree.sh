#!/bin/bash
# tree.sh owner/repo : license info + file list of default branch
r=$1
info=$(gh api repos/$r --jq '[.license.spdx_id, .default_branch, .pushed_at, .size]|@tsv' 2>&1 | head -1)
echo "$r $info"
br=$(echo "$info" | cut -f2)
gh api "repos/$r/git/trees/$br?recursive=1" --jq '.tree[] | select(.type=="blob") | .path' | grep -iE "${2:-.}"
