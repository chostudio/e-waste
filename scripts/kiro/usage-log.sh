#!/usr/bin/env bash
# Appends one line per Kiro agent turn to docs/kiro/usage-log.md. Skips turns that changed nothing,
# so the log stays a readable timeline for the Kiroween write-up.
set -euo pipefail
log=docs/kiro/usage-log.md
changes=$(git status --porcelain | wc -l | tr -d ' ')
[ "$changes" -eq 0 ] && exit 0
mkdir -p "$(dirname "$log")"
[ -f "$log" ] || printf '# Kiro usage log\n\n| Time (UTC) | Branch | Files changed | Specs touched |\n|---|---|---|---|\n' > "$log"
specs=$(git status --porcelain -- .kiro/specs | awk '{print $NF}' | cut -d/ -f3 | sort -u | paste -sd, - || true)
printf '| %s | %s | %s | %s |\n' "$(date -u +%Y-%m-%dT%H:%MZ)" "$(git branch --show-current)" "$changes" "${specs:--}" >> "$log"
