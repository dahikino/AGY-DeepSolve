# Track Playbooks, Autonomous Campaigns & `agy` Excellence Guide

Load only the section matching the selected Track (`D`, `C`, `B`, `I`, or `A`). All tracks share the **5 Blocking Gates** and **6 Anti-Complexity Invariants** defined in [`SKILL.md`](../SKILL.md).

*(When invoking `run_workflow`, resolve `<skill_dir>` to this skill's installed absolute directory: `~/.gemini/config/skills/deep-solve` on Linux/macOS, or `%USERPROFILE%\.gemini\config\skills\deep-solve` on Windows.)*

---

## Track C — Autonomous Multi-Lot Campaign (Hands-Free)

**Goal**: Eliminate manual lot splitting (`prompt_lot1.txt..prompt_lotN.txt`) and manual sequential babysitting. Give ONE high-level objective (or an ADR/audit file from Track `D`/`A`), and let `deep_campaign_workflow.py` automatically plan, critique the plan, execute every lot sequentially with a **fresh context per lot**, enforce deterministic tests + red-test-first proof, run a closed **`Code -> Test -> Review -> Contradicteur -> Fix`** convergence loop, checkpoint-commit (optional), and verify cross-lot integration.

### How the Autonomous Engine Works
Invoke `run_workflow` with:
- `ScriptPath`: `"<skill_dir>/scripts/deep_campaign_workflow.py"`
- `Description`: `"Autonomous multi-lot campaign with closed code/test/contradicteur loops"`
- `Args`:
  ```json
  {
    "objective": "<high-level feature, refactor, or remediation goal>",
    "spec_path": "/optional/path/to/ADR-or-audit-report.md",
    "supplied_lots": [],
    "resume_ledger_path": "",
    "reference_dirs": ["/optional/external/ref"],
    "domain_pack_path": "/optional/path/to/domain-pack.md",
    "verify_commands": [],
    "post_lot_cmd": "",
    "max_rounds_per_lot": 3,
    "verify_red_first": true,
    "halt_on_open_decisions": true,
    "auto_commit": false,
    "require_clean_git": false,
    "cross_model_critic": "",
    "cross_model_policy": "high",
    "language": "fr"
  }
  ```

### Built-In Safety & Convergence Mechanics
1. **Phase 0 — Auto-Lotissement & Adversarial Plan Critique**:
   - Reads the codebase and slices the work into ordered coupled lots (`L1..Lk`, 3–5 coupled changes max each).
   - Launches 3 stateless Plan Contradicteurs (`egm-zoom-out`, `egm-design`, `egm-implementation-readiness`) in parallel to attack dependency order, coupled state splits, and missing exit oracles, then refines the plan automatically.
   - **Pre-Code Circuit Breaker**: If genuine one-way product trade-offs (`irreducible_user_decisions`) exist and `halt_on_open_decisions=true`, stops *before touching code*, writes the off-repo ledger, so the Lead asks the user ONCE via `ask_question` and resumes with `resume_ledger_path`.
2. **Phase 1 — Fresh-Context Sequential Lot Pipeline (Zero Context Rot)**:
   - Each lot runs with a **brand-new stateful `implementer`** (destroyed via `del implementer` when the lot closes).
   - **Deterministic Red-Test-First**: Python actually executes `red_test_cmd` *before* production edits and verifies non-zero exit (retrying if the test passed green tautologically).
   - **Closed Convergence Loop (`1..max_rounds_per_lot`)**:
     - *Deterministic Gate (Python)*: Executes `verify_commands` (auto-detected from `ci/verifier.sh`, `Cargo.toml`, `package.json`, `go.mod`, `pyproject.toml` if omitted). Includes a **stagnation detector** (hashes failure signatures to stop blind flailing).
     - *Stateless Review + Contradicteur Jury*: Captures exact `git diff <lot_start_sha>` in Python and dispatches `egm-codebase-details` + `egm-design` + a ruthless `contradicteur` (specifically hunting **test gaming / weakened assertions / circular mocks**), plus optional **cross-family model Contradicteur** (`cross_model_critic`, e.g., `claude-opus-5-5-high` when Lead is `gemini-4-neon-xhigh`).
     - *Fix & Re-Verify*: Any `BLOCK` returns exact `file:line` blockers to the stateful `implementer` until `PASS`.
   - **Non-Convergence Circuit Breaker**: If a lot does not converge within `max_rounds_per_lot`, the pipeline **halts immediately** (never builds Lot $k+1$ on broken state) and saves full diagnostics to the off-repo JSON+Markdown ledger for clean inspection or `--resume`.
   - **Fail-Closed `auto_commit`**: Automatically disables itself if the repo had pre-existing dirty files, refuses to commit if any forbidden agent/config path appears in `git status`, and enforces zero AI authorship mentions.
3. **Phase 2 — Post-Campaign Cross-Lot Integration Contradicteur**:
   - Audits the cumulative diff across ALL lots specifically for inter-lot regressions + re-runs the full verification suite + outputs `top_paths_for_lead_verification` for mandatory Lead direct `read_file` sign-off.

### Chaining `Track D -> Track C` (Zero Manual Handoff)
`deep_design_workflow.py` emits `synthesis.lot_plan` in the **exact schema** accepted by `deep_campaign_workflow.py`'s `supplied_lots` argument. Once the user approves the Track `D` Baseline/ADR, pass `lot_plan` straight into `supplied_lots` (with `halt_on_open_decisions: false`) for immediate hands-free execution.

---

## `agy` Excellence Operating Patterns

Use these native `agy` patterns to maximize quality on hard problems:

1. **Cross-Family Contradicteur (`Gemini ↔ Claude`)**:
   - Models from the same family share correlated blind spots. Pass `"cross_model_critic": "claude-opus-5-5-high"` (when Lead is `gemini-4-neon-xhigh`, or vice versa) in `Track D` or `Track C` (`--cross-critic claude-opus-5-5-high`). The workflow runs the second model concurrently via `agy --mode plan --output-format json --json-schema ...` in fail-closed mode.
2. **Right Tool for Right Parallelism**:
   - **Coupled state machines / sequential lots** -> ALWAYS `Track C` (`deep_campaign_workflow.py`, sequential fresh-context lots). NEVER uncoordinated `/swarm`.
   - **Read-only breadth (audits, design jury, hypothesis falsification)** -> `run_workflow` `parallel(...)` with stateless `egm-*` agents and strict JSON schemas.
   - **Risky technical unknown** -> isolated throwaway `workspace="branch"` spike before locking a one-way door.
3. **Slash-Command & CLI Synergy**:
   - Start ambiguous projects with `/grill-me` (sharpens Gate 1 & Non-Goals) -> then launch `Track D` or `Track C`.
   - Wrap long autonomous `Track C` sessions with `/goal` or launch via `deep-solve --track campaign ...` (optionally with `agy --remote-control` to monitor progress remotely).
   - Use `/boost` during interactive Tier 1/2 deep work.

---

## Track D — Deep Design & Architecture

**Goal**: Produce a sharp, falsifiable, implementation-ready Baseline / ADR with zero "both" compromises, zero unverified calculations, and a dependency-ordered Lot Plan (`L1..Lk`) ready for Track `B`.

**Workspace mode**: Read-only (except executable verification scripts run in `<artifactDir>/scratch/` or isolated `workspace="branch"` spikes).

### Procedure
1. **Gate 1 (Scope & Non-Goals)**:
   - Define target workload/users, hard constraints, invariants, explicit **Non-Goals** (what v0 refuses to build), and executable success criteria.
   - Identify the **validation / failure model** upfront: what oracle, simulator, or test harness will prove this design holds?
2. **Gate 2 (Ground Truth)**:
   - Read existing repo architecture, interfaces, manifests, and external references (`--add-dir`).
   - Load at most one matching pack from [`domain-packs/`](./domain-packs/).
   - Separate observed facts (`vérifié`) from unknowns requiring probes.
3. **Gate 3 (Divergence & Hostile Jury)**:
   - **Tier 1**: Lead drafts 2–3 genuinely distinct options (`baseline_minimal`, `recommended`, `alternative`), runs a self-audit against all 7 axes in [`universal-attack-axes.md`](./universal-attack-axes.md), and verifies every calculation/layout via a short Python/compiler script.
   - **Tier 2**: Lead drafts 2–3 options and invokes `egm-zoom-out` + `egm-design` (+ `egm-codebase-details` on an existing repo, or `egm-inventive-catalyst` on an architectural contradiction) in parallel read-only mode.
   - **Tier 3 (Closed Design Convergence Loop)**: Run `run_workflow` with:
     - `ScriptPath`: `"<skill_dir>/scripts/deep_design_workflow.py"`
     - `Args`:
       ```json
       {
         "problem": "<crisp problem statement>",
         "constraints": ["<hard constraint 1>"],
         "invariants": ["<invariant 1>"],
         "non_goals": ["<explicit non-goal 1>"],
         "reference_dirs": ["/optional/external/ref"],
         "domain_pack_path": "/optional/path/to/domain-pack.md",
         "existing_spec_path": "/optional/existing/spec.md",
         "max_design_rounds": 2,
         "cross_model_critic": "",
         "language": "fr"
       }
       ```
     *(Runs up to `max_design_rounds` closed iterations: Architect -> deterministic Python execution of `verification_script_py` -> 5 stateless `egm-*` critics + optional cross-family Contradicteur -> revise until 0 blockers, then emits `lot_plan` directly compatible with `Track C`.)*
   - **Mandatory Lead Re-Verification**: Personally `read_file` every critical codebase citation and verify every quantitative claim (memory, layout offsets, complexity bounds, latency budgets) by running a real script (e.g., `python3` calculation check or compiler layout test).
   - **Spike Rule**: If a one-way door depends on an unverified technical assumption (e.g., library behavior, OS syscall, serialization layout, throughput floor), test it via a throwaway isolated experiment (`workspace="branch"` or temporary scratch test) *before* locking the decision.
   - **Arbitration**: Present irreducible trade-offs (with explicit exclusions and costs) via `ask_question`.
4. **Gate 4–5 (Freeze & Handoff to Track B)**:
   - Output the **Baseline / ADR** using [`templates.md`](./templates.md#1-track-d--baseline--adr-template).
   - Verify:
     - Every locked decision has a non-empty **`Excludes`** column (zero "both").
     - Every unproven claim lives in the **Hypothesis Registry** (`Hn`, measurement, pre-declared threshold, fallback).
     - Cross-branch dependency graph explicitly includes the **Validation / Oracle** branch.
     - Work is sliced into **Lots `L1..Lk`** (3–5 coupled changes max each, dependency-ordered) ready for Track `B`.

---

## Track I — Deep Investigation & Root-Cause Analysis

**Goal**: Prove the exact causal chain of a hard bug, corruption, race, or performance cliff through **falsification** rather than confirmation bias, and deliver a minimal deterministic reproducer + safe fix plan.

**Workspace mode**: Read-only during Gates 1–3 (experiments/repros run cleanly without leaving dirty state in the repo).

### Procedure
1. **Gate 1 (Symptom & Boundaries)**:
   - Record exact symptoms, environment (OS, versions, flags, data shape), regression window (last known good vs first bad commit if applicable), and what *does* work (negative space).
2. **Gate 2 (Evidence Collection)**:
   - Inspect exact logs, stack traces, `git log` / `git diff`, and read the real execution path (`caller -> state -> I/O/wire -> replay/caller`). Never rely on summaries or error-message folklore.
3. **Gate 3 (Competing Hypotheses & Parallel Falsification)**:
   - Formulate **at least 3 mutually exclusive hypotheses** (`H1`, `H2`, `H3`, ...). For each, state a **discriminating prediction**: *"If `Hk` is true, checking X must yield A; if it yields B, `Hk` is refuted."*
   - **Tier 1**: Lead systematically tries to *disprove* each hypothesis in code/logs.
   - **Tier 2**: Lead invokes 2–3 read-only subagents (`research` or `egm-codebase-details`), each tasked with **falsifying** one hypothesis.
   - **Tier 3**: Run `run_workflow` with:
     - `ScriptPath`: `"<skill_dir>/scripts/deep_investigate_workflow.py"`
     - `Args`:
       ```json
       {
         "symptom": "<exact observed failure / anomaly>",
         "repro_info": "<known triggers, logs, env, OS>",
         "base_ref": "<optional last-known-good commit or empty>",
         "suspected_areas": ["optional/path1", "optional/path2"],
         "reference_dirs": ["/optional/external/ref"],
         "domain_pack_path": "/optional/path/to/domain-pack.md",
         "language": "fr"
       }
       ```
   - **Lead Re-Verification**: Personally read `file:line` along the surviving causal chain end-to-end; discard any candidate that fails direct inspection.
4. **Gate 4–5 (Minimal Reproducer & Handoff)**:
   - Prove the root cause with a **minimal deterministic reproducer** (failing test or diagnostic command) whenever feasible.
   - Run `git grep` across the entire workspace for **sibling sites** sharing the same bug pattern.
   - Deliver the **Root-Cause Dossier** ([`templates.md`](./templates.md#2-track-i--root-cause-dossier-template)), or transition directly into **Track B** to apply the verified fix.

---

## Track B — Deep Build & Small-Batch Implementation

**Goal**: Implement complex features, state machines, protocols, or multi-module refactors with zero big-bang regressions, zero circular mocks, and zero tautological tests.

### Hard Rules
- **Locked Lot Scope**: Maximum **3 to 5 coupled changes** per lot. Explicitly list `IN` and `OUT` scope before editing any file; do not touch out-of-scope lots.
- **No Uncoordinated `/swarm` on Coupled State**: Parallel editing (`workspace="branch"`) is allowed *only* when interface contracts are frozen and modules are strictly disjoint.
- **Explicit Ownership Mode**: Declare upfront whether the lot is:
  - **`Surgical`**: strictly minimal diff solving the target contract without drive-by refactors; or
  - **`Full Ownership`**: unify duplicated helpers, remove dead paths, and fix structural root causes within the lot boundary.

### Procedure (Per Lot)
1. **Gate 1–2 (Contract, External Truth & Sibling Sweep)**:
   - Freeze the Lot Card (acceptance criteria, `IN`/`OUT` scope, ownership mode).
   - Consult external specs/refs (`--add-dir`) *before* editing code.
   - Run `git grep` across the entire workspace to map every sibling call site, transport, subcommand, OS branch, and duplicated helper. Unify duplicates into one canonical helper.
2. **Gate 3 (Pre-Code Sanity Check — Tier 2/3)**:
   - On risky state-machine or schema changes, sanity-check the Lot contract with `egm-implementation-readiness` or `egm-design` before writing code.
3. **Gate 4 (Red Test / Fault Injection -> Production Fix)**:
   - **Protocol / external contract changes**: update the oracle/mock from external truth **first** and observe existing tests fail red before modifying production code.
   - **New state machine / engine invariants**: write failing property/integration tests (or inject at least 1 intentional fault into the engine and prove the harness catches it).
   - Implement cleanly: zero swallowed errors, fail-closed defaults, boundary-safe parsing/slicing, and verified **second-order transitions** (`op N -> flush/compact/restart -> op N+1`).
4. **Gate 5 (Hostile Diff Verification & CI Gate — Blocking)**:
   - Run formatter, strict linter (warnings as errors), and full relevant test suite locally.
   - **Tier 1**: Lead self-audits the full `git diff` against all 7 axes in [`universal-attack-axes.md`](./universal-attack-axes.md) and checks every new test for tautology.
   - **Tier 2**: Invoke `egm-codebase-details` + `egm-design` in read-only mode on the full `git diff`.
   - **Tier 3**: Run `run_workflow` with:
     - `ScriptPath`: `"<skill_dir>/scripts/deep_verify_diff_workflow.py"`
     - `Args`:
       ```json
       {
         "base_ref": "HEAD",
         "acceptance_criteria": ["<Gate 1 criterion 1>", "<Gate 1 criterion 2>"],
         "lot_scope_in": ["<allowed module/goal>"],
         "lot_scope_out": ["<forbidden lot/area>"],
         "reference_dirs": ["/optional/external/ref"],
         "domain_pack_path": "/optional/path/to/domain-pack.md",
         "language": "fr"
       }
       ```
   - Personally re-verify every blocker raised, fix all valid defects, re-run full validation (and multi-OS CI if applicable) to green **before** opening the next lot.

---

## Track A — Deep Audit & Remediation

**Goal**: Produce a high-accuracy, deep root-cause prior audit report (zero false positives, zero circular-mock illusions, zero surface symptom lists) ready to feed directly into **Track C** (`deep_campaign_workflow.py`).

**Workspace mode**: Strictly read-only during audit; switch to **Track C** (multi-lot autonomous campaign) or **Track B** (single lot) for remediation.

### Procedure (5-Phase High-Accuracy Audit)
1. **Gate 1–2 (Scope, Ground Truth & Deterministic Pre-Scan)**:
   - Mount every authoritative external reference (`--ref /path/to/spec-or-upstream`) via `--add-dir` *before* auditing — without external ground truth, wire/protocol assumptions remain `à confirmer`.
   - Treat `HANDOFF.md`, PR summaries, and comments as **untrusted claims to falsify**.
   - Select at most one matching pack from [`domain-packs/`](./domain-packs/).
2. **Gate 3 (5-Phase Multi-Zone + Transversal + False-Positive Falsification)**:
   - **Tier 1–2**: Manual zone sweep + targeted `egm-codebase-details` / `egm-design` + skeptical self-falsification on every candidate defect.
   - **Tier 3**: Run `run_workflow` with:
     - `ScriptPath`: `"<skill_dir>/scripts/zone_audit_workflow.py"`
     - `Args`:
       ```json
       {
         "base_ref": "<optional git base commit or empty>",
         "handoff_path": "<optional status/handoff file to falsify or empty>",
         "reference_dirs": ["/optional/external/ref"],
         "domain_pack_path": "/optional/path/to/domain-pack.md",
         "verify_commands": [],
         "cross_model_critic": "",
         "max_candidates_to_falsify": 16,
         "language": "fr",
         "zones": []
       }
       ```
     *(Executes: **Phase 0** deterministic git inventory + prod/mock circularity commit detector -> **Phase 1** 100% repo partitioning -> **Phase 2** parallel full-depth zones + 2 transversal auditors [Test/Mock Circularity + `egm-codebase-details` Wiring/Symmetry] -> **Phase 3** cross-zone root-cause integrator -> **Phase 4** parallel **Devil's Advocate Falsifiers** attempting to disprove every critical/major candidate + optional cross-family Contradicteur -> **Phase 5** verified compiler outputting Track-C-compatible `remediation_lots`.)*
3. **Gate 5 (Mandatory Lead Direct Re-Verification & Report)**:
   - Personally `read_file` end-to-end every surviving blocker in `top_paths_for_lead_verification`, verify every rejected false positive is genuinely safe, and tag every item strictly (`vérifié` / `confirmé` / `à confirmer`).
   - Format the final report using [`templates.md`](./templates.md#4-track-a--adversarial-audit-report-template).
   - **Direct Handoff to Track C**: Pass `final.remediation_lots` straight into `deep_campaign_workflow.py` (`supplied_lots`) — or save the report to `/tmp/audit.md` and pass `--spec /tmp/audit.md` to `deep-solve --track campaign`.

---

## Tier 3 Working Ledger Protocol (Off-Repo Only)

For multi-lot or long-horizon Tier 3 campaigns, maintain a single living ledger at:
`<artifactDir>/scratch/deep-solve-ledger.md`

- **NEVER** place the ledger inside the target repository (keeps `git status` 100% clean).
- Update the ledger at every Gate transition using the template in [`templates.md`](./templates.md#5-tier-3-working-ledger-template).
- Always record **falsified paths / rejected options** so subsequent turns or sessions never loop back into dead ends.

---

## Isolated Spike Protocol (`workspace="branch"`)

Use a throwaway spike whenever a one-way decision or root-cause hypothesis cannot be settled by reading code alone:
1. State the single binary question the spike must answer and the exact pass/fail threshold *before* writing code.
2. Execute the spike in an isolated `workspace="branch"` agent (via `run_workflow` or `invoke_subagent`) or in `<artifactDir>/scratch/`.
3. Record the observed output in the Hypothesis Registry (`vérifié` + exact command output).
4. Discard the throwaway spike workspace — never merge unreviewed spike code directly into production.
