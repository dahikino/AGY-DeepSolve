import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_args = globals().get("args") or {}
problem = str(_args.get("problem") or "").strip()
constraints = list(_args.get("constraints") or [])
invariants = list(_args.get("invariants") or [])
non_goals = list(_args.get("non_goals") or [])
reference_dirs = list(_args.get("reference_dirs") or [])
domain_pack_path = str(_args.get("domain_pack_path") or "").strip()
existing_spec_path = str(_args.get("existing_spec_path") or "").strip()
max_design_rounds = max(1, min(4, int(_args.get("max_design_rounds") or 2)))
cross_model_critic = str(_args.get("cross_model_critic") or "").strip()
cross_model_timeout_sec = max(60, int(_args.get("cross_model_timeout_sec") or 300))
language = str(_args.get("language") or "fr").strip() or "fr"
workspace_root = WORKSPACES[0] if WORKSPACES else "."
agy_bin = os.environ.get("AGY_BIN") or "agy"


def _load_optional_text(raw_path: str, fallback_rel: str = "") -> str:
    candidates = []
    if raw_path:
        candidates.append(Path(raw_path).expanduser())
    if fallback_rel:
        script_file = globals().get("__file__")
        if script_file:
            candidates.append(Path(script_file).resolve().parent.parent / fallback_rel)
        candidates.append(Path.home() / ".gemini" / "config" / "skills" / "deep-solve" / fallback_rel)
    for p in candidates:
        try:
            if p.is_file():
                return p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
    return ""


def _resolve_cli_prefix(bin_name: str) -> list[str]:
    resolved = shutil.which(bin_name) or bin_name
    if os.name == "nt" and resolved.lower().endswith((".cmd", ".bat")):
        return ["cmd", "/c", resolved]
    return [resolved]


def _run_spec_verification_script(code: str) -> dict:
    script = (code or "").strip()
    if not script:
        return {"ran": False, "ok": True, "returncode": 0, "output": "(no numeric/layout script provided)"}
    try:
        with tempfile.TemporaryDirectory(prefix="deep-solve-spec-") as tmpdir:
            script_path = Path(tmpdir) / "check_spec.py"
            script_path.write_text(script, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(script_path)],
                cwd=tmpdir,
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )
            combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
            return {
                "ran": True,
                "ok": proc.returncode == 0,
                "returncode": proc.returncode,
                "output": combined[-4000:],
            }
    except subprocess.TimeoutExpired:
        return {"ran": True, "ok": False, "returncode": 124, "output": "[TIMEOUT after 30s]"}
    except Exception as exc:
        return {"ran": True, "ok": False, "returncode": 1, "output": str(exc)}


