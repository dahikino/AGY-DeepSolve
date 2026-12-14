<#
.SYNOPSIS
Launches a fresh, high-rigor Antigravity (`agy`) session activating the
`deep-solve` skill on any Track (design, investigate, build, campaign, audit).

.DESCRIPTION
Cross-version PowerShell launcher (compatible with Windows PowerShell 5.1 and
PowerShell 7+) with full feature parity with `run_deep_solve.sh`.
Honors $env:AGY_BIN (default: agy).

.EXAMPLE
.\run_deep_solve.ps1 -Track campaign -Repo . -CrossCritic claude-opus-5-5-high -AutoCommit -Goal "Implement feature X"

.EXAMPLE
.\run_deep_solve.ps1 -Track audit -Repo . -Base HEAD~10 -Handoff HANDOFF.md -Ref C:\refs\spec -Out C:\temp\audit.md
#>
[CmdletBinding()]
param(
    [Alias('t')]
    [string]$Track = 'design',

    [string]$Tier = '',

    [string]$Repo = '',

    [string]$Goal = '',

    [string]$GoalFile = '',

    [string]$Base = '',

    [string]$Handoff = '',

    [string]$Spec = '',

    [string[]]$Ref = @(),

    [string]$Domain = 'auto',

    [string]$Model = 'gemini-4-neon-xhigh',

    [string]$CrossCritic = '',

    [string]$CrossPolicy = 'high',

    [string]$MaxRounds = '',

    [string[]]$VerifyCmd = @(),

    [switch]$AutoCommit,

    [switch]$NoRedFirst,

    [string]$Resume = '',

    [string]$Effort = '',

    [string]$Mode = '',

    [string]$Out = '',

    [string]$Lang = 'fr',

    [switch]$DryRun,

    [Alias('h')]
    [switch]$Help
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Show-Usage {
    @'
Usage: deep-solve [options]  (or run_deep_solve.ps1 [options])

Launches a fresh, high-rigor Antigravity (`agy`) session activating the
`deep-solve` skill on any Track (design, investigate, build, campaign, audit).

Options:
  -Track <name>        Track: design|investigate|build|campaign|audit (or D|I|B|C|A; default: design)
  -Tier <1|2|3>        Rigor tier (default: 3 for design/campaign/audit, 2 for investigate/build)
  -Repo <dir>          Target repository directory (default: current directory)
  -Goal <text>         Problem, symptom, or objective (inline text)
  -GoalFile <path>     Read objective, ADR, or lot specification from a file
  -Base <rev>          Optional base Git revision (for audit/investigate/diff checks)
  -Handoff <path>      Optional status/handoff file to falsify (audit)
  -Spec <path>         Optional existing design/ADR/audit spec path (design or campaign)
  -Ref <dir[]>         Mount external reference repo/spec via --add-dir (array or comma-separated)
  -Domain <pack>       Domain pack: auto|systems-native|backend-distributed|frontend-product|none (default: auto)
  -Model <id>          Primary Lead model ID (default: gemini-4-neon-xhigh)
  -CrossCritic <id>    Optional cross-family Contradicteur model (e.g. claude-opus-5-5-high)
  -CrossPolicy <p>     When to invoke -CrossCritic in campaign: high|all (default: high)
  -MaxRounds <N>       Max convergence rounds per lot/design (1..6; default: 3 campaign, 2 design)
  -VerifyCmd <cmd[]>   Deterministic verification command(s) for campaign/audit (auto-detected if omitted)
  -AutoCommit          Enable per-lot checkpoint commits in campaign (auto-disabled if repo is dirty)
  -NoRedFirst          Skip mandatory red-test-first proof in campaign (default: enabled)
  -Resume <file>       Resume an interrupted or user-arbitrated campaign from its ledger JSON
  -Effort <level>      Optional reasoning effort override (low|medium|high|xhigh|max)
  -Mode <mode>         Session mode: plan|accept-edits|auto (default: plan for D/I/A, accept-edits for B/C)
  -Out <file>          Run non-interactively (-p) and write UTF-8 output to <file> (outside repo recommended)
  -Lang <fr|en>        Output language (default: fr)
  -DryRun              Print resolved agy command and prompt without executing
  -Help                Show this help message

Environment:
  $env:AGY_BIN         CLI binary to invoke (default: agy)
'@ | Write-Host
}

if ($Help) {
    Show-Usage
    exit 0
}

function Resolve-RealPath {
    param(
        [Parameter(Mandatory = $true)][string]$InputPath,
        [string]$BaseDir = ''
    )
    $expanded = [Environment]::ExpandEnvironmentVariables($InputPath)
    if ($expanded.StartsWith('~')) {
        $expanded = Join-Path $HOME $expanded.Substring(1).TrimStart('\', '/')
    }
    if ([System.IO.Path]::IsPathRooted($expanded)) {
        return [System.IO.Path]::GetFullPath($expanded)
    }
    $root = if (-not [string]::IsNullOrWhiteSpace($BaseDir)) { $BaseDir } else { (Get-Location).Path }
    return [System.IO.Path]::GetFullPath((Join-Path $root $expanded))
}

function ConvertTo-JsonArray {
    param([string[]]$Items)
    if (-not $Items -or $Items.Count -eq 0) {
        return '[]'
    }
    if ($Items.Count -eq 1) {
        return '[' + (ConvertTo-Json -InputObject $Items[0] -Compress) + ']'
    }
    return (ConvertTo-Json -InputObject @($Items) -Compress)
}

function Format-QuotedArg {
    param([string]$Value)
    if ($Value -match '[\s"`$]') {
        return '"' + ($Value -replace '"', '\"') + '"'
    }
    return $Value
}

# Resolve skill root robustly even when invoked via symlink or copied shim
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$CandidateSkillDir = [System.IO.Path]::GetFullPath((Join-Path $ScriptDir '..'))
if (Test-Path -LiteralPath (Join-Path $CandidateSkillDir 'SKILL.md') -PathType Leaf) {
    $SkillDir = $CandidateSkillDir
} else {
    $SkillDir = Join-Path $HOME '.gemini\config\skills\deep-solve'
}

switch ($Track.ToLowerInvariant()) {
    { $_ -in @('d', 'design') } {
        $TrackCode = 'D'
        $TrackLabel = 'Track D - Deep Design & Architecture (Closed Convergence Loop)'
        $WorkflowScript = Join-Path $SkillDir 'scripts\deep_design_workflow.py'
        $DefaultTier = '3'
        $DefaultMode = 'plan'
        $DefaultRounds = '2'
    }
    { $_ -in @('i', 'investigate') } {
        $TrackCode = 'I'
        $TrackLabel = 'Track I - Deep Investigation & Root-Cause Analysis'
        $WorkflowScript = Join-Path $SkillDir 'scripts\deep_investigate_workflow.py'
        $DefaultTier = '2'
        $DefaultMode = 'plan'
        $DefaultRounds = '1'
    }
    { $_ -in @('b', 'build') } {
        $TrackCode = 'B'
        $TrackLabel = 'Track B - Deep Build & Single-Lot Implementation'
        $WorkflowScript = Join-Path $SkillDir 'scripts\deep_verify_diff_workflow.py'
        $DefaultTier = '2'
        $DefaultMode = 'accept-edits'
        $DefaultRounds = '3'
    }
    { $_ -in @('c', 'campaign') } {
        $TrackCode = 'C'
        $TrackLabel = 'Track C - Autonomous Multi-Lot Campaign (Auto-Plan + Closed Code/Test/Contradicteur Loop)'
        $WorkflowScript = Join-Path $SkillDir 'scripts\deep_campaign_workflow.py'
        $DefaultTier = '3'
        $DefaultMode = 'accept-edits'
        $DefaultRounds = '3'
    }
    { $_ -in @('a', 'audit') } {
        $TrackCode = 'A'
        $TrackLabel = 'Track A - Deep Audit (Read-Only)'
        $WorkflowScript = Join-Path $SkillDir 'scripts\zone_audit_workflow.py'
        $DefaultTier = '3'
        $DefaultMode = 'plan'
        $DefaultRounds = '1'
    }
    default {
        Write-Error "Invalid -Track '$Track' (expected design|investigate|build|campaign|audit)"
        exit 2
    }
}

if ([string]::IsNullOrWhiteSpace($Tier)) { $Tier = $DefaultTier }
if ($Tier -notin @('1', '2', '3')) {
    Write-Error "Invalid -Tier '$Tier' (expected 1, 2, or 3)"
    exit 2
}

if ([string]::IsNullOrWhiteSpace($Mode)) { $Mode = $DefaultMode }
if ($Mode -notin @('plan', 'accept-edits', 'auto')) {
    Write-Error "Invalid -Mode '$Mode' (expected plan, accept-edits, or auto)"
    exit 2
}

$CrossPolicy = $CrossPolicy.ToLowerInvariant()
if ($CrossPolicy -notin @('high', 'all')) {
    Write-Error "Invalid -CrossPolicy '$CrossPolicy' (expected high or all)"
    exit 2
}

if ([string]::IsNullOrWhiteSpace($MaxRounds)) { $MaxRounds = $DefaultRounds }
if ($MaxRounds -notmatch '^[1-6]$') {
    Write-Error "Invalid -MaxRounds '$MaxRounds' (expected integer 1..6)"
    exit 2
}

if ($Lang -notin @('fr', 'en')) {
    Write-Error "Invalid -Lang '$Lang' (expected fr or en)"
    exit 2
}

if ([string]::IsNullOrWhiteSpace($Repo)) {
    $RepoDir = (Get-Location).Path
} else {
    $RepoDir = Resolve-RealPath $Repo
}
if (-not (Test-Path -LiteralPath $RepoDir -PathType Container)) {
    Write-Error "-Repo directory not found: $RepoDir"
    exit 1
}

$OutFile = ''
if (-not [string]::IsNullOrWhiteSpace($Out)) {
    $OutFile = Resolve-RealPath $Out
}

$SpecPath = ''
if (-not [string]::IsNullOrWhiteSpace($Spec)) {
    $candCaller = Resolve-RealPath $Spec
    $candRepo = Resolve-RealPath $Spec -BaseDir $RepoDir
    if (Test-Path -LiteralPath $candCaller -PathType Leaf) {
        $SpecPath = $candCaller
    } elseif (Test-Path -LiteralPath $candRepo -PathType Leaf) {
        $SpecPath = $candRepo
    } else {
        Write-Error "-Spec file not found: $Spec"
        exit 1
    }
}

$ResumeLedger = ''
if (-not [string]::IsNullOrWhiteSpace($Resume)) {
    $ResumeLedger = Resolve-RealPath $Resume
    if (-not (Test-Path -LiteralPath $ResumeLedger -PathType Leaf)) {
        Write-Error "-Resume ledger not found: $ResumeLedger"
        exit 1
    }
}

$GoalText = $Goal
if (-not [string]::IsNullOrWhiteSpace($GoalFile)) {
    $ResolvedGoalFile = Resolve-RealPath $GoalFile
    if (-not (Test-Path -LiteralPath $ResolvedGoalFile -PathType Leaf)) {
        Write-Error "-GoalFile not found: $ResolvedGoalFile"
        exit 1
    }
    $fileGoal = Get-Content -LiteralPath $ResolvedGoalFile -Raw -Encoding UTF8
    if (-not [string]::IsNullOrWhiteSpace($GoalText)) {
        $GoalText = "$GoalText`n`n$fileGoal"
    } else {
        $GoalText = $fileGoal
    }
}

$DomainPackPath = ''
switch ($Domain.ToLowerInvariant()) {
    'auto' {
        $DomainLine = '- domain_pack_path: "" (auto: detecter en Gate 2 et charger au plus un pack pertinent dans references/domain-packs/)'
    }
    'none' {
        $DomainLine = '- domain_pack_path: "" (none: 7 axes universels uniquement)'
    }
    { $_ -in @('systems-native', 'backend-distributed', 'frontend-product') } {
        $DomainPackPath = Join-Path $SkillDir "references\domain-packs\$($Domain.ToLowerInvariant()).md"
        if (-not (Test-Path -LiteralPath $DomainPackPath -PathType Leaf)) {
            Write-Error "Domain pack file not found: $DomainPackPath"
            exit 1
        }
        $DomainLine = "- domain_pack_path: $(ConvertTo-Json -InputObject $DomainPackPath)"
    }
    default {
        Write-Error "Invalid -Domain '$Domain' (expected auto|systems-native|backend-distributed|frontend-product|none)"
        exit 2
    }
}

$AgyBin = if (-not [string]::IsNullOrWhiteSpace($env:AGY_BIN)) { $env:AGY_BIN } else { 'agy' }

$AgyArgs = [System.Collections.Generic.List[string]]::new()
$AgyArgs.Add('--model')
$AgyArgs.Add($Model)
$AgyArgs.Add('--mode')
$AgyArgs.Add($Mode)
if (-not [string]::IsNullOrWhiteSpace($Effort)) {
    $AgyArgs.Add('--effort')
    $AgyArgs.Add($Effort)
}

$AbsRefDirs = [System.Collections.Generic.List[string]]::new()
foreach ($d in $Ref) {
    if ([string]::IsNullOrWhiteSpace($d)) { continue }
    $absD = Resolve-RealPath $d
    if (-not (Test-Path -LiteralPath $absD -PathType Container)) {
        Write-Error "-Ref directory not found: $absD"
        exit 1
    }
    $AbsRefDirs.Add($absD)
    $AgyArgs.Add('--add-dir')
    $AgyArgs.Add($absD)
}

$RefJson = ConvertTo-JsonArray -Items $AbsRefDirs.ToArray()
$VerifyJson = ConvertTo-JsonArray -Items $VerifyCmd
$AutoCommitBool = if ($AutoCommit.IsPresent) { 'true' } else { 'false' }
$RedFirstBool = if ($NoRedFirst.IsPresent) { 'false' } else { 'true' }

$ExtrasLines = [System.Collections.Generic.List[string]]::new()
if ($TrackCode -eq 'C') {
    $ExtrasLines.Add("- verify_commands: $VerifyJson")
    $ExtrasLines.Add("- max_rounds_per_lot: $MaxRounds")
    $ExtrasLines.Add("- verify_red_first: $RedFirstBool")
    $ExtrasLines.Add("- auto_commit: $AutoCommitBool")
    $ExtrasLines.Add("- cross_model_critic: $(ConvertTo-Json -InputObject $CrossCritic) (policy: `"$CrossPolicy`")")
    $ExtrasLines.Add("- resume_ledger_path: $(ConvertTo-Json -InputObject $ResumeLedger)")
} elseif ($TrackCode -eq 'D') {
    $ExtrasLines.Add("- max_design_rounds: $MaxRounds")
    $ExtrasLines.Add("- cross_model_critic: $(ConvertTo-Json -InputObject $CrossCritic)")
} elseif ($TrackCode -eq 'A') {
    $ExtrasLines.Add("- verify_commands: $VerifyJson")
    $ExtrasLines.Add("- cross_model_critic: $(ConvertTo-Json -InputObject $CrossCritic)")
}
$ExtrasBlock = if ($ExtrasLines.Count -gt 0) { ($ExtrasLines -join "`n") + "`n" } else { '' }

$ObjectiveBlock = if (-not [string]::IsNullOrWhiteSpace($GoalText)) {
    "`nObjectif / Contexte fourni :`n$GoalText`n"
} else {
    ''
}

$WorkflowJson = ConvertTo-Json -InputObject $WorkflowScript
$SpecJson = ConvertTo-Json -InputObject $SpecPath
$BaseJson = ConvertTo-Json -InputObject $Base
$HandoffJson = ConvertTo-Json -InputObject $Handoff

$Prompt = @"
/boost
Active et applique integralement le skill ``deep-solve`` ($TrackLabel, Tier $Tier).
Respecte strictement les 5 Gates bloquantes, les 6 invariants anti-complexite et l'etiquetage epistemique (``verifie`` / ``confirme`` / ``a confirmer``).

Parametres de session :
- track: "$TrackCode"
- tier: $Tier
- language: "$Lang"
- base_ref: $BaseJson
- handoff_path: $HandoffJson
- spec_path: $SpecJson
- reference_dirs: $RefJson
$DomainLine
$ExtrasBlock- workflow_script: $WorkflowJson
$ObjectiveBlock
Rappels obligatoires :
- Ne cree aucun ledger ni fichier temporaire dans le depot Git cible (les ledgers vivent exclusivement hors-depot dans ``scratch/``).
- Effectue personnellement le recontrole direct ``read_file`` de bout en bout sur tous les points critiques/bloquants avant de conclure.
- Redige le livrable sec et factuel selon ``references/templates.md``.
"@

if ($DryRun) {
    Write-Host '=== DRY RUN ==='
    Write-Host "CWD: $RepoDir"
    $cmdParts = @((Format-QuotedArg $AgyBin)) + ($AgyArgs | ForEach-Object { Format-QuotedArg $_ })
    if (-not [string]::IsNullOrWhiteSpace($OutFile)) {
        Write-Host ("CMD: " + ($cmdParts -join ' ') + " -p <PROMPT> > " + (Format-QuotedArg $OutFile))
    } else {
        Write-Host ("CMD: " + ($cmdParts -join ' ') + ' -i <PROMPT>')
    }
    Write-Host '--- PROMPT ---'
    Write-Host $Prompt
    exit 0
}

Push-Location -LiteralPath $RepoDir
try {
    if (-not [string]::IsNullOrWhiteSpace($OutFile)) {
        $outDir = Split-Path -Parent $OutFile
        if (-not [string]::IsNullOrWhiteSpace($outDir) -and -not (Test-Path -LiteralPath $outDir)) {
            New-Item -ItemType Directory -Path $outDir -Force | Out-Null
        }
        $AgyArgs.Add('-p')
        $AgyArgs.Add($Prompt)
        $outputLines = & $AgyBin @AgyArgs
        $rc = $LASTEXITCODE
        $utf8NoBom = [System.Text.UTF8Encoding]::new($false)
        [System.IO.File]::WriteAllText($OutFile, (($outputLines -join "`n") + "`n"), $utf8NoBom)
        if ($rc -ne 0) {
            exit $rc
        }
        Write-Host "Deep Solve output written to $OutFile"
    } else {
        $AgyArgs.Add('-i')
        $AgyArgs.Add($Prompt)
        & $AgyBin @AgyArgs
        exit $LASTEXITCODE
    }
} finally {
    Pop-Location
}
