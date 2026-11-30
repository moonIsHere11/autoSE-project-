#!/bin/bash
# fetch.sh owner/repo -> downloads tarball of default-branch HEAD into $DEST/owner_repo, prints sha
set -e
DEST=/tmp/claude-1000/-home-mohit-Acads-sem-5-autose-autoSE-project-/c72bf3bd-b4be-4311-8719-ead3c7002a09/scratchpad/gh
for r in "$@"; do
  br=$(gh api repos/$r --jq .default_branch)
  sha=$(gh api repos/$r/commits/$br --jq .sha)
  d=$DEST/$(echo $r | tr / _)
  rm -rf "$d"; mkdir -p "$d"
  curl -sL "https://codeload.github.com/$r/tar.gz/$sha" | tar xz -C "$d" --strip-components=1
  echo "$r $br $sha" | tee -a $DEST/SHAS.txt
done
