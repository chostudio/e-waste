#!/usr/bin/env bash
# Kiro Stop hook: appends one line to docs/kiro/usage-log.md for each agent turn that changed files, so the log
# stays a readable timeline for the Kiroween write-up.
#
# How a turn is measured: the working tree (tracked and untracked files that .gitignore keeps, minus the log
# itself) is written to a git tree object through a throwaway index, and compared with the tree saved at the end
# of the previous turn in .git/kiro-usage-tree. Equal trees mean the turn changed nothing, so it is skipped, even
# when the tree is still dirty from earlier turns. "Files changed" counts only the files this turn changed.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
log=docs/kiro/usage-log.md
saved=$(git rev-parse --git-path kiro-usage-tree)
real_index=$(git rev-parse --git-path index)
index=$(mktemp)
trap 'rm -f "$index" "$index.lock"' EXIT

# Start from a copy of the real index, so unchanged files are recognised by their stat data and nothing is rehashed.
if [ -f "$real_index" ]; then cp "$real_index" "$index"; else rm -f "$index"; fi
tree=$(
  export GIT_INDEX_FILE=$index
  git add -A -- . >/dev/null 2>&1 &&
    git rm -q --cached --ignore-unmatch -- "$log" >/dev/null &&
    git write-tree
) || true
# A logging hook never fails the turn: report and stop.
[ -n "$tree" ] || { echo "usage-log: could not snapshot the working tree; nothing logged" >&2; exit 0; }

# The tree saved last turn; on the first run, or when gc has pruned it, compare against HEAD (or the empty tree).
prev=""
[ -f "$saved" ] && prev=$(cat "$saved")
if [ -z "$prev" ] || ! git cat-file -e "$prev^{tree}" 2>/dev/null; then
  prev=$(git rev-parse -q --verify 'HEAD^{tree}' || git hash-object -t tree /dev/null)
fi
printf '%s\n' "$tree" > "$saved"
[ "$tree" = "$prev" ] && exit 0

changed=$(git diff --name-only "$prev" "$tree" | wc -l | tr -d ' ')
specs=$(git diff --name-only "$prev" "$tree" -- .kiro/specs | cut -d/ -f3 | sort -u | paste -sd, - || true)
mkdir -p "$(dirname "$log")"
[ -f "$log" ] || printf '# Kiro usage log\n\n| Time (UTC) | Branch | Files changed | Specs touched |\n|---|---|---|---|\n' > "$log"
printf '| %s | %s | %s | %s |\n' "$(date -u +%Y-%m-%dT%H:%MZ)" "$(git branch --show-current)" "$changed" "${specs:--}" >> "$log"
