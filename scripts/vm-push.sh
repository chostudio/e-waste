#!/usr/bin/env bash
# Copy this checkout to the judges' host over SSH. Run it on the laptop:
#
#   bash scripts/vm-push.sh <ssh host> [--with-dist]
#
# <ssh host> is what `ssh <ssh host>` reaches the instance with: an entry in ~/.ssh/config that names the
# address, the user and the key (deploy/vm/README.md shows one). The copy lands in ~/e-waste on the instance,
# and files deleted here are deleted there.
# Left out: version history, local environments, caches, build products, and every .env file but .env.example,
# which carries the pinned ffmpeg build the app image needs.
# --with-dist also sends web/dist, for Plan Z with a client built on the laptop (scripts/vm-plan-z.sh).
set -euo pipefail
cd "$(dirname "$0")/.."
target="${1:?give the ssh host of the instance, for example: bash scripts/vm-push.sh ewaste-vm}"
with_dist="${2:-}"

# The AlmaLinux cloud image may come without rsync, and rsync needs itself on both ends.
ssh "$target" 'command -v rsync > /dev/null || sudo dnf install -y -q rsync'

if [ "$with_dist" = --with-dist ]; then
  [ -f web/dist/index.html ] || {
    echo "error: web/dist/index.html is missing; run (cd web && npm ci && npm run build) first" >&2
    exit 1
  }
  set --
else
  set -- --exclude /web/dist
fi
rsync -az --delete \
  --include /.env.example --exclude '/.env*' --exclude /.git --exclude /.claude --exclude /work \
  --exclude node_modules --exclude .venv --exclude __pycache__ --exclude '*.pyc' --exclude '*.sqlite3' \
  --exclude '*.log' --exclude .hypothesis --exclude mutants --exclude .DS_Store --exclude /backend/staticfiles \
  "$@" ./ "$target:e-waste/"

echo "pushed to $target:e-waste. Next, on the instance:"
echo "  ssh -t $target 'cd e-waste && sudo SITE_HOST=<the public host name> bash scripts/vm-up.sh'"
