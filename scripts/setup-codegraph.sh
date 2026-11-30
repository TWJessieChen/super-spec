#!/usr/bin/env bash
# Install codegraph (https://github.com/colbymchenry/codegraph) for Claude Code.
# macOS / Linux / Git Bash. Windows PowerShell: scripts/setup-codegraph.ps1
#
# What it does, in order:
#   1. checks Node.js (20-24) and npm
#   2. npm i -g @colbymchenry/codegraph@<pinned version>   (skipped if already on it)
#   3. codegraph telemetry off                              (before anything can be sent)
#   4. codegraph install --target=claude --location=global  (wires the MCP server into Claude Code)
#   5. with --init: codegraph init --local-only in the current directory
#
# Step 4 edits ~/.claude.json, ~/.claude/settings.json and ~/.claude/CLAUDE.md.
# `codegraph uninstall` reverses it.
#
# Usage: scripts/setup-codegraph.sh [--yes] [--init] [--dry-run] [--version X.Y.Z]
#   --yes       no prompts. codegraph's own installer then takes its defaults:
#               auto-allow mcp__codegraph__* and the UserPromptSubmit prompt hook ON
#               (turn the hook off later with CODEGRAPH_NO_PROMPT_HOOK=1).
#   --init      also build the index for the project in the current directory
#   --dry-run   print the commands, change nothing
#   --version   install another version than the reviewed one (review it first)
#
# Exit codes: 0 done (or nothing to do) · 1 failed · 2 bad usage · 3 Node.js/npm missing or unsupported
set -u

PINNED_VERSION="1.6.6"   # reviewed 2026-11-30 at commit f43c97e — bump only after reviewing the diff
PACKAGE="@colbymchenry/codegraph"

VERSION="$PINNED_VERSION"
YES=0
INIT=0
DRY=0

while [ $# -gt 0 ]; do
  case "$1" in
    --yes|-y) YES=1 ;;
    --init) INIT=1 ;;
    --dry-run) DRY=1 ;;
    --version)
      shift
      [ $# -gt 0 ] || { echo "setup-codegraph: --version needs a value" >&2; exit 2; }
      VERSION="$1" ;;
    -h|--help) sed -n '2,24p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "setup-codegraph: unknown option '$1' (see --help)" >&2; exit 2 ;;
  esac
  shift
done

case "$VERSION" in
  [0-9]*.[0-9]*.[0-9]*) ;;
  *) echo "setup-codegraph: '$VERSION' is not a version like 1.6.6" >&2; exit 2 ;;
esac

say()  { printf '%s\n' "setup-codegraph: $*"; }
fail() { printf '%s\n' "setup-codegraph: $*" >&2; exit 1; }
run() {
  if [ "$DRY" -eq 1 ]; then
    printf '  [dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

# Nothing leaves the machine while this script runs, whatever the stored choice is.
export CODEGRAPH_TELEMETRY=0

# 1. Node.js and npm
command -v node >/dev/null 2>&1 || { echo "setup-codegraph: Node.js not found. Install Node.js 20-24 first (https://nodejs.org)." >&2; exit 3; }
command -v npm  >/dev/null 2>&1 || { echo "setup-codegraph: npm not found. It ships with Node.js — reinstall Node.js 20-24." >&2; exit 3; }
NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
if [ "$NODE_MAJOR" -lt 20 ] || [ "$NODE_MAJOR" -gt 24 ]; then
  echo "setup-codegraph: Node.js $(node -v) is not supported; codegraph needs Node.js 20-24." >&2
  exit 3
fi

# 2. the CLI, pinned
CURRENT=""
if command -v codegraph >/dev/null 2>&1; then
  CURRENT="$(codegraph --version 2>/dev/null | grep -Eo '[0-9]+\.[0-9]+\.[0-9]+' | head -n 1)"
fi
if [ "$CURRENT" = "$VERSION" ]; then
  say "codegraph $VERSION already installed."
else
  if [ -n "$CURRENT" ]; then say "codegraph $CURRENT found; installing $VERSION."; else say "installing codegraph $VERSION."; fi
  if [ "$YES" -ne 1 ] && [ "$DRY" -ne 1 ]; then
    printf 'This runs: npm i -g %s@%s  — continue? [y/N] ' "$PACKAGE" "$VERSION"
    read -r answer || answer=""
    case "$answer" in y|Y|yes|YES) ;; *) say "stopped; nothing was changed."; exit 0 ;; esac
  fi
  run npm i -g "$PACKAGE@$VERSION" || fail "npm install failed. If it is a permissions error, fix npm's global prefix instead of using sudo."
  if [ "$DRY" -ne 1 ]; then
    command -v codegraph >/dev/null 2>&1 || fail "codegraph is installed but not on PATH. Add \"$(npm prefix -g 2>/dev/null)/bin\" to PATH and run this script again."
  fi
fi

# 3. telemetry off, stored — so the installer does not ask and later sessions send nothing
run codegraph telemetry off || fail "could not turn telemetry off; stopping before wiring anything."

# 4. wire it into Claude Code
if [ "$YES" -eq 1 ]; then
  run codegraph install --target=claude --location=global --yes || fail "codegraph install failed."
else
  say "codegraph's installer will now ask a few questions. Answer NO to the Pro beta waitlist unless you want to send your email."
  run codegraph install --target=claude --location=global || fail "codegraph install failed."
fi

# 5. optional: index this project
if [ "$INIT" -eq 1 ]; then
  if [ -d .codegraph ]; then
    say ".codegraph/ already exists here; not re-initializing."
  else
    run codegraph init --local-only --yes || fail "codegraph init failed."
  fi
fi

say "done. Restart Claude Code so it picks up the MCP server."
say "per project: codegraph init --local-only    ·    check: codegraph status    ·    remove: codegraph uninstall"
