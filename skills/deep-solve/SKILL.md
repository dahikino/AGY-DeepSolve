---
name: deep-solve
description: >-
  Generic high-rigor problem-solving skill for hard design, architecture,
  root-cause investigation, autonomous multi-lot implementation campaigns
  (closed code/test/review/contradicteur loop), and adversarial audits.
  Enforces 5 evidence-gated stages, 6 anti-complexity invariants, 3 effort
  tiers, deterministic Python/shell gates, stateless EGM + optional
  cross-family Contradicteur loops, and resumable off-repo ledgers. Activate
  for hard design/architecture, elusive bugs, multi-lot implementations, or
  deep audits. Do NOT activate for trivial localized edits or simple Q&A.
---

# Deep Solve — Evidence-Gated Engineering & Autonomous Convergence

Prevents **design bloat** (stacking ideas without exclusions, unverified claims in baseline) and **implementation drift** (big-bang diffs, circular mocks, second-order regressions, manual lot babysitting) through closed `Code -> Deterministic Test -> Stateless Contradicteur -> Fix` loops.

---

## 1. Triage First (Track × Tier)

Classify **before** planning or spawning agents. Pick the lightest Tier that preserves rigor.

| Track | Use When | Primary Workflow / Reference |
| :--- | :--- | :--- |
| **`D` — Design** | System architecture, RFC/ADR, schema/format design, risky migration | [`tracks.md`](./references/tracks.md#track-d--deep-design--architecture) · [`deep_design_workflow.py`](./scripts/deep_design_workflow.py) |
| **`C` — Campaign** | **Hands-free multi-lot delivery** (auto-plan + sequential lots + closed loop) | [`tracks.md`](./references/tracks.md#track-c--autonomous-multi-lot-campaign-hands-free) · [`deep_campaign_workflow.py`](./scripts/deep_campaign_workflow.py) |
| **`B` — Build** | Single locked lot (3–5 coupled changes max) with hostile diff gate | [`tracks.md`](./references/tracks.md#track-b--deep-build--small-batch-implementation) · [`deep_verify_diff_workflow.py`](./scripts/deep_verify_diff_workflow.py) |
| **`I` — Investigate** | Elusive bugs, state corruption, races, perf cliffs (falsification) | [`tracks.md`](./references/tracks.md#track-i--deep-investigation--root-cause-analysis) · [`deep_investigate_workflow.py`](./scripts/deep_investigate_workflow.py) |
| **`A` — Audit** | Full repo audit, post-wave review, PR/handoff falsification | [`tracks.md`](./references/tracks.md#track-a--deep-audit--remediation) · [`zone_audit_workflow.py`](./scripts/zone_audit_workflow.py) |

| Tier | Scope Trigger | Execution Mode |
| :--- | :--- | :--- |
| **Tier 1 — Fast Deep** | Hard but localized (1–3 modules) | Lead alone executes all 5 Gates in context (0 subagents). |
| **Tier 2 — Adversarial Pair** | Feature design, single lot, subtle bug | Lead runs Gates 1–2 & 4; targeted stateless `egm-*` critics in Gate 3/5. |
| **Tier 3 — Autonomous Engine** | Full architecture, multi-lot delivery (`Track C`), deep bug, full audit | `run_workflow` closed convergence loop + fresh context per lot + off-repo ledger + optional cross-family Contradicteur (`Gemini ↔ Claude`). |

---

## 2. The 6 Non-Negotiable Anti-Complexity Invariants

1. **Every Decision Must Exclude**: Never accept "both". Every locked decision states `Choice`, `Excludes`, `Dependencies`, and `Reopen condition`.
2. **No Unproven Claim in Baseline**: Unmeasured claims move to the **Hypothesis Registry** (`Hn | Hypothesis | Measurement | Pre-declared Threshold | Fallback`). Every quantitative/layout claim in a design is checked by an **executable script**, never mental math.
3. **Verifiability Constrains Design**: Define failure model & oracle *before* coding; simplify any design you cannot verify deterministically.
4. **Prove the Test Can Fail**: Run external-truth oracle/red test **first** (verified non-zero exit before production edits) or inject an intentional fault. Reject circular mocks and test gaming.
5. **Small Coupled Lots, Automated Sequentially**: Split multi-part work into locked **Lots of 3–5 coupled changes max** (`IN`/`OUT`). Never run uncoordinated `/swarm` on coupled state; use **`Track C`** (`deep_campaign_workflow.py`) so `agy` handles lot planning, fresh-context sequential execution, deterministic testing, and Contradicteur convergence automatically.
6. **Direct Lead Verification & Strict Epistemic Hygiene**: Subagents, docs, and `HANDOFF.md` are untrusted hypotheses. Lead personally `read_file`s critical paths end-to-end before concluding, tagging claims strictly:
   - **`vérifié`** (`verified`): read end-to-end or executed directly by Lead (`file:line` / command output).
   - **`confirmé`** (`confirmed`): complete path established by specialist agent with `file:line`.
   - **`à confirmer`** (`to confirm`): depends on unverified external system/runtime — state exact missing probe.

---

## 3. The 5 Blocking Gates

1. **Gate 1 — Scope & Contract**: Real problem, Hard Constraints, Invariants, Non-Goals, Executable Acceptance Criteria, Zoom-Out simplicity check, Blocking Unknowns.
2. **Gate 2 — Evidence & Ground Truth**: Read real source, external refs (`--add-dir`), run read-only probes; load **at most one** pack from [`references/domain-packs/`](./references/domain-packs/).
3. **Gate 3 — Divergence & Adversarial Attack**: Load [`references/universal-attack-axes.md`](./references/universal-attack-axes.md); attack options/hypotheses/lot plan via stateless `egm-*` (+ optional cross-family Contradicteur); escalate irreducible one-way trade-offs via `ask_question`.
4. **Gate 4 — Controlled Execution**: Locked `IN`/`OUT` lot scope, explicit Ownership Mode, red-test/fault-injection proof first, canonical sibling-unified implementation (automated across all lots in `Track C`).
5. **Gate 5 — Convergence & Honest Closure**: Deterministic tests/lints green -> stateless Review + Contradicteur jury (`PASS` required, zero test weakening) -> cross-lot integration check -> Lead direct `read_file` verification -> dry deliverable ([`references/templates.md`](./references/templates.md)).

---

## 4. Hygiene & Asset Map

- **Zero Repo Pollution**: Ledgers live strictly off-repo (`<artifactDir>/scratch/` or `~/.gemini/antigravity-cli/scratch/deep-solve/`). Existing `deep-audit` remains intact.

| Asset | Path | Purpose |
| :--- | :--- | :--- |
| **Playbooks & `agy` Excellence Guide** | [`references/tracks.md`](./references/tracks.md) | Procedures for `D`, `C`, `B`, `I`, `A`, convergence loops, cross-model Contradicteur, resume |
| **7 Universal Attack Axes** | [`references/universal-attack-axes.md`](./references/universal-attack-axes.md) | Stack-agnostic adversarial checklist + executable spec checks |
| **Deliverable Templates** | [`references/templates.md`](./references/templates.md) | Dry templates for ADR, Root-Cause, Lot Card, Audit, Ledger |
| **Domain Packs (Load ≤ 1)** | [`references/domain-packs/`](./references/domain-packs/) | `systems-native.md`, `backend-distributed.md`, `frontend-product.md` |
| **Workflow Engines (`run_workflow`)** | [`scripts/`](./scripts/) | `deep_campaign_workflow.py`, `deep_design_workflow.py`, `deep_investigate_workflow.py`, `deep_verify_diff_workflow.py`, `zone_audit_workflow.py` |
| **CLI Launchers (`deep-solve`)** | [`run_deep_solve.sh`](./scripts/run_deep_solve.sh) · [`run_deep_solve.ps1`](./scripts/run_deep_solve.ps1) · [`deep-solve.cmd`](./scripts/deep-solve.cmd) | Fresh `agy` launcher (Linux/macOS & Windows PowerShell/CMD; installed in `~/.local/bin`) |
