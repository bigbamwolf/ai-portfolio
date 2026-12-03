#!/bin/bash
set -euo pipefail
LA_DIR="$HOME/Library/LaunchAgents"
for label in com.boss.ai-portfolio-sync com.boss.ai-portfolio-autopush; do
  dest="$LA_DIR/$label.plist"
  launchctl unload "$dest" 2>/dev/null || true
  rm -f "$dest"
  echo "removed $label"
done
echo "ai-portfolio launchd agents uninstalled"
