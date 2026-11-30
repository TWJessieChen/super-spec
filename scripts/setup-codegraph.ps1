<#
.SYNOPSIS
  Install codegraph (https://github.com/colbymchenry/codegraph) for Claude Code on Windows.
  macOS / Linux / Git Bash: scripts/setup-codegraph.sh

.DESCRIPTION
  In order:
    1. checks Node.js (20-24) and npm
    2. npm i -g @colbymchenry/codegraph@<pinned version>   (skipped if already on it)
    3. codegraph telemetry off                              (before anything can be sent)
    4. codegraph install --target=claude --location=global  (wires the MCP server into Claude Code)
    5. with -Init: codegraph init --local-only in the current directory

  Step 4 edits %USERPROFILE%\.claude.json, %USERPROFILE%\.claude\settings.json and
  %USERPROFILE%\.claude\CLAUDE.md. `codegraph uninstall` reverses it.

  On a company computer, check your security policy first: codegraph keeps a background
  process running, watches the project's files, and stores an index with source snippets
  in <project>\.codegraph\ (local only).

.PARAMETER Yes
  No prompts. codegraph's own installer then takes its defaults: auto-allow
  mcp__codegraph__* and the UserPromptSubmit prompt hook ON
  (turn the hook off later with CODEGRAPH_NO_PROMPT_HOOK=1).
.PARAMETER Init
  Also build the index for the project in the current directory.
.PARAMETER DryRun
  Print the commands, change nothing.
.PARAMETER Version
  Install another version than the reviewed one (review it first).
.PARAMETER NoNetworkCalls
  Also set the user environment variable DO_NOT_TRACK=1, which switches off codegraph's
  telemetry and its daily update check for every later session.

.NOTES
  Run:  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-codegraph.ps1
  Exit codes: 0 done (or nothing to do) - 1 failed - 3 Node.js/npm missing or unsupported
#>
[CmdletBinding()]
param(
  [switch]$Yes,
  [switch]$Init,
  [switch]$DryRun,
  [ValidatePattern('^\d+\.\d+\.\d+')]
  [string]$Version = '1.6.6',   # reviewed 2026-11-30 at commit f43c97e - bump only after reviewing the diff
  [switch]$NoNetworkCalls
)

$ErrorActionPreference = 'Stop'
$Package = '@colbymchenry/codegraph'

function Say([string]$Message) { Write-Host "setup-codegraph: $Message" }
function Fail([string]$Message) { Write-Host "setup-codegraph: $Message" -ForegroundColor Red; exit 1 }
function Invoke-Step([string]$Exe, [string[]]$Arguments, [string]$OnFail) {
  if ($DryRun) { Write-Host "  [dry-run] $Exe $($Arguments -join ' ')"; return }
  & $Exe @Arguments
  if ($LASTEXITCODE -ne 0) { Fail $OnFail }
}

# Nothing leaves the machine while this script runs, whatever the stored choice is.
$env:CODEGRAPH_TELEMETRY = '0'

# 1. Node.js and npm
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  Write-Host 'setup-codegraph: Node.js not found. Install Node.js 20-24 first (https://nodejs.org).' -ForegroundColor Red; exit 3
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
  Write-Host 'setup-codegraph: npm not found. It ships with Node.js - reinstall Node.js 20-24.' -ForegroundColor Red; exit 3
}
$nodeMajor = [int](& node -p 'process.versions.node.split(".")[0]')
if ($nodeMajor -lt 20 -or $nodeMajor -gt 24) {
  Write-Host "setup-codegraph: Node.js $(& node -v) is not supported; codegraph needs Node.js 20-24." -ForegroundColor Red; exit 3
}

# 2. the CLI, pinned
$current = ''
if (Get-Command codegraph -ErrorAction SilentlyContinue) {
  try { $out = (& codegraph --version 2>$null) -join ' ' } catch { $out = '' }
  if ($out -match '\d+\.\d+\.\d+') { $current = $Matches[0] }
}
if ($current -eq $Version) {
  Say "codegraph $Version already installed."
} else {
  if ($current) { Say "codegraph $current found; installing $Version." } else { Say "installing codegraph $Version." }
  if (-not $Yes -and -not $DryRun) {
    $answer = Read-Host "This runs: npm i -g $Package@$Version  - continue? [y/N]"
    if ($answer -notmatch '^(y|yes)$') { Say 'stopped; nothing was changed.'; exit 0 }
  }
  Invoke-Step 'npm' @('i', '-g', "$Package@$Version") 'npm install failed.'
  if (-not $DryRun -and -not (Get-Command codegraph -ErrorAction SilentlyContinue)) {
    Fail 'codegraph is installed but not on PATH. Open a new terminal and run this script again.'
  }
}

# 3. telemetry off, stored - so the installer does not ask and later sessions send nothing
Invoke-Step 'codegraph' @('telemetry', 'off') 'could not turn telemetry off; stopping before wiring anything.'
if ($NoNetworkCalls) {
  if ($DryRun) { Write-Host "  [dry-run] set user environment variable DO_NOT_TRACK=1" }
  else {
    [Environment]::SetEnvironmentVariable('DO_NOT_TRACK', '1', 'User')
    Say 'DO_NOT_TRACK=1 saved for this user (new terminals pick it up).'
  }
}

# 4. wire it into Claude Code
if ($Yes) {
  Invoke-Step 'codegraph' @('install', '--target=claude', '--location=global', '--yes') 'codegraph install failed.'
} else {
  Say "codegraph's installer will now ask a few questions. Answer NO to the Pro beta waitlist unless you want to send your email."
  Invoke-Step 'codegraph' @('install', '--target=claude', '--location=global') 'codegraph install failed.'
}

# 5. optional: index this project
if ($Init) {
  if (Test-Path -LiteralPath '.codegraph') {
    Say '.codegraph\ already exists here; not re-initializing.'
  } else {
    Invoke-Step 'codegraph' @('init', '--local-only', '--yes') 'codegraph init failed.'
  }
}

Say 'done. Restart Claude Code so it picks up the MCP server.'
Say 'per project: codegraph init --local-only  -  check: codegraph status  -  remove: codegraph uninstall'
exit 0
