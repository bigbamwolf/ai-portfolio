#!/bin/bash
# git_autopush.sh
# Commits and pushes portfolio.json ONLY when it has actually changed.
# Designed to run on a launchd cron, alongside sync.py, so the public
# bigbamwolf.github.io/ai-portfolio/ stays in step with local empire data.
#
# Safe to run on every interval:
#   * exits 0 cleanly when nothing changed (no commit, no push)
#   * never crashes on transient network or auth failure (logs and exits 0)
#   * only touches portfolio.json, will not commit other working tree changes

set -uo pipefail

REPO="/Users/macbookair/Claude/ai-portfolio"
TARGET="portfolio.json"
LOG="$REPO/deploy/autopush.log"
TS=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

log() { echo "[$TS] $*" >> "$LOG"; }

cd "$REPO" || { log "FAIL cd $REPO"; exit 0; }

if [ ! -f "$TARGET" ]; then
  log "skip, $TARGET missing"
  exit 0
fi

# Is the target file dirty (modified vs HEAD)?
if git diff --quiet HEAD -- "$TARGET" 2>/dev/null; then
  log "noop, $TARGET unchanged"
  exit 0
fi

# Secret pattern gate. Never publish a bank handle, account number, TIN or VIN.
if grep -qE 'amb0[0-9]{3}|KNANC81|0000082[0-9]{6}|[0-9]{3}-[0-9]{3}-[0-9]{3}-[0-9]{3,5}' "$TARGET"; then
  log "BLOCKED secret pattern in $TARGET, not pushing"
  exit 0
fi

# Stale lock guard. A leftover .git/index.lock blocks every git write forever
# and the failure is silent. Clear it only when it is old AND no git process
# in this repo is alive, so a genuinely running git is never sabotaged.
LOCK="$REPO/.git/index.lock"
if [ -f "$LOCK" ]; then
  LOCK_AGE=$(( $(date +%s) - $(stat -f %m "$LOCK") ))
  if [ "$LOCK_AGE" -gt 600 ] && ! pgrep -f "git.*$REPO" >/dev/null 2>&1; then
    rm -f "$LOCK"
    log "CLEARED stale index.lock, age ${LOCK_AGE}s"
  else
    log "FAIL lock held, age ${LOCK_AGE}s, leaving it alone"
    exit 0
  fi
fi

# Stage only the target file, never the whole tree.
if ! git add "$TARGET" 2>>"$LOG"; then
  log "FAIL git add"
  exit 0
fi

# Commit with explicit identity, do not mutate global git config.
MSG="auto: refresh portfolio data ($TS)"
if ! git \
    -c user.name="Arwin Bagaslao" \
    -c user.email="arwinbagaslao@gmail.com" \
    commit -q -m "$MSG" -- "$TARGET" 2>>"$LOG"; then
  log "FAIL git commit"
  exit 0
fi

# Push, tolerate transient failures.
if git push -q origin main 2>>"$LOG"; then
  log "OK pushed $TARGET"
else
  log "FAIL git push (will retry next interval, commit is staged locally)"
fi

exit 0
