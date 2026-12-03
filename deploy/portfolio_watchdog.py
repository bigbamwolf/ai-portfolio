#!/usr/bin/env python3
"""ai-portfolio watchdog.

Catches the two silent failures that froze the live site from 2026-08-07 to
2026-09-15: a stale .git/index.lock killing every autopush, and the GitHub
Actions deploy workflow sitting at disabled_manually while Pages build_type
is "workflow" (that workflow is the ONLY deploy path).

Checks, in order of how quietly each one fails:
  1. autopush log, consecutive FAIL streak
  2. deploy workflow enabled or not
  3. live portfolio.json freshness vs the local one
  4. local sync freshness

Alerts Telegram via the canonical cams_bot config. Read only, fixes nothing.
"""
import json
import re
import subprocess
import urllib.request
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

REPO = Path("/Users/macbookair/Claude/ai-portfolio")
LOG = REPO / "deploy" / "autopush.log"
LOCAL_JSON = REPO / "portfolio.json"
LIVE_URL = "https://bigbamwolf.github.io/ai-portfolio/portfolio.json"
WORKFLOW_ID = "306425872"
CAMS_CONFIG = Path("/Users/macbookair/Claude/cams_bot/config.json")

FAIL_STREAK_ALERT = 4       # 4 ticks at 15 min = an hour of dead pushes
LIVE_STALE_HOURS = 24
SYNC_STALE_HOURS = 24      # sleep tolerant: StartInterval jobs do not fire while
                          # the Mac is asleep, so an overnight gap is normal


def now():
    return datetime.now(timezone.utc)


def parse_ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def check_fail_streak():
    if not LOG.exists():
        return "autopush.log missing, cannot tell if pushes are running"
    lines = [l for l in LOG.read_text(errors="ignore").splitlines()
             if re.match(r"^\[\d{4}-", l)]
    streak = 0
    for l in reversed(lines):
        if " FAIL " in l:
            streak += 1
        elif " OK " in l or " noop" in l or " CLEARED " in l:
            break
    if streak >= FAIL_STREAK_ALERT:
        return f"autopush has failed {streak} ticks in a row. Last: {lines[-1]}"
    return None


def check_workflow():
    try:
        out = subprocess.run(
            ["gh", "api", f"repos/bigbamwolf/ai-portfolio/actions/workflows/{WORKFLOW_ID}"],
            capture_output=True, text=True, timeout=30, cwd=REPO)
        if out.returncode != 0:
            return f"cannot read deploy workflow state: {out.stderr.strip()[:120]}"
        state = json.loads(out.stdout).get("state")
        if state != "active":
            return (f"deploy workflow is '{state}', not active. Pages build_type is "
                    f"'workflow' so NOTHING deploys while it is off.")
    except Exception as e:
        return f"workflow check errored: {e}"
    return None


def read_live():
    req = urllib.request.Request(
        LIVE_URL + "?cb=" + now().strftime("%s"),
        headers={"Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def check_freshness():
    problems = []
    try:
        local = json.loads(LOCAL_JSON.read_text())
        local_ts = parse_ts(local["meta"]["last_synced_utc"])
    except Exception as e:
        return [f"local portfolio.json unreadable: {e}"]

    age_h = (now() - local_ts).total_seconds() / 3600
    if age_h > SYNC_STALE_HOURS:
        problems.append(f"local sync is {age_h:.1f}h old, sync.py may be dead")

    try:
        live_ts = parse_ts(read_live()["meta"]["last_synced_utc"])
    except Exception as e:
        problems.append(f"live portfolio.json unreachable: {e}")
        return problems

    drift_h = (local_ts - live_ts).total_seconds() / 3600
    if drift_h > LIVE_STALE_HOURS:
        problems.append(
            f"live site is {drift_h:.1f}h behind local. "
            f"live={live_ts:%Y-%m-%d %H:%MZ} local={local_ts:%Y-%m-%d %H:%MZ}")
    return problems


def send_telegram(text):
    try:
        import sys
        sys.path.insert(0, "/Users/macbookair/Claude/tools")
        import notify
        return notify.send(text, source="ai-portfolio-watchdog", critical=False)
    except Exception:
        return False


def main():
    problems = []
    for check in (check_fail_streak, check_workflow):
        p = check()
        if p:
            problems.append(p)
    problems.extend(check_freshness())

    stamp = now().strftime("%Y-%m-%d %H:%MZ")
    if not problems:
        print(f"[{stamp}] ai-portfolio OK, all checks pass")
        return

    body = "AI PORTFOLIO WATCHDOG\n\n" + "\n\n".join(f"- {p}" for p in problems)
    body += "\n\nhttps://bigbamwolf.github.io/ai-portfolio/"
    print(f"[{stamp}] {len(problems)} problem(s)")
    for p in problems:
        print("  -", p)
    print("telegram sent:", send_telegram(body))


if __name__ == "__main__":
    main()
