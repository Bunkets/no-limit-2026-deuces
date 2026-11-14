#!/bin/bash
# Pull main from the build machine's shared repo, then push our commits to it.
# Run before starting an edit and after every commit:  scripts/sync.sh
# Large pushes from this Mac have failed over SSH, so on a failed push the new
# commits are sent as a bundle in small pieces instead.
set -u
cd "$(dirname "$0")/.." || exit 1
REMOTE=build
HOST=no-limit-2026-build
git fetch -q "$REMOTE" || { echo "SYNC FAILED: cannot reach $REMOTE"; exit 1; }
if ! git pull -q --rebase --autostash "$REMOTE" main; then
  echo "SYNC STOPPED: conflict while applying our commits on top of main. Resolve it, then rerun."
  exit 1
fi
if [ "$(git rev-parse main)" = "$(git rev-parse "$REMOTE/main")" ]; then
  echo "in sync at $(git log --oneline -1)"
  exit 0
fi
if git push -q "$REMOTE" main 2>/dev/null; then
  echo "pushed: $(git log --oneline -1)"
  exit 0
fi
echo "direct push failed; sending a bundle in pieces"
TMP=$(mktemp -d)
git bundle create -q "$TMP/sync.bundle" "$REMOTE/main..main" || { echo "SYNC FAILED: bundle"; exit 1; }
( cd "$TMP" && split -b 400k sync.bundle piece_ )
ssh -o BatchMode=yes "$HOST" 'mkdir -p ~/repos/incoming && rm -f ~/repos/incoming/*'
for f in "$TMP"/piece_*; do
  scp -q "$f" "$HOST:repos/incoming/" || scp -q "$f" "$HOST:repos/incoming/" || { echo "SYNC FAILED: upload"; exit 1; }
done
ssh -o BatchMode=yes "$HOST" 'cd ~/repos && cat incoming/piece_* > incoming/sync.bundle && cd deuces-bot.git && git fetch -q ../incoming/sync.bundle main:main && rm -f ../incoming/*' \
  || { echo "SYNC FAILED: main on the build machine has moved; rerun to pull first"; exit 1; }
git fetch -q "$REMOTE"
rm -rf "$TMP"
echo "pushed by bundle: $(git log --oneline -1)"
