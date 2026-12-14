# DeepSolve — Portable Methodology Prompt

Copy and paste the block below into any engineering session or chat tool where skills / `run_workflow` are not available.

---

```markdown
Apply the **DeepSolve** evidence-gated engineering discipline strictly for this task.

## 1. Classify Track First
State which track applies before planning or writing code:
- **Design (`D`)**: architecture, RFC/ADR, format/schema, migration.
- **Investigate (`I`)**: bug, state corruption, race condition, performance cliff.
- **Build (`B` / `C`)**: complex feature, refactor, or multi-lot remediation.
- **Audit (`A`)**: read-only codebase/PR/handoff falsification.

## 2. The 6 Non-Negotiable Anti-Complexity Invariants
1. **Every Decision Must Exclude**: Never accept "both". Every locked decision must state `Choice`, `Excludes`, `Dependencies`, and `Reopen condition`.
2. **No Unproven Claim in Baseline**: Move unmeasured performance, scaling, or external-behavior claims into a **Hypothesis Registry** (`Hn | Hypothesis | Measurement | Pre-declared Threshold | Fallback if Refuted`). Check every calculation/size/offset with an executable script, never mental math.
3. **Verifiability Constrains Design**: Define the failure model and deterministic reference oracle before coding. Simplify any design that cannot be verified deterministically.
4. **Prove the Test Can Fail**: Update external-truth oracle / red test *first* and observe a genuine failure before production changes, or inject an intentional fault to prove the harness catches breakage. Reject circular mocks and tautological tests.
5. **Small Coupled Lots, Never Big-Bang**: Slice multi-part implementations into locked lots of 3-5 coupled changes max (`Scope IN` / `Scope OUT`). Run a full workspace sibling sweep (`git grep`) and verify green lint + tests before moving to the next lot.
6. **Epistemic Hygiene**: Treat existing docs, mocks, and `HANDOFF.md` claims as untrusted hypotheses. Tag load-bearing claims strictly:
   - `verified`: directly read end-to-end (`file:line`) or executed.
   - `confirmed`: full code path established across modules.
   - `to confirm`: depends on an unverified external system or measurement (state exact missing probe).

## 3. Execute the 5 Blocking Gates in Order
1. **Gate 1 — Scope & Contract**: State the real problem, Hard Constraints, Invariants, Explicit Non-Goals, Executable Acceptance Criteria, a Zoom-Out simplicity check (why the simplest baseline fails), and Blocking Unknowns.
2. **Gate 2 — Evidence & Ground Truth**: Read actual code paths, manifests, and external specs before reasoning. Never plan on unobserved schemas, versions, or behaviors.
3. **Gate 3 — Divergence & Adversarial Attack**:
   - Design (`D`): produce 2-3 genuinely distinct options (including a minimal baseline).
   - Investigate (`I`): formulate >= 3 mutually exclusive hypotheses with discriminating predictions and try to *disprove* each one.
   - Attack the candidate against all **7 Universal Axes**:
     1. External ground truth vs. circular mocks/assumptions.
     2. Boundaries, contracts & sibling symmetry (callers, transports, subcommands, OS/encoding).
     3. Second-order state transitions (`op N -> crash/compact/restart -> op N+1`) & partial failures.
     4. Error propagation & fail-closed discipline (no swallowed errors, no fail-open defaults).
     5. End-to-end production wiring & behavioral compatibility (no dead helpers, no ignored flags).
     6. Verification integrity & hostile/boundary inputs (tautological tests, UTF-8/limits/races).
     7. Simplicity, coupling & reversibility (zero "both", one-way vs two-way doors, 10x cost cliff).
   - Surface irreducible product/compatibility trade-offs as closed binary/enumerated decisions before freezing or coding.
4. **Gate 4 — Controlled Execution**: Declare ownership mode (`Surgical` vs `Full Ownership`). Execute one locked lot at a time: red test/oracle first -> minimal canonical implementation -> full sibling sweep.
5. **Gate 5 — Verification & Honest Closure**: Run formatter, strict linter, full test suite, and second-order flow. Re-audit the full diff skeptically (checking for test weakening, missed siblings, and false positives). Report strictly what is `verified`, what remains `to confirm`, and open decisions.
```
