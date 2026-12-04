#!/usr/bin/env bash
# Counts commits and added/removed lines per tool from git history, for the Kiroween write-up.
#
# A commit counts as Kiro when its message carries the trailer `Built-with: Kiro` or `Built-with: Kiro Crew`;
# every other commit counts as "other". Merge commits are skipped. A squash merge listed in squash-split.tsv
# counts as one commit per tool, with the lines of its PR branch's own commits. Prints one table for all history
# and one for the last 7 days, each with the Kiro share in percent. Usage: bash scripts/kiro/usage-stats.sh [git-rev]
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev=${1:-HEAD}
splits=scripts/kiro/squash-split.tsv

table() {
  local title=$1
  shift
  git log "$rev" --no-merges "$@" --numstat --format='@@%n%H%n%(trailers:key=Built-with,valueonly,separator=%x2c)' |
    awk -v title="$title" -v splits="$splits" -F '\t' '
      BEGIN {
        while ((getline line < splits) > 0) {
          if (line ~ /^#/) continue
          if (split(line, cell, "\t") == 5) split_of[cell[1]] = cell[2] FS cell[3] FS cell[4] FS cell[5]
        }
      }
      /^@@$/ { if (open) commit(); open = 1; getline sha; getline trailer; added = removed = 0; next }
      NF >= 3 { if ($1 != "-") added += $1; if ($2 != "-") removed += $2 }
      function commit(  tool, part) {
        if (sha in split_of) {
          split(split_of[sha], part, FS)
          commits["kiro"]++; plus["kiro"] += part[1]; minus["kiro"] += part[2]
          commits["other"]++; plus["other"] += part[3]; minus["other"] += part[4]
          return
        }
        tool = (trailer ~ /^[ ]*Kiro( Crew)?[ ]*(,|$)/) ? "kiro" : "other"
        commits[tool]++; plus[tool] += added; minus[tool] += removed
      }
      function share(a, b) { return (a + b) ? sprintf("%.1f%%", 100 * a / (a + b)) : "n/a" }
      END {
        if (open) commit()
        printf "\n%s\n", title
        printf "%-8s %8s %10s %10s\n", "tool", "commits", "added", "removed"
        printf "%-8s %8d %10d %10d\n", "kiro", commits["kiro"], plus["kiro"], minus["kiro"]
        printf "%-8s %8d %10d %10d\n", "other", commits["other"], plus["other"], minus["other"]
        printf "Kiro share: %s of commits, %s of added lines, %s of removed lines\n",
          share(commits["kiro"], commits["other"]), share(plus["kiro"], plus["other"]), share(minus["kiro"], minus["other"])
      }'
}

table "All history ($rev)"
table "Last 7 days" --since="7 days ago"
