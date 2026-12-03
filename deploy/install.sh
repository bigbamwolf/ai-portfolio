#!/bin/bash
# Installer for the ai-portfolio launchd agents.
# 1. sync agent: regenerates portfolio.json every 15 min from live empire data
# 2. autopush agent: commits + pushes portfolio.json to GitHub when it changes

set -euo pipefail

DEPLOY_DIR="/Users/macbookair/Claude/ai-portfolio/deploy"
LA_DIR="$HOME/Library/LaunchAgents"

install_agent() {
  local label="$1"
  local src="$DEPLOY_DIR/$label.plist"
  local dest="$LA_DIR/$label.plist"
  cp "$src" "$dest"
  launchctl unload "$dest" 2>/dev/null || true
  launchctl load "$dest"
  echo "loaded $label"
}

install_agent "com.boss.ai-portfolio-sync"
install_agent "com.boss.ai-portfolio-autopush"

echo ""
echo "ai-portfolio launchd agents installed"
echo "  sync     : regenerates portfolio.json every 15 min"
echo "  autopush : commits and pushes portfolio.json to GitHub when changed"
echo "  logs     : $DEPLOY_DIR/sync.out, $DEPLOY_DIR/autopush.log"
