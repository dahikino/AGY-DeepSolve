# AGY-DeepSolve Installer Wrapper for Windows PowerShell
# Delegates to the zero-dependency cross-platform install.mjs (uses NTFS junctions; no Admin required).
#
# Examples:
#   .\install.ps1 --all
#   .\install.ps1 --antigravity
#   .\install.ps1 --project C:\path\to\my-app --copy
#   .\install.ps1 --uninstall --all

$ErrorActionPreference = "Stop"
$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path

if (Get-Command node -ErrorAction SilentlyContinue) {
  & node (Join-Path $RepoDir "install.mjs") @args
  exit $LASTEXITCODE
}

Write-Error "Node.js 18+ is required to run install.mjs. Install from https://nodejs.org/ and run: node `"$RepoDir\install.mjs`" --all"
exit 1