async def _run_cross_model_design_critic(prompt: str, schema: dict) -> dict:
    cmd = [
        *_resolve_cli_prefix(agy_bin),
        "--model",
        cross_model_critic,
        "--mode",
        "plan",
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(schema, ensure_ascii=False),
        "--print-timeout",
        f"{cross_model_timeout_sec}s",
    ]
    for rd in reference_dirs:
        cmd += ["--add-dir", rd]
    cmd += ["-p", prompt]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=workspace_root,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout_b, stderr_b = await asyncio.wait_for(
                proc.communicate(),
                timeout=cross_model_timeout_sec + 30,
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            return {
                "reviewer": f"cross-model:{cross_model_critic}",
                "blockers": [f"Cross-model critic timed out after {cross_model_timeout_sec}s (fail-closed)."],
                "both_antipatterns_found": [],
                "cross_branch_contradictions": [],
                "unproven_claims_to_demote": [],
                "simplifications": [],
                "missing_evidence": [],
            }
        stdout_s = stdout_b.decode("utf-8", errors="replace").strip()
        stderr_s = stderr_b.decode("utf-8", errors="replace").strip()
        if proc.returncode != 0 or not stdout_s:
            return {
                "reviewer": f"cross-model:{cross_model_critic}",
                "blockers": [f"Cross-model critic failed (rc={proc.returncode}): {(stderr_s or stdout_s)[-600:]}"],
                "both_antipatterns_found": [],
                "cross_branch_contradictions": [],
                "unproven_claims_to_demote": [],
                "simplifications": [],
                "missing_evidence": [],
            }
        payload = None
        for line in reversed(stdout_s.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    payload = json.loads(line)
                    break
                except Exception:
                    continue
        if payload is None:
            payload = json.loads(stdout_s)
        structured = payload.get("structured_output")
        if not isinstance(structured, dict):
            structured = json.loads(payload.get("response") or "{}")
        structured["reviewer"] = f"cross-model:{cross_model_critic}"
        return structured
    except Exception as exc:
        return {
            "reviewer": f"cross-model:{cross_model_critic}",
            "blockers": [f"Cross-model critic error: {exc}"],
            "both_antipatterns_found": [],
            "cross_branch_contradictions": [],
            "unproven_claims_to_demote": [],
            "simplifications": [],
            "missing_evidence": [],
        }


axes_text = _load_optional_text("", "references/universal-attack-axes.md")
domain_pack_text = _load_optional_text(domain_pack_path)
if not problem:
    raise ValueError("deep_design_workflow.py requires a non-empty `problem` argument.")

EVIDENCE_SCHEMA = {
    "type": "object",
    "required": [
        "verified_facts",
        "existing_reusable_components",
        "detected_constraints_and_couplings",
        "unknowns_requiring_probe",
    ],
    "properties": {
        "verified_facts": {"type": "array", "items": {"type": "string"}},
        "existing_reusable_components": {"type": "array", "items": {"type": "string"}},
        "detected_constraints_and_couplings": {"type": "array", "items": {"type": "string"}},
        "unknowns_requiring_probe": {"type": "array", "items": {"type": "string"}},
    },
}

DECISION_ITEM_SCHEMA = {
    "type": "object",
    "required": ["id", "question", "choice", "excludes", "reopen_condition", "status"],
    "properties": {
        "id": {"type": "string"},
        "question": {"type": "string"},
        "choice": {"type": "string"},
        "excludes": {"type": "string"},
        "reopen_condition": {"type": "string"},
        "status": {"type": "string", "enum": ["locked", "hypothesis", "deferred", "open"]},
    },
}

HYPOTHESIS_ITEM_SCHEMA = {
    "type": "object",
    "required": ["id", "hypothesis", "measurement", "threshold", "fallback_if_refuted"],
    "properties": {
        "id": {"type": "string"},
        "hypothesis": {"type": "string"},
        "measurement": {"type": "string"},
        "threshold": {"type": "string"},
        "fallback_if_refuted": {"type": "string"},
    },
}

OPTION_SCHEMA = {
    "type": "object",
    "required": [
        "name",
        "summary",
        "core_architecture",
        "interfaces_and_contracts",
        "failure_and_recovery_model",
        "verifiability_and_oracle",
        "decisions_with_exclusions",
        "hypotheses_to_register",
        "one_way_doors",
        "why_it_could_fail",
    ],
    "properties": {
        "name": {"type": "string"},
        "summary": {"type": "string"},
        "core_architecture": {"type": "string"},
        "interfaces_and_contracts": {"type": "array", "items": {"type": "string"}},
        "failure_and_recovery_model": {"type": "string"},
        "verifiability_and_oracle": {"type": "string"},
        "decisions_with_exclusions": {"type": "array", "items": DECISION_ITEM_SCHEMA},
        "hypotheses_to_register": {"type": "array", "items": HYPOTHESIS_ITEM_SCHEMA},
        "one_way_doors": {"type": "array", "items": {"type": "string"}},
        "why_it_could_fail": {"type": "array", "items": {"type": "string"}},
    },
}

OPTIONS_BUNDLE_SCHEMA = {
    "type": "object",
    "required": [
        "branch_dependencies",
        "baseline_minimal",
        "recommended_option",
        "alternative_option",
        "verification_script_py",
    ],
    "properties": {
        "branch_dependencies": {"type": "array", "items": {"type": "string"}},
        "baseline_minimal": OPTION_SCHEMA,
        "recommended_option": OPTION_SCHEMA,
        "alternative_option": OPTION_SCHEMA,
        "verification_script_py": {"type": "string"},
    },
}

CRITIQUE_SCHEMA = {
    "type": "object",
    "required": [
        "reviewer",
        "blockers",
        "both_antipatterns_found",
        "cross_branch_contradictions",
        "unproven_claims_to_demote",
        "simplifications",
        "missing_evidence",
    ],
    "properties": {
        "reviewer": {"type": "string"},
        "blockers": {"type": "array", "items": {"type": "string"}},
        "both_antipatterns_found": {"type": "array", "items": {"type": "string"}},
        "cross_branch_contradictions": {"type": "array", "items": {"type": "string"}},
        "unproven_claims_to_demote": {"type": "array", "items": {"type": "string"}},
        "simplifications": {"type": "array", "items": {"type": "string"}},
        "missing_evidence": {"type": "array", "items": {"type": "string"}},
    },
}

# Compatible 1:1 with deep_campaign_workflow.py `supplied_lots`
LOT_ITEM_SCHEMA = {
    "type": "object",
    "required": [
        "lot_id",
        "title",
        "ownership_mode",
        "risk_level",
        "scope_in",
        "scope_out",
        "red_test_strategy",
        "second_order_scenario",
        "exit_criteria",
    ],
    "properties": {
        "lot_id": {"type": "string"},
        "title": {"type": "string"},
        "ownership_mode": {"type": "string", "enum": ["surgical", "full"]},
        "risk_level": {"type": "string", "enum": ["high", "normal"]},
        "scope_in": {"type": "array", "items": {"type": "string"}},
        "scope_out": {"type": "array", "items": {"type": "string"}},
        "red_test_strategy": {"type": "string"},
        "second_order_scenario": {"type": "string"},
        "exit_criteria": {"type": "array", "items": {"type": "string"}},
    },
}

SYNTHESIS_SCHEMA = {
    "type": "object",
    "required": [
        "recommended_option_name",
        "converged",
        "resolved_design_refinements",
        "blockers_for_lead_verification",
        "executable_checks_summary",
        "spikes_recommended",
        "consolidated_decisions",
        "consolidated_hypotheses",
        "irreducible_user_decisions",
        "lot_plan",
    ],
    "properties": {
        "recommended_option_name": {"type": "string"},
        "converged": {"type": "boolean"},
        "resolved_design_refinements": {"type": "array", "items": {"type": "string"}},
        "blockers_for_lead_verification": {"type": "array", "items": {"type": "string"}},
        "executable_checks_summary": {"type": "string"},
        "spikes_recommended": {"type": "array", "items": {"type": "string"}},
        "consolidated_decisions": {"type": "array", "items": DECISION_ITEM_SCHEMA},
        "consolidated_hypotheses": {"type": "array", "items": HYPOTHESIS_ITEM_SCHEMA},
        "irreducible_user_decisions": {"type": "array", "items": {"type": "string"}},
        "lot_plan": {"type": "array", "items": LOT_ITEM_SCHEMA},
    },
}

ref_context = (
    f"External reference directories available for direct reading: {reference_dirs}."
    if reference_dirs
    else "No external reference directories mounted; flag any external-system assumption as unknown."
)
spec_context = (
    f"Existing design/spec document to audit and falsify: `{existing_spec_path}`."
    if existing_spec_path
    else "No pre-existing design spec path supplied."
)
domain_context = (
    f"Domain-specific failure modes to enforce:\n{domain_pack_text}"
    if domain_pack_text
    else "No extra domain pack loaded; rely on the 7 universal axes."
)

phase("1. Ground-Truth Reconnaissance")
evidence = await agent(
    prompt=f"""Read-only ground-truth reconnaissance in workspace `{workspace_root}`.
Do NOT edit any file. Output language: {language}.

Problem: {problem}
Constraints: {json.dumps(constraints, ensure_ascii=False)}
Invariants: {json.dumps(invariants, ensure_ascii=False)}
Non-goals: {json.dumps(non_goals, ensure_ascii=False)}
{spec_context}
{ref_context}

Read actual manifests, existing code abstractions, tests, and any referenced specs.
Cite exact `file:line` for every verified fact. Never assume unobserved schemas, APIs, or performance figures.""",
    schema=EVIDENCE_SCHEMA,
    role="Ground-Truth Collector",
    model="pro",
    workspace="inherit",
)
log(f"Collected {len(evidence['verified_facts'])} verified facts and {len(evidence['unknowns_requiring_probe'])} unknowns.")

phase(f"2. Closed Design Convergence Loop (max {max_design_rounds} rounds)")
architect = agent(
    prompt=f"""You are the Lead Options Architect operating strictly read-only in `{workspace_root}`.
Do NOT edit any repository file. Output language: {language}.
{ref_context}
{domain_context}""",
    role="Divergent Options Architect",
    model="inherit",
    workspace="inherit",
)

critics_spec = [
    (
        "egm-zoom-out",
        "Attack unnecessary complexity, YAGNI, the 'both' anti-pattern (decisions excluding nothing), and missed reuse of existing codebase primitives.",
    ),
    (
        "egm-design",
        "Attack failure modes, second-order state transitions (op N -> crash -> op N+1), cross-branch contradictions, fail-open paths, verifiability gaps, and 10x cost/scaling cliffs.",
    ),
    (
        "egm-codebase-details",
        "Verify every codebase claim, file path, interface, and dependency directly against actual files in the workspace. Flag any invented or inaccurate claim.",
    ),
    (
        "egm-inventive-catalyst",
        "Identify structural contradictions between branches or constraints and propose an uncompromised simplification/resolution if one exists.",
    ),
    (
        "egm-implementation-readiness",
        "Flag every underspecified contract, unverified calculation/layout, or open ambiguity that would force an implementer to guess.",
    ),
]

design_history = []
options = None
spec_check = {"ran": False, "ok": True, "returncode": 0, "output": ""}
critiques = []
converged = False

for r in range(1, max_design_rounds + 1):
    if r == 1:
        options = await architect(
            f"""Problem: {problem}
Constraints: {json.dumps(constraints, ensure_ascii=False)}
Invariants: {json.dumps(invariants, ensure_ascii=False)}
Non-goals: {json.dumps(non_goals, ensure_ascii=False)}
Verified ground truth:
{json.dumps(evidence, ensure_ascii=False, indent=2)}

STRICT ANTI-COMPLEXITY RULES:
1. Produce 3 genuinely distinct designs (zero strawmen): `baseline_minimal`, `recommended_option`, `alternative_option`.
2. EVERY decision in `decisions_with_exclusions` MUST explicitly exclude something concrete (`excludes` non-empty). Reject "both" compromises.
3. ANY unproven performance, scaling, or external-behavior claim MUST go into `hypotheses_to_register` with exact metric, pre-declared threshold, and fallback if refuted.
4. Explicitly state `branch_dependencies` including how the validation/oracle method constrains architecture.
5. If your design cites ANY sizes, offsets, capacities, write-amplification, or quantitative bounds, provide a self-contained pure-Python verification script in `verification_script_py` (using `assert`) that recomputes and proves them (or empty string if purely qualitative).""",
            schema=OPTIONS_BUNDLE_SCHEMA,
        )
    else:
        options = await architect(
            f"""Design Convergence Round {r}: revise the design to eliminate EVERY valid blocker, "both" anti-pattern, cross-branch contradiction, unproven claim, and failed calculation check raised in Round {r - 1}.

Previous executable calculation/layout check result:
{json.dumps(spec_check, ensure_ascii=False, indent=2)}

Previous stateless jury critiques:
{json.dumps(critiques, ensure_ascii=False, indent=2)}

Update `verification_script_py` so all numeric/layout assertions pass deterministically.""",
            schema=OPTIONS_BUNDLE_SCHEMA,
        )

    spec_check = _run_spec_verification_script(options.get("verification_script_py") or "")
    log(f"[Design R{r}] Spec script check: ran={spec_check['ran']} ok={spec_check['ok']} rc={spec_check['returncode']}")

    def _build_design_critic_prompt(agent_type: str, mandate: str) -> str:
        return f"""Mode: REVIEW
Read-only hostile design review (Round {r}/{max_design_rounds}). Do NOT edit any file. Output language: {language}. Return your structured review via `finish` matching the required JSON schema.
Reviewer role: {agent_type}
Mandate: {mandate}

Problem: {problem}
Constraints: {json.dumps(constraints, ensure_ascii=False)}
Invariants: {json.dumps(invariants, ensure_ascii=False)}
Non-goals: {json.dumps(non_goals, ensure_ascii=False)}
{ref_context}

Executable spec calculation/layout check result:
{json.dumps(spec_check, ensure_ascii=False, indent=2)}

Candidate options to attack:
{json.dumps(options, ensure_ascii=False, indent=2)}

Universal attack axes reference:
{axes_text}

{domain_context}

Inspect real files in `{workspace_root}` before making codebase claims. Be adversarial, concrete, and cite exact `file:line` or option/decision IDs. Set `reviewer` to "{agent_type}"."""

    def _make_critic(spec):
        agent_type, mandate = spec
        return agent(
            prompt=_build_design_critic_prompt(agent_type, mandate),
            schema=CRITIQUE_SCHEMA,
            role=f"R{r} Critic — {agent_type}",
            type_name=agent_type,
            model="inherit",
            workspace="inherit",
        )

    if cross_model_critic:
        cross_prompt = _build_design_critic_prompt(
            f"cross-model:{cross_model_critic}",
            "Cross-family hostile design Contradicteur: hunt correlated architectural blind spots, silent 'both' compromises, unverified quantitative claims, cross-branch contradictions, and un-testable invariants.",
        )
        egm_critiques, cross_critique = await asyncio.gather(
            parallel(critics_spec, _make_critic),
            _run_cross_model_design_critic(cross_prompt, CRITIQUE_SCHEMA),
        )
        critiques = list(egm_critiques) + [cross_critique]
    else:
        critiques = await parallel(critics_spec, _make_critic)

    blocker_count = sum(
        len(c["blockers"]) + len(c["both_antipatterns_found"]) + len(c["cross_branch_contradictions"])
        for c in critiques
    )
    design_history.append(
        {
            "round": r,
            "spec_check": spec_check,
            "blocker_count": blocker_count,
            "critiques": critiques,
        }
    )
    log(f"[Design R{r}] Jury completed: {blocker_count} hard blocker/both/contradiction item(s).")
    if spec_check["ok"] and blocker_count == 0:
        converged = True
        log(f"[Design R{r}] CONVERGED cleanly!")
        break

del architect

phase("3. Final Contract, Hypothesis & Track-C-Ready Lot Plan Synthesis")
synthesis = await agent(
    prompt=f"""Read-only adversarial design synthesis. Do NOT edit any file. Output language: {language}.

Problem: {problem}
Design converged without remaining blockers: {converged} (rounds executed: {len(design_history)}/{max_design_rounds})
Final executable spec check:
{json.dumps(spec_check, ensure_ascii=False, indent=2)}

Final candidate options:
{json.dumps(options, ensure_ascii=False, indent=2)}

Final round hostile critiques:
{json.dumps(critiques, ensure_ascii=False, indent=2)}

YOUR TASKS:
1. Integrate valid refinements, demote every unproven claim to `consolidated_hypotheses` (measurement, pre-declared threshold, fallback), and ensure EVERY locked decision in `consolidated_decisions` has a concrete non-empty `excludes` field.
2. List every critical codebase/spec claim the Lead must personally verify via `read_file` in `blockers_for_lead_verification`.
3. Summarize executable verification script results in `executable_checks_summary`.
4. List any high-risk unknowns needing an isolated `workspace="branch"` spike in `spikes_recommended`.
5. Formulate crisp binary/enumerated user arbitrations in `irreducible_user_decisions`.
6. Slice implementation into dependency-ordered `lot_plan` lots (3-5 coupled changes max each) directly compatible with `deep_campaign_workflow.py` (`lot_id`, `title`, `ownership_mode`, `risk_level`, `scope_in`, `scope_out`, `red_test_strategy`, `second_order_scenario`, `exit_criteria`).""",
    schema=SYNTHESIS_SCHEMA,
    role="Design & Lot Synthesizer",
    model="inherit",
    workspace="inherit",
)

bundle = {
    "problem": problem,
    "converged": converged,
    "rounds_executed": len(design_history),
    "evidence": evidence,
    "final_options": options,
    "final_spec_check": spec_check,
    "design_history": design_history,
    "synthesis": synthesis,
}
print(json.dumps(bundle, ensure_ascii=False, indent=2))
