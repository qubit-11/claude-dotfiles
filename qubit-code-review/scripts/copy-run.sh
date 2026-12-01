#!/bin/bash
# Copies an earlier run folder whole into a new review worktree, for an update of an earlier report that runs in a
# fresh worktree (worktree.md, option 2), so the record of every run stays in one place.
# Usage: copy-run.sh OLD_WT NEW_WT R N
# OLD_WT: the worktree that holds the earlier run; NEW_WT: the new one; R: run folder relative to a worktree
# (review-runs); N: the earlier run's folder name (`meta.runName`). The old worktree is only read.
OLD="$1"; NEW="$2"; R="$3"; N="$4"
[ -n "$OLD" ] && [ -n "$NEW" ] && [ -n "$R" ] && [ -n "$N" ] || { echo "usage: copy-run.sh OLD_WT NEW_WT R N"; exit 1; }
[ -d "$OLD/$R/$N" ] || { echo "no run folder $R/$N in $OLD"; exit 1; }
[ -e "$NEW/$R/$N" ] && { echo "$R/$N exists in $NEW: stop"; exit 1; }
f=$(git -C "$NEW" rev-parse --path-format=absolute --git-path info/exclude) || exit 1
grep -qxF "$R/" "$f" || echo "$R/" >> "$f"   # shared by the main checkout and every worktree
mkdir -p "$NEW/$R"
cp -R "$OLD/$R/$N" "$NEW/$R/$N"
[ -f "$OLD/$R/$N.html" ] && cp "$OLD/$R/$N.html" "$NEW/$R/$N.html"
echo "copied $R/$N from $OLD"
