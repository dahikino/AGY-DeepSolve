<div align="center">

# AGY-DeepSolve

### Evidence-Gated Engineering, Autonomous Multi-Lot Campaigns & Adversarial Audits for Antigravity (`agy`)

**A stack-agnostic Agent Skill, `run_workflow` convergence engine, and cross-platform CLI for hard architecture, root-cause investigation, hands-free multi-lot implementation, and high-accuracy codebase audits.**

[![License: MIT](https://img.shields.io/badge/License-MIT-0f172a.svg?style=flat-square)](./LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-0%20External-166534.svg?style=flat-square)](#quick-install-linux-macos--windows)
[![Platforms](https://img.shields.io/badge/OS-Linux%20%7C%20macOS%20%7C%20Windows-0f766e.svg?style=flat-square)](#quick-install-linux-macos--windows)
[![Workflow Engine](https://img.shields.io/badge/Engine-agy%20run__workflow-1d4ed8.svg?style=flat-square)](#the-5-tracks)
[![Tracks](https://img.shields.io/badge/Tracks-Design%20%7C%20Campaign%20%7C%20Build%20%7C%20Investigate%20%7C%20Audit-334155.svg?style=flat-square)](#the-5-tracks)

[Why AGY-DeepSolve](#why-agy-deepsolve) · [The 6 Invariants](#the-6-anti-complexity-invariants) · [The 5 Tracks](#the-5-tracks) · [Architecture](#how-the-convergence-engine-works) · [Quick Install](#quick-install-linux-macos--windows) · [Daily Usage](#daily-usage) · [Repository Layout](#repository-layout)

</div>

---

## Why AGY-DeepSolve?

Hard engineering problems break along two predictable failure modes:

1. **Design Bloat (Upstream)**: Stacking attractive ideas without making exclusions ("let's keep both"), hiding contradictions between subsystems, and locking unmeasured claims or unchecked calculations into a baseline spec.
2. **Implementation Drift (Downstream)**: Massive big-bang diffs that fix 40 items while silently introducing 20 critical regressions, circular client+mock edits where green tests hide broken wire contracts, second-order next-command corruptions, tautological tests, and tedious manual lot-by-lot babysitting.

**AGY-DeepSolve** encodes strict engineering discipline directly into **executable `run_workflow` convergence loops** for Antigravity (`agy`):

- **Hands-free multi-lot campaigns (`Track C`)**: give one high-level objective (or an ADR / audit report) and let the workflow handle lot decomposition, adversarial plan critique, fresh-context sequential lot execution, deterministic red-test-first proof, closed `Code -> Test -> Stateless Review/Contradicteur -> Fix` convergence, and resumable off-repo ledgers.
- **High-accuracy prior audits (`Track A`)**: 5-phase read-only pipeline featuring deterministic prod+mock circularity detection, 100% repo zone partitioning, transversal test/wiring auditors, parallel **Devil's Advocate falsifiers** that eliminate false positives before writing the report, and Track-C-ready remediation lots.
- **Closed-loop design (`Track D`)**: 3 genuinely distinct options with mandatory exclusions, Hypothesis Registry with pre-declared thresholds, automatic Python execution of quantitative/layout verification scripts, and stateless EGM Goldfish jury rounds.
- **Optional cross-family Contradicteur**: run an independent second model family (for example, `claude-opus-5-5-high` challenging a `gemini-4-neon-xhigh` lead, or vice versa) concurrently in fail-closed read-only mode to eliminate correlated blind spots.
- **Zero repo pollution**: every working ledger lives off-repo in `scratch/`, never inside target Git repositories.

---

## The 6 Anti-Complexity Invariants

| # | Invariant | Mechanism Enforced |
| :- | :--- | :--- |
| **1** | **Every Decision Must Exclude** | Zero "both" compromises. Every locked decision states `Choice`, `Excludes`, `Dependencies`, and `Reopen condition`. |
| **2** | **No Unproven Claim in Baseline** | Unmeasured performance/scaling claims move to a **Hypothesis Registry** `(Hn, Measurement, Pre-declared Threshold, Fallback)`. Quantitative/layout claims are checked by executable Python scripts, never mental math. |
| **3** | **Verifiability Constrains Design** | Failure model and reference oracle are defined *before* coding; designs that resist deterministic verification are simplified. |
| **4** | **Prove the Test Can Fail** | External-truth oracle / red test runs **first** (verified non-zero exit in Python before production edits) or an intentional fault is injected. Circular mocks and test gaming are blocked. |
| **5** | **Small Coupled Lots, Automated Sequentially** | Work is sliced into locked lots of 3–5 coupled changes max (`scope_in` / `scope_out`), executed sequentially with fresh context per lot (`Track C`) instead of uncoordinated parallel edits on coupled state. |
| **6** | **Direct Lead Verification & Epistemic Tags** | Subagent outputs, mocks, and `HANDOFF.md` docs are untrusted hypotheses. Load-bearing findings carry strict tags: `vérifié` (`verified`), `confirmé` (`confirmed`), or `à confirmer` (`to confirm` + exact missing probe). |

---

## The 5 Tracks

All five tracks share the **5 Blocking Gates** (`Scope & Contract` -> `Evidence & Ground Truth` -> `Divergence & Adversarial Attack` -> `Controlled Execution` -> `Convergence & Honest Closure`) and **3 Effort Tiers** (`Tier 1` solo fast-deep, `Tier 2` adversarial pair, `Tier 3` full `run_workflow` orchestration).

| Track | Purpose | Workflow Script | Key Output |
| :--- | :--- | :--- | :--- |
| **`D` — Design** | System architecture, RFC/ADR, format/schema design, risky migrations | [`deep_design_workflow.py`](./skills/deep-solve/scripts/deep_design_workflow.py) | Converged Baseline/ADR + Hypothesis Registry + Track-C-ready `lot_plan` |
| **`C` — Campaign** | **Hands-free multi-lot delivery** (auto-lotissement + closed loop per lot) | [`deep_campaign_workflow.py`](./skills/deep-solve/scripts/deep_campaign_workflow.py) | Verified code + off-repo resumable ledger + cross-lot integration audit |
| **`B` — Build** | Single bounded lot (3–5 coupled changes) with hostile pre-commit diff gate | [`deep_verify_diff_workflow.py`](./skills/deep-solve/scripts/deep_verify_diff_workflow.py) | Verified lot diff + test-integrity audit |
| **`I` — Investigate** | Elusive bugs, state corruption, races, performance cliffs | [`deep_investigate_workflow.py`](./skills/deep-solve/scripts/deep_investigate_workflow.py) | Competing hypotheses falsified in parallel + minimal deterministic reproducer |
| **`A` — Audit** | High-accuracy prior codebase audit & handoff falsification | [`zone_audit_workflow.py`](./skills/deep-solve/scripts/zone_audit_workflow.py) | False-positive-purged audit report + Track-C-ready `remediation_lots` |

---

## How the Convergence Engine Works

```mermaid
flowchart TD
    IN["Objective / ADR / Audit Report\n+ External Refs (--ref)"] --> P0["Phase 0: Auto-Lotissement\n& Stateless Plan Contradicteurs\n(egm-zoom-out, egm-design, egm-implementation-readiness)"]
    P0 --> CB{"Irreducible\nUser Decisions?"}
    CB -- "Yes" --> HALT0["Halt Before Coding\nSave Off-Repo Ledger -> ask_question"]
    CB -- "No / Resumed" --> LOT["Next Lot Lk (Fresh Context)\nGit Tree Snapshot (Isolated Diff)"]
    LOT --> RED["Phase A: Sibling Sweep + Red Test First\nPython verifies non-zero exit"]
    RED --> CODE["Phase B: Canonical Production Implementation\n(Locked Scope IN / OUT)"]
    CODE --> DET["Deterministic Gate (Python)\nfmt / strict lint / full tests + Stagnation Detector"]
    DET -- "Fail" --> FIX["Stateful Implementer Fixes Root Cause\n(Test Weakening Forbidden)"]
    FIX --> DET
    DET -- "Green" --> JURY["Parallel Stateless Review + Contradicteur Jury\negm-codebase-details · egm-design · Contradicteur\n(+ Optional Cross-Family Model)"]
    JURY -- "BLOCK (round < max)" --> FIX
    JURY -- "BLOCK (max rounds)" --> HALTK["Circuit Breaker: Halt Cleanly\nSave Resumable Off-Repo Ledger"]
    JURY -- "PASS" --> SAVE["Checkpoint Ledger (+ Optional Safe Auto-Commit)\nDestroy Lot Context (del implementer)"]
    SAVE --> MORE{"More Lots?"}
    MORE -- "Yes" --> LOT
    MORE -- "No" --> FINAL["Phase 2: Cross-Lot Integration Audit\n+ Lead Direct read_file Sign-Off"]
```

### Seamless Pipelines (`Track D -> Track C` and `Track A -> Track C`)
Both `deep_design_workflow.py` (`synthesis.lot_plan`) and `zone_audit_workflow.py` (`final.remediation_lots`) emit lots matching the **exact 1:1 schema** consumed by `deep_campaign_workflow.py` (`supplied_lots`), eliminating manual lot rewriting.

---

## Quick Install (Linux, macOS & Windows)

### Prerequisites
- [Antigravity CLI (`agy`)](https://antigravity.google/)
- Python 3.8+ (for `run_workflow` scripts)
- Node.js 18+ (for the zero-dependency cross-platform installer)
- Optional (recommended for stateless Goldfish reviewers): the `egm` plugin installed in `agy` (`egm-zoom-out`, `egm-design`, `egm-codebase-details`, `egm-inventive-catalyst`, `egm-implementation-readiness`).

### Linux & macOS
```bash
git clone https://github.com/dahikino/AGY-DeepSolve.git
cd AGY-DeepSolve
./install.sh --all
# Or install specifically for Antigravity + CLI launcher:
node install.mjs --antigravity
```

### Windows (PowerShell 5.1 or PowerShell 7)
```powershell
git clone https://github.com/dahikino/AGY-DeepSolve.git
cd AGY-DeepSolve
.\install.ps1 --all
# Uses NTFS junctions (no Admin or Developer Mode required) with automatic copy fallback.
# Installs deep-solve.cmd and deep-solve.ps1 into %USERPROFILE%\.local\bin\
```

If `%USERPROFILE%\.local\bin` is not yet on your Windows user `PATH`, add it once:
```powershell
[Environment]::SetEnvironmentVariable("Path", $env:Path + ";$env:USERPROFILE\.local\bin", "User")
```

### Installer Options
```bash
node install.mjs --all [--copy]            # All detected global skill directories + CLI launcher
node install.mjs --antigravity             # ~/.gemini/config/skills/deep-solve + CLI launcher
node install.mjs --project /path/to/repo   # Project-local .agents/skills/deep-solve (no global CLI)
node install.mjs --no-cli --antigravity    # Skill only, skip ~/.local/bin
node install.mjs --dry-run --all           # Preview actions without modifying files
node install.mjs --uninstall --all         # Remove installed links/copies and CLI launcher
```

---

## Daily Usage

### 1. Inside an Interactive `agy` Session
- **Design**: *"Use `deep-solve` in Track D Tier 3 to design..."* (pairs well with `/grill-me` upfront).
- **Hands-Free Multi-Lot Delivery**: *"Use `deep-solve` in Track C (with `cross_model_critic: "claude-opus-5-5-high"`) to implement..."* (pairs well with `/goal` or `/boost`).
- **Root-Cause Investigation**: *"Use `deep-solve` in Track I Tier 2 on this failure: ..."*
- **Prior Audit**: *"Use `deep-solve` in Track A Tier 3 against `base_ref` and `HANDOFF.md`."*

### 2. From the Terminal (`deep-solve` CLI)

#### Linux & macOS
```bash
# High-accuracy 5-phase prior audit (read-only) with external reference + cross-family Contradicteur
deep-solve --track audit --repo . \
  --base HEAD~15 --handoff HANDOFF.md \
  --ref /path/to/upstream-spec \
  --cross-critic claude-opus-5-5-high \
  --verify-cmd "cargo test --workspace" \
  --out /tmp/prior_audit.md

# Hands-free multi-lot remediation campaign fed directly by the audit report
deep-solve --track campaign --repo . \
  --spec /tmp/prior_audit.md \
  --ref /path/to/upstream-spec \
  --cross-critic claude-opus-5-5-high \
  --auto-commit \
  --goal "Remediate all verified critical and major findings"

# Closed-loop architectural design with executable quantitative checks
deep-solve --track design --repo . --domain systems-native \
  --cross-critic claude-opus-5-5-high --max-rounds 3 \
  --goal "Design crash-consistent replication protocol v1"

# Resume an interrupted or user-arbitrated campaign at the exact next unfinished lot
deep-solve --track campaign --repo . \
  --resume ~/.gemini/antigravity-cli/brain/<conv-id>/scratch/deep-solve-campaign-<id>.json
```

#### Windows (PowerShell or `cmd.exe`)
```powershell
# Preview resolved command and prompt without launching agy
deep-solve -Track audit -Repo . -DryRun

# Prior audit (read-only, UTF-8 output)
deep-solve -Track audit -Repo . -Base HEAD~15 -Handoff HANDOFF.md `
  -Ref C:\refs\upstream-spec -CrossCritic claude-opus-5-5-high `
  -VerifyCmd "cargo test --workspace" -Out C:\temp\prior_audit.md

# Autonomous multi-lot campaign
deep-solve -Track campaign -Repo . -Spec C:\temp\prior_audit.md `
  -Ref C:\refs\upstream-spec -CrossCritic claude-opus-5-5-high -AutoCommit `
  -Goal "Remediate all verified critical and major findings"
```

*(Set `AGY_BIN` / `$env:AGY_BIN` to point to a custom wrapper binary if needed.)*

### 3. Using Without Antigravity (`PORTABLE_PROMPT.md`)
See [`PORTABLE_PROMPT.md`](./PORTABLE_PROMPT.md) for a standalone copy-paste methodology prompt that brings the 5 Gates, 6 Anti-Complexity Invariants, and 7 Universal Attack Axes to any chat or coding tool.

---

## Repository Layout

```text
AGY-DeepSolve/
├── install.mjs                                    # Cross-platform zero-dependency installer
├── install.sh                                     # Linux/macOS installer wrapper
├── install.ps1                                    # Windows PowerShell installer wrapper
├── PORTABLE_PROMPT.md                             # Standalone prompt for non-skill environments
├── LICENSE                                        # MIT License
└── skills/
    └── deep-solve/
        ├── SKILL.md                               # Concise router (<80 lines, progressive disclosure)
        ├── references/
        │   ├── tracks.md                          # Playbooks for Tracks D, C, B, I, A & agy patterns
        │   ├── universal-attack-axes.md           # 7 stack-agnostic adversarial axes + spec scripts
        │   ├── templates.md                       # Dry templates (ADR, Root-Cause, Lot, Audit, Ledger)
        │   └── domain-packs/                      # Loaded on demand (<= 1 per project)
        │       ├── systems-native.md
        │       ├── backend-distributed.md
        │       └── frontend-product.md
        └── scripts/
            ├── deep_campaign_workflow.py          # Track C: autonomous multi-lot convergence engine
            ├── deep_design_workflow.py            # Track D: closed design loop + spec script runner
            ├── deep_investigate_workflow.py       # Track I: parallel hypothesis falsification
            ├── deep_verify_diff_workflow.py       # Track B: hostile pre-commit diff & test gate
            ├── zone_audit_workflow.py             # Track A: 5-phase audit + false-positive falsifiers
            ├── run_deep_solve.sh                  # Linux/macOS CLI launcher
            ├── run_deep_solve.ps1                 # Windows PowerShell 5.1 / 7 CLI launcher
            └── deep-solve.cmd                     # Windows CMD / PowerShell shim
```

---

## License

MIT License — see [`LICENSE`](./LICENSE).
