import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

_args = globals().get("args") or {}
objective = str(_args.get("objective") or _args.get("goal") or "").strip()
spec_path = str(_args.get("spec_path") or "").strip()
supplied_lots = list(_args.get("supplied_lots") or [])
resume_ledger_path = str(_args.get("resume_ledger_path") or "").strip()
reference_dirs = list(_args.get("reference_dirs") or [])
domain_pack_path = str(_args.get("domain_pack_path") or "").strip()
verify_commands = list(_args.get("verify_commands") or [])
post_lot_cmd = str(_args.get("post_lot_cmd") or "").strip()
max_rounds_per_lot = max(1, min(6, int(_args.get("max_rounds_per_lot") or 3)))
verify_red_first = bool(_args.get("verify_red_first", True))
halt_on_open_decisions = bool(_args.get("halt_on_open_decisions", True))
auto_commit = bool(_args.get("auto_commit", False))
require_clean_git = bool(_args.get("require_clean_git", False))
cross_model_critic = str(_args.get("cross_model_critic") or "").strip()
cross_model_policy = str(_args.get("cross_model_policy") or "high").strip().lower()
verify_timeout_sec = max(30, int(_args.get("verify_timeout_sec") or 600))
cross_model_timeout_sec = max(60, int(_args.get("cross_model_timeout_sec") or 300))
language = str(_args.get("language") or "fr").strip() or "fr"
workspace_root = WORKSPACES[0] if WORKSPACES else "."
agy_bin = os.environ.get("AGY_BIN") or "agy"

FORBIDDEN_AGENT_PATHS = (
    ".agents/",
    ".agent/",
    "_agents/",
    "_agent/",
    ".claude/",
    ".codex/",
    ".cursor/",
    ".gemini/",
    ".windsurf/",
    ".opencode/",
    ".ergo-qa/",
    ".mcp.json",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
)

AI_ATTRIBUTION_RE = re.compile(
    r"(?:co-authored-by|generated\s+by|created\s+with|written\s+by|"
    r"g[ée]n[ée]r[ée]\s+par|claude|anthropic|gemini|antigravity|\bagy\b|openai|chatgpt|copilot|cursor|\bllm\b)",
    re.IGNORECASE,
)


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


def _resolve_ledger_paths() -> tuple[Path, Path]:
    if resume_ledger_path:
        jp = Path(resume_ledger_path).expanduser().resolve()
        return jp, jp.with_suffix(".md")
    conv_id = str(globals().get("CONVERSATION_ID") or "").strip()
    if conv_id:
        base_dir = Path.home() / ".gemini" / "antigravity-cli" / "brain" / conv_id / "scratch"
    else:
        base_dir = Path.home() / ".gemini" / "antigravity-cli" / "scratch" / "deep-solve"
    base_dir.mkdir(parents=True, exist_ok=True)
    slug = hashlib.sha256(f"{workspace_root}:{objective}:{time.time()}".encode("utf-8")).hexdigest()[:10]
    jp = base_dir / f"deep-solve-campaign-{slug}.json"
    return jp, jp.with_suffix(".md")


def _run_git(git_args: list[str], env: dict | None = None) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            ["git", *git_args],
            cwd=workspace_root,
            text=True,
            capture_output=True,
            env=env,
            check=False,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except Exception as exc:
        return 1, "", str(exc)


def _snapshot_working_tree() -> str:
    """Capture a pure Git tree OID of the current working tree (tracked + untracked,
    respecting .gitignore) using a throwaway GIT_INDEX_FILE so the repo's real
    .git/index and HEAD are never modified."""
    with tempfile.TemporaryDirectory(prefix="deep-solve-idx-") as tmpdir:
        idx_path = str(Path(tmpdir) / "index")
        env = dict(os.environ)
        env["GIT_INDEX_FILE"] = idx_path
        rc_read, _, _ = _run_git(["read-tree", "HEAD"], env=env)
        if rc_read != 0:
            _run_git(["read-tree", "--empty"], env=env)
        rc_add, _, _ = _run_git(["add", "-A"], env=env)
        if rc_add != 0:
            _, head_sha, _ = _run_git(["rev-parse", "HEAD"])
            return head_sha.strip()
        rc_tree, tree_oid, _ = _run_git(["write-tree"], env=env)
        if rc_tree == 0 and tree_oid.strip():
            return tree_oid.strip()
        _, head_sha, _ = _run_git(["rev-parse", "HEAD"])
        return head_sha.strip()


def _upsert_lot_record(state: dict, record: dict) -> None:
    lid = record["lot_id"]
    state["completed_lots"] = [
        r for r in state.get("completed_lots", []) if r.get("lot_id") != lid
    ]
    state["completed_lots"].append(record)


def _resolve_cli_prefix(bin_name: str) -> list[str]:
    resolved = shutil.which(bin_name) or bin_name
    if os.name == "nt" and resolved.lower().endswith((".cmd", ".bat")):
        return ["cmd", "/c", resolved]
    return [resolved]


def _run_shell(cmd: str, timeout_sec: int) -> dict:
    t0 = time.monotonic()
    try:
        if os.name == "nt":
            proc = subprocess.run(
                cmd,
                cwd=workspace_root,
                shell=True,
                text=True,
                capture_output=True,
                timeout=timeout_sec,
                check=False,
            )
        else:
            proc = subprocess.run(
                ["bash", "-lc", cmd],
                cwd=workspace_root,
                text=True,
                capture_output=True,
                timeout=timeout_sec,
                check=False,
            )
        combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return {
            "cmd": cmd,
            "returncode": proc.returncode,
            "ok": proc.returncode == 0,
            "timed_out": False,
            "duration_sec": round(time.monotonic() - t0, 2),
            "output_tail": combined[-6000:],
        }
    except subprocess.TimeoutExpired as exc:
        out = ((exc.stdout or "") if isinstance(exc.stdout, str) else "") + "\n" + (
            (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        )
        return {
            "cmd": cmd,
            "returncode": 124,
            "ok": False,
            "timed_out": True,
            "duration_sec": round(time.monotonic() - t0, 2),
            "output_tail": f"[TIMEOUT after {timeout_sec}s]\n{out[-4000:]}",
        }


def _autodetect_verify_commands() -> list[str]:
    root = Path(workspace_root)
    if os.name == "nt":
        if (root / "ci" / "verifier.ps1").is_file():
            return ["powershell -NoProfile -ExecutionPolicy Bypass -File ci\\verifier.ps1"]
    elif (root / "ci" / "verifier.sh").is_file():
        return ["./ci/verifier.sh"]
    if (root / "Cargo.toml").is_file():
        return [
            "cargo fmt --all -- --check",
            "cargo clippy --workspace --all-targets -- -D warnings",
            "cargo test --workspace",
        ]
    if (root / "package.json").is_file():
        try:
            pkg = json.loads((root / "package.json").read_text(encoding="utf-8"))
            scripts = pkg.get("scripts") or {}
            cmds = []
            for key in ("typecheck", "lint", "test"):
                if key in scripts:
                    cmds.append(f"npm run {key}")
            if cmds:
                return cmds
        except Exception:
            pass
    if (root / "go.mod").is_file():
        return ["go vet ./...", "go test ./..."]
    if (root / "pyproject.toml").is_file() or (root / "pytest.ini").is_file():
        return ["pytest"]
    return []


def _capture_diff(base_tree_or_sha: str) -> dict:
    _, status_out, _ = _run_git(["status", "--short"])
    current_tree = _snapshot_working_tree()
    _, name_status, _ = _run_git(["diff", "--name-status", base_tree_or_sha, current_tree])
    _, diff_stat, _ = _run_git(["diff", "--stat", base_tree_or_sha, current_tree])
    _, raw_diff, _ = _run_git(["diff", base_tree_or_sha, current_tree])
    max_chars = 120_000
    if len(raw_diff) > max_chars:
        diff_text = (
            raw_diff[:max_chars]
            + f"\n\n[DIFF TRUNCATED at {max_chars} of {len(raw_diff)} chars; read changed files directly with read_file.]"
        )
    else:
        diff_text = raw_diff or "(empty diff between lot baseline and current working tree)"
    return {
        "status": status_out.strip() or "(clean)",
        "name_status": name_status.strip() or "(none)",
        "stat": diff_stat.strip() or "(none)",
        "diff": diff_text,
    }


def _find_forbidden_git_paths() -> list[str]:
    _, status_out, _ = _run_git(["status", "--porcelain"])
    hits = []
    for line in status_out.splitlines():
        if len(line) < 4:
            continue
        rel = line[3:].strip().split(" -> ")[-1].strip('"').replace("\\", "/")
        for bad in FORBIDDEN_AGENT_PATHS:
            if rel == bad or rel.startswith(bad) or f"/{bad}" in rel:
                hits.append(rel)
                break
    return hits


def _save_ledger(json_path: Path, md_path: Path, state: dict) -> None:
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Deep Solve Autonomous Campaign Ledger",
        "",
        f"- **Workspace**: `{state['workspace']}`",
        f"- **Status**: `{state['status']}`",
        f"- **Updated**: `{state['updated_at']}`",
        f"- **Ledger JSON**: `{json_path}`",
        f"- **Campaign start SHA**: `{state.get('campaign_start_sha', '')}`",
        "",
        "## Objective",
        state.get("objective") or "(see spec)",
        "",
        "## Lots",
    ]
    completed_map = {r["lot_id"]: r for r in state.get("completed_lots", [])}
    for lot in state.get("lots", []):
        lid = lot["lot_id"]
        rec = completed_map.get(lid)
        if rec:
            mark = "x" if rec["status"] == "verified" else "!"
            sha_note = f" | commit `{rec['commit_sha']}`" if rec.get("commit_sha") else ""
            lines.append(
                f"- [{mark}] **{lid} — {lot['title']}**: `{rec['status']}` "
                f"(rounds={rec.get('rounds_used', 0)}, red_proof=`{rec.get('red_proof_status', 'n/a')}`{sha_note})"
            )
        else:
            lines.append(f"- [ ] **{lid} — {lot['title']}**: `pending`")
    if state.get("halt_reason"):
        lines += ["", "## Halt / Escalation", state["halt_reason"]]
    if state.get("irreducible_user_decisions"):
        lines += ["", "## Irreducible User Decisions"]
        for d in state["irreducible_user_decisions"]:
            lines.append(f"- {d}")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


async def _run_cross_model_contradicteur(prompt: str, schema: dict) -> dict:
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
                "auditor": f"cross-model:{cross_model_critic}",
                "verdict": "block",
                "defects": [
                    {
                        "severity": "blocker",
                        "title": "Cross-model contradicteur timed out",
                        "location": "campaign-harness",
                        "mechanism": f"{agy_bin} --model {cross_model_critic} exceeded {cross_model_timeout_sec}s.",
                        "impact": "Cross-family adversarial review did not complete (fail-closed).",
                        "fix": "Re-run with smaller lot diff or higher cross_model_timeout_sec.",
                    }
                ],
                "test_gaming_or_tautologies": [],
                "missed_sibling_sites": [],
                "out_of_scope_changes": [],
            }
        stdout_s = stdout_b.decode("utf-8", errors="replace").strip()
        stderr_s = stderr_b.decode("utf-8", errors="replace").strip()
        if proc.returncode != 0 or not stdout_s:
            return {
                "auditor": f"cross-model:{cross_model_critic}",
                "verdict": "block",
                "defects": [
                    {
                        "severity": "blocker",
                        "title": f"Cross-model contradicteur failed (rc={proc.returncode})",
                        "location": "campaign-harness",
                        "mechanism": (stderr_s or stdout_s)[-800:],
                        "impact": "Cross-family adversarial review failed (fail-closed).",
                        "fix": "Verify model availability/quota or disable cross_model_critic explicitly.",
                    }
                ],
                "test_gaming_or_tautologies": [],
                "missed_sibling_sites": [],
                "out_of_scope_changes": [],
            }
        # Parse last JSON line in case warnings appeared on stdout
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
        structured["auditor"] = f"cross-model:{cross_model_critic}"
        return structured
    except Exception as exc:
        return {
            "auditor": f"cross-model:{cross_model_critic}",
            "verdict": "block",
            "defects": [
                {
                    "severity": "blocker",
                    "title": "Cross-model contradicteur parse/runtime error",
                    "location": "campaign-harness",
                    "mechanism": str(exc),
                    "impact": "Cross-family adversarial review could not be verified (fail-closed).",
                    "fix": "Inspect cross-model CLI output.",
                }
            ],
            "test_gaming_or_tautologies": [],
            "missed_sibling_sites": [],
            "out_of_scope_changes": [],
        }


axes_text = _load_optional_text("", "references/universal-attack-axes.md")
domain_pack_text = _load_optional_text(domain_pack_path)
spec_text = _load_optional_text(spec_path)
ledger_json_path, ledger_md_path = _resolve_ledger_paths()

LOT_SCHEMA = {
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
        "commit_title": {"type": "string"},
    },
}

PLAN_SCHEMA = {
    "type": "object",
    "required": [
        "summary",
        "detected_verify_commands",
        "lots",
        "irreducible_user_decisions",
    ],
    "properties": {
        "summary": {"type": "string"},
        "detected_verify_commands": {"type": "array", "items": {"type": "string"}},
        "lots": {"type": "array", "minItems": 1, "maxItems": 12, "items": LOT_SCHEMA},
        "irreducible_user_decisions": {"type": "array", "items": {"type": "string"}},
    },
}

PLAN_CRITIQUE_SCHEMA = {
    "type": "object",
    "required": ["reviewer", "blockers", "ordering_or_coupling_risks", "simplifications"],
    "properties": {
        "reviewer": {"type": "string"},
        "blockers": {"type": "array", "items": {"type": "string"}},
        "ordering_or_coupling_risks": {"type": "array", "items": {"type": "string"}},
        "simplifications": {"type": "array", "items": {"type": "string"}},
    },
}

RED_PHASE_SCHEMA = {
    "type": "object",
    "required": [
        "sibling_sweep_findings",
        "red_test_cmd",
        "files_modified",
        "expected_failure_reason",
    ],
    "properties": {
        "sibling_sweep_findings": {"type": "array", "items": {"type": "string"}},
        "red_test_cmd": {"type": "string"},
        "files_modified": {"type": "array", "items": {"type": "string"}},
        "expected_failure_reason": {"type": "string"},
    },
}

IMPL_TURN_SCHEMA = {
    "type": "object",
    "required": ["changes_summary", "files_modified", "commit_message", "counter_proofs_if_any"],
    "properties": {
        "changes_summary": {"type": "string"},
        "files_modified": {"type": "array", "items": {"type": "string"}},
        "commit_message": {"type": "string"},
        "counter_proofs_if_any": {"type": "array", "items": {"type": "string"}},
    },
}

DEFECT_SCHEMA = {
    "type": "object",
    "required": ["severity", "title", "location", "mechanism", "impact", "fix"],
    "properties": {
        "severity": {"type": "string", "enum": ["blocker", "major", "minor"]},
        "title": {"type": "string"},
        "location": {"type": "string"},
        "mechanism": {"type": "string"},
        "impact": {"type": "string"},
        "fix": {"type": "string"},
    },
}

CRITIC_SCHEMA = {
    "type": "object",
    "required": [
        "auditor",
        "verdict",
        "defects",
        "test_gaming_or_tautologies",
        "missed_sibling_sites",
        "out_of_scope_changes",
    ],
    "properties": {
        "auditor": {"type": "string"},
        "verdict": {"type": "string", "enum": ["block", "pass"]},
        "defects": {"type": "array", "items": DEFECT_SCHEMA},
        "test_gaming_or_tautologies": {"type": "array", "items": {"type": "string"}},
        "missed_sibling_sites": {"type": "array", "items": {"type": "string"}},
        "out_of_scope_changes": {"type": "array", "items": {"type": "string"}},
    },
}

CONVERGENCE_SCHEMA = {
    "type": "object",
    "required": [
        "verdict",
        "surviving_blockers",
        "test_gaming_violations",
        "missed_siblings",
        "scope_violations",
        "dismissed_false_positives",
    ],
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "BLOCK"]},
        "surviving_blockers": {"type": "array", "items": DEFECT_SCHEMA},
        "test_gaming_violations": {"type": "array", "items": {"type": "string"}},
        "missed_siblings": {"type": "array", "items": {"type": "string"}},
        "scope_violations": {"type": "array", "items": {"type": "string"}},
        "dismissed_false_positives": {"type": "array", "items": {"type": "string"}},
    },
}

FINAL_AUDIT_SCHEMA = {
    "type": "object",
    "required": [
        "overall_verdict",
        "cross_lot_regressions",
        "unmet_criteria",
        "top_paths_for_lead_verification",
        "residual_unknowns",
    ],
    "properties": {
        "overall_verdict": {"type": "string", "enum": ["PASS_WITH_LEAD_CHECK", "BLOCK"]},
        "cross_lot_regressions": {"type": "array", "items": DEFECT_SCHEMA},
        "unmet_criteria": {"type": "array", "items": {"type": "string"}},
        "top_paths_for_lead_verification": {"type": "array", "items": {"type": "string"}},
        "residual_unknowns": {"type": "array", "items": {"type": "string"}},
    },
}

# Load or initialize campaign state
if resume_ledger_path and ledger_json_path.is_file():
    campaign_state = json.loads(ledger_json_path.read_text(encoding="utf-8"))
    if not objective:
        objective = campaign_state.get("objective") or ""
    if not verify_commands:
        verify_commands = list(campaign_state.get("verify_commands") or [])
    lots = list(campaign_state.get("lots") or [])
    log(
        f"Resuming campaign from {ledger_json_path}: "
        f"{len(campaign_state.get('completed_lots', []))}/{len(lots)} lots completed."
    )
else:
    if not objective and not spec_text and not supplied_lots:
        raise ValueError(
            "deep_campaign_workflow.py requires `objective`, `spec_path`, `supplied_lots`, or `resume_ledger_path`."
        )
    _, start_sha, _ = _run_git(["rev-parse", "HEAD"])
    start_tree = _snapshot_working_tree()
    campaign_state = {
        "workspace": workspace_root,
        "objective": objective,
        "spec_path": spec_path,
        "campaign_start_sha": start_sha.strip(),
        "campaign_start_tree": start_tree,
        "verify_commands": verify_commands,
        "lots": supplied_lots,
        "completed_lots": [],
        "irreducible_user_decisions": [],
        "status": "planning",
        "halt_reason": "",
    }
    lots = list(supplied_lots)

_, pre_status, _ = _run_git(["status", "--porcelain"])
if pre_status.strip():
    if require_clean_git:
        campaign_state["status"] = "halted_dirty_worktree"
        campaign_state["halt_reason"] = "Workspace has uncommitted changes while `require_clean_git=True`."
        _save_ledger(ledger_json_path, ledger_md_path, campaign_state)
        print(json.dumps({"ledger_json": str(ledger_json_path), "state": campaign_state}, ensure_ascii=False, indent=2))
        raise SystemExit(0)
    if auto_commit:
        log("WARNING: pre-existing uncommitted changes detected; disabling `auto_commit` to avoid sweeping unrelated files.")
        auto_commit = False

ref_context = (
    f"External reference directories mounted for ground truth: {reference_dirs}."
    if reference_dirs
    else "No external reference directories mounted."
)
domain_context = f"Domain pack rules:\n{domain_pack_text}" if domain_pack_text else ""

# Phase 0: Auto-Lotissement & Adversarial Plan Critique
if not lots:
    phase("0. Auto-Lotissement & Adversarial Plan Review")
    autodetected_cmds = verify_commands or _autodetect_verify_commands()
    planner = agent(
        prompt=f"""You are the Lead Campaign Planner operating read-only in `{workspace_root}`.
Output language: {language}. Do NOT edit any file.
{ref_context}
{domain_context}""",
        role="Campaign Lot Planner",
        model="inherit",
        workspace="inherit",
    )
    initial_plan = await planner(
        f"""Analyze the workspace and decompose the following objective into ordered, bounded, coupled lots (3-5 coupled changes max per lot; NEVER big-bang).

Objective:
{objective}

Spec / ADR / Audit input (if provided):
{spec_text[:60000] if spec_text else "(none)"}

Auto-detected verification commands candidate: {json.dumps(autodetected_cmds, ensure_ascii=False)}

STRICT RULES:
1. Read actual code paths with `read_file` before decomposing.
2. Every lot MUST have tight `scope_in`, explicit forbidden `scope_out`, a concrete `red_test_strategy` (oracle/test that fails BEFORE production fix), a `second_order_scenario` (`op N -> replay/restart -> op N+1`), and executable `exit_criteria`.
3. Never split tightly coupled state-machine invariants across two lots that would leave tests broken between lots.
4. Populate `irreducible_user_decisions` ONLY for genuine one-way product/compatibility trade-offs that cannot be inferred from the objective/spec.""",
        schema=PLAN_SCHEMA,
    )
    log(f"Initial plan proposed {len(initial_plan['lots'])} lot(s).")

    plan_critics = [
        ("egm-zoom-out", "Attack over-engineering, speculative scope, unnecessary lots, and missed reuse."),
        ("egm-design", "Attack dependency order, coupled state-machine boundaries, second-order risks between lots, and missing failure models."),
        ("egm-implementation-readiness", "Attack vague scope_in/scope_out, missing red_test_strategy, or ambiguities that force implementers to guess."),
    ]

    def _make_plan_critic(spec):
        agent_type, mandate = spec
        return agent(
            prompt=f"""Mode: REVIEW
Read-only hostile review of a campaign lot plan in `{workspace_root}`.
Do NOT edit any file. Output language: {language}. Return your review via `finish` matching the schema.
Reviewer: {agent_type}
Mandate: {mandate}

Objective: {objective}
Proposed Lot Plan:
{json.dumps(initial_plan, ensure_ascii=False, indent=2)}

Inspect real source files before flagging codebase claims. Set `reviewer` to "{agent_type}".""",
            schema=PLAN_CRITIQUE_SCHEMA,
            role=f"Plan Contradicteur — {agent_type}",
            type_name=agent_type,
            model="inherit",
            workspace="inherit",
        )

    plan_critiques = await parallel(plan_critics, _make_plan_critic)
    has_plan_feedback = any(
        c["blockers"] or c["ordering_or_coupling_risks"] or c["simplifications"]
        for c in plan_critiques
    )
    if has_plan_feedback:
        refined_plan = await planner(
            f"""Revise your lot plan to resolve every valid blocker, ordering/coupling risk, and simplification raised by the stateless Plan Contradicteurs below.
Do NOT edit any file.

Critiques:
{json.dumps(plan_critiques, ensure_ascii=False, indent=2)}""",
            schema=PLAN_SCHEMA,
        )
    else:
        refined_plan = initial_plan
    del planner

    lots = refined_plan["lots"]
    if not verify_commands:
        verify_commands = refined_plan.get("detected_verify_commands") or autodetected_cmds
    campaign_state["lots"] = lots
    campaign_state["verify_commands"] = verify_commands
    campaign_state["irreducible_user_decisions"] = refined_plan.get("irreducible_user_decisions") or []
    campaign_state["plan_critiques"] = plan_critiques
    campaign_state["status"] = "planned"
    _save_ledger(ledger_json_path, ledger_md_path, campaign_state)

    if halt_on_open_decisions and campaign_state["irreducible_user_decisions"]:
        campaign_state["status"] = "awaiting_user_arbitration"
        campaign_state["halt_reason"] = (
            "Stopped before editing code because irreducible user decisions require arbitration. "
            f"Answer them and resume with `resume_ledger_path`: `{ledger_json_path}`."
        )
        _save_ledger(ledger_json_path, ledger_md_path, campaign_state)
        log("Halted before coding: user arbitration required on open decisions.")
        print(
            json.dumps(
                {
                    "ledger_json": str(ledger_json_path),
                    "ledger_md": str(ledger_md_path),
                    "state": campaign_state,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        raise SystemExit(0)

if not verify_commands:
    verify_commands = _autodetect_verify_commands()
    campaign_state["verify_commands"] = verify_commands

completed_ids = {
    rec["lot_id"]
    for rec in campaign_state.get("completed_lots", [])
    if rec.get("status") == "verified"
}
remaining_lots = [l for l in lots if l["lot_id"] not in completed_ids]
log(
    f"Campaign verify_commands={verify_commands}; executing {len(remaining_lots)} remaining lot(s) "
    f"of {len(lots)} total (max_rounds_per_lot={max_rounds_per_lot})."
)

campaign_state["status"] = "running"
campaign_state["halt_reason"] = ""
_save_ledger(ledger_json_path, ledger_md_path, campaign_state)

halted = False
for lot in remaining_lots:
    lid = lot["lot_id"]
    phase(f"Lot {lid} — {lot['title']}")
    _, lot_start_sha, _ = _run_git(["rev-parse", "HEAD"])
    lot_start_sha = lot_start_sha.strip()
    lot_start_tree = _snapshot_working_tree()

    implementer = agent(
        prompt=f"""You are the dedicated Implementation Engineer for Lot {lid}: {lot['title']} in `{workspace_root}`.
Output language: {language}.
Ownership mode: {lot['ownership_mode']}.
{ref_context}

STRICT LOT BOUNDARIES:
- Scope IN (allowed): {json.dumps(lot['scope_in'], ensure_ascii=False)}
- Scope OUT (FORBIDDEN to touch): {json.dumps(lot['scope_out'], ensure_ascii=False)}
- Second-order transition to preserve: {lot['second_order_scenario']}
- Exit criteria: {json.dumps(lot['exit_criteria'], ensure_ascii=False)}

NON-NEGOTIABLE RULES:
1. Never weaken, skip, ignore, or delete existing assertions to make tests pass.
2. Never add AI/agent/model/tool authorship mentions or create `.agents/`/`.gemini/`/ledger files in the repository.
3. Unify duplicated helpers across sibling call sites (`git grep` full workspace).
4. Zero swallowed persistence/lock/security errors; fail-closed defaults; UTF-8/boundary safe.
{domain_context}""",
        role=f"Implementer — {lid}",
        model="inherit",
        workspace="inherit",
    )

    # Step 1: Sibling sweep & Red Test / Oracle First
    red_proof_status = "skipped"
    red_test_cmd = ""
    if verify_red_first:
        red_res = await implementer(
            f"""PHASE A (RED TEST / ORACLE FIRST — DO NOT FIX PRODUCTION CODE YET):
1. Consult external reference dirs if relevant and run `git grep` across the entire workspace to map every sibling path affected by Lot {lid}.
2. Implement ONLY the failing test, external-truth mock alignment, or fault-injection probe for:
   {lot['red_test_strategy']}
3. Provide the exact single shell command (`red_test_cmd`) that exercises this test and MUST FAIL (non-zero exit) before the production fix is written.""",
            schema=RED_PHASE_SCHEMA,
        )
        red_test_cmd = (red_res.get("red_test_cmd") or "").strip()
        if red_test_cmd:
            red_run = _run_shell(red_test_cmd, verify_timeout_sec)
            if not red_run["ok"]:
                red_proof_status = f"verified_red (rc={red_run['returncode']})"
                log(f"[{lid}] Red test confirmed failing before fix: `{red_test_cmd}` (rc={red_run['returncode']}).")
            else:
                log(f"[{lid}] WARNING: red_test_cmd passed unexpectedly before production fix; requesting non-tautological red test.")
                red_retry = await implementer(
                    f"""Your `red_test_cmd` (`{red_test_cmd}`) PASSED (exit 0) BEFORE any production fix!
That means the test is either tautological or does not exercise the real defect/missing behavior.
Strengthen the test or oracle so it genuinely fails red against current production code, and return the updated `red_test_cmd`.
Command output:\n{red_run['output_tail']}""",
                    schema=RED_PHASE_SCHEMA,
                )
                red_test_cmd = (red_retry.get("red_test_cmd") or red_test_cmd).strip()
                red_run2 = _run_shell(red_test_cmd, verify_timeout_sec) if red_test_cmd else {"ok": True, "returncode": 0}
                red_proof_status = (
                    f"verified_red_on_retry (rc={red_run2['returncode']})"
                    if not red_run2["ok"]
                    else "warning_green_before_fix"
                )

    # Step 2: Production Implementation
    impl_res = await implementer(
        f"""PHASE B (PRODUCTION IMPLEMENTATION):
Now implement the minimal, canonical production changes for Lot {lid} strictly within Scope IN (`{json.dumps(lot['scope_in'], ensure_ascii=False)}`).
Ensure:
- All sibling sites found in your sweep are consistently fixed/unified.
- The red test (`{red_test_cmd or lot['red_test_strategy']}`) now passes AND the second-order transition (`{lot['second_order_scenario']}`) is covered by a real non-tautological test.
- Do NOT commit yet; leave clean workspace edits ready for the deterministic verification & Contradicteur loop.""",
        schema=IMPL_TURN_SCHEMA,
    )

    # Step 3: Closed Convergence Loop (Deterministic Verify -> Parallel Contradicteur Jury -> Fix)
    converged = False
    last_failure_hash = ""
    stagnation_count = 0
    rounds_used = 0
    last_verify_results = []
    last_convergence = {}

    for r in range(1, max_rounds_per_lot + 1):
        rounds_used = r
        log(f"[{lid}] Convergence round {r}/{max_rounds_per_lot}: running deterministic checks...")
        cmds_to_run = list(verify_commands)
        if red_test_cmd and red_test_cmd not in cmds_to_run:
            cmds_to_run = [red_test_cmd] + cmds_to_run

        last_verify_results = []
        failed_cmds = []
        for cmd in cmds_to_run:
            res = _run_shell(cmd, verify_timeout_sec)
            last_verify_results.append(res)
            if not res["ok"]:
                failed_cmds.append(res)
                break  # Fast-fail to fix compiler/lint errors before long test runs

        if failed_cmds:
            sig = hashlib.sha256(
                (failed_cmds[0]["cmd"] + ":" + failed_cmds[0]["output_tail"][-1500:]).encode("utf-8")
            ).hexdigest()[:12]
            if sig == last_failure_hash:
                stagnation_count += 1
            else:
                last_failure_hash = sig
                stagnation_count = 0
            log(f"[{lid}] Deterministic check FAILED: `{failed_cmds[0]['cmd']}` (rc={failed_cmds[0]['returncode']}).")
            if r == max_rounds_per_lot or stagnation_count >= 2:
                campaign_state["halt_reason"] = (
                    f"Lot {lid} failed deterministic check `{failed_cmds[0]['cmd']}` "
                    f"(rc={failed_cmds[0]['returncode']}, round={r}, stagnation={stagnation_count})."
                )
                break
            pivot_note = (
                "STAGNATION DETECTED: the exact same failure repeated. Re-read the failing path from first principles before editing!"
                if stagnation_count >= 1
                else ""
            )
            impl_res = await implementer(
                f"""Deterministic verification FAILED on round {r}. {pivot_note}
Command: `{failed_cmds[0]['cmd']}` (exit {failed_cmds[0]['returncode']})
Output tail:
```
{failed_cmds[0]['output_tail']}
```
Fix the root cause cleanly without weakening assertions, disabling lints, or expanding outside Scope IN.""",
                schema=IMPL_TURN_SCHEMA,
            )
            continue

        # Gate B: Parallel Stateless Review + Hostile Contradicteur Jury
        log(f"[{lid}] Deterministic checks GREEN; launching stateless Review + Contradicteur jury...")
        diff_snap = _capture_diff(lot_start_tree)

        critic_specs = [
            (
                "egm-codebase-details",
                "egm-codebase-details",
                "Verify end-to-end production call-site wiring (no dead helpers), strict Scope IN/OUT compliance, elimination of duplicated helpers, and missed sibling call sites across the whole workspace.",
            ),
            (
                "egm-design",
                "egm-design",
                "Try to BREAK the lot: hunt second-order transitions (`op N -> replay/restart -> op N+1`), write/replay asymmetries, crash/cancel atomicity bugs, swallowed errors, fail-open fallbacks, and regressions.",
            ),
            (
                "contradicteur",
                "self",
                "Act as a ruthless Devil's Advocate Contradicteur: hunt test gaming (weakened/skipped/deleted assertions, mocks bent to match broken code without external truth), tautological tests (pre-cancelled tokens, dead-code calls), UTF-8/boundary/concurrency counter-examples, and any unmet exit criterion.",
            ),
        ]

        def _build_critic_prompt(label: str, mandate: str) -> str:
            return f"""Mode: REVIEW
STRICTLY READ-ONLY hostile review / Contradicteur for Lot {lid}: {lot['title']} (round {r}).
Do NOT edit any file. Output language: {language}. Return your structured review via `finish` matching the required JSON schema.
Auditor: {label}
Mandate: {mandate}
{ref_context}

Lot Scope IN: {json.dumps(lot['scope_in'], ensure_ascii=False)}
Lot Scope OUT (FORBIDDEN): {json.dumps(lot['scope_out'], ensure_ascii=False)}
Expected red-test strategy: {lot['red_test_strategy']} (observed: {red_proof_status})
Expected second-order scenario: {lot['second_order_scenario']}
Exit criteria: {json.dumps(lot['exit_criteria'], ensure_ascii=False)}
Implementer counter-proofs (if any): {json.dumps(impl_res.get('counter_proofs_if_any') or [], ensure_ascii=False)}

=== git status --short ===
{diff_snap['status']}

=== git diff --name-status (lot baseline -> current) ===
{diff_snap['name_status']}

=== git diff --stat (lot baseline -> current) ===
{diff_snap['stat']}

=== git diff (lot baseline -> current) ===
{diff_snap['diff']}

Universal attack axes:
{axes_text}

{domain_context}

Cite exact `file:line` and symbols. Set `auditor` to "{label}" and `verdict` to `"block"` if ANY real blocker, test-gaming/tautology, critical missed sibling, or forbidden scope leak exists; otherwise `"pass"`."""

        def _make_lot_critic(spec):
            label, agent_type, mandate = spec
            return agent(
                prompt=_build_critic_prompt(label, mandate),
                schema=CRITIC_SCHEMA,
                role=f"{lid} R{r} — {label}",
                type_name=agent_type,
                model="inherit",
                workspace="inherit",
            )

        use_cross_model = bool(cross_model_critic) and (
            cross_model_policy == "all" or lot.get("risk_level") == "high"
        )
        if use_cross_model:
            cross_prompt = _build_critic_prompt(
                f"cross-model:{cross_model_critic}",
                "Cross-family hostile Contradicteur: find correlated blind spots missed by the primary model family — broken invariants, subtle second-order state corruption, external-spec mismatches, test gaming, or missing edge cases.",
            )
            in_wf_reviews, cross_review = await asyncio.gather(
                parallel(critic_specs, _make_lot_critic),
                _run_cross_model_contradicteur(cross_prompt, CRITIC_SCHEMA),
            )
            critic_reviews = list(in_wf_reviews) + [cross_review]
        else:
            critic_reviews = await parallel(critic_specs, _make_lot_critic)

        log(
            f"[{lid}] R{r} jury verdicts: "
            + ", ".join(f"{c['auditor']}={c['verdict']}" for c in critic_reviews)
        )

        last_convergence = await agent(
            prompt=f"""Read-only convergence gate synthesizer for Lot {lid} (round {r}). Do NOT edit any file. Output language: {language}.
Inspect the stateless critic reports below, cross-check any disputed claim directly in code via `read_file` if needed, deduplicate findings, and decide `"PASS"` vs `"BLOCK"`.
Set `"BLOCK"` if ANY genuine blocker, test-gaming/tautological test on a critical invariant, critical missed sibling, or Scope OUT violation survives. Dismiss clear false positives in `dismissed_false_positives`.

Critic reports:
{json.dumps(critic_reviews, ensure_ascii=False, indent=2)}""",
            schema=CONVERGENCE_SCHEMA,
            role=f"{lid} R{r} — Convergence Gate",
            model="inherit",
            workspace="inherit",
        )

        if last_convergence["verdict"] == "PASS":
            converged = True
            log(f"[{lid}] CONVERGED on round {r}!")
            break

        if r == max_rounds_per_lot:
            campaign_state["halt_reason"] = (
                f"Lot {lid} did not converge after {max_rounds_per_lot} rounds; "
                f"{len(last_convergence.get('surviving_blockers', []))} blocker(s) remain."
            )
            break

        log(
            f"[{lid}] R{r} BLOCKED ({len(last_convergence.get('surviving_blockers', []))} blocker(s)); "
            "returning findings to implementer..."
        )
        impl_res = await implementer(
            f"""Round {r} Contradicteur Jury returned BLOCK.
Fix EVERY valid blocker, test-gaming issue, missed sibling, and scope violation below.
If any finding is genuinely a false positive, explain why with exact `file:line` proof in `counter_proofs_if_any`.
Never weaken tests or disable linters.

Convergence Gate Report:
{json.dumps(last_convergence, ensure_ascii=False, indent=2)}""",
            schema=IMPL_TURN_SCHEMA,
        )

    del implementer

    if not converged:
        campaign_state["status"] = "halted_on_lot"
        _upsert_lot_record(
            campaign_state,
            {
                "lot_id": lid,
                "title": lot["title"],
                "status": "failed_to_converge",
                "lot_start_sha": lot_start_sha,
                "lot_start_tree": lot_start_tree,
                "rounds_used": rounds_used,
                "red_proof_status": red_proof_status,
                "last_verify_results": last_verify_results,
                "last_convergence": last_convergence,
            },
        )
        _save_ledger(ledger_json_path, ledger_md_path, campaign_state)
        log(f"[{lid}] HALTED campaign cleanly. Ledger saved to {ledger_json_path}.")
        halted = True
        break

    # Optional post-lot command (e.g. heavy integration suite)
    post_lot_result = None
    if post_lot_cmd:
        post_lot_result = _run_shell(post_lot_cmd, verify_timeout_sec)
        if not post_lot_result["ok"]:
            campaign_state["status"] = "halted_post_lot_cmd"
            campaign_state["halt_reason"] = (
                f"Lot {lid} post_lot_cmd `{post_lot_cmd}` failed (rc={post_lot_result['returncode']})."
            )
            _upsert_lot_record(
                campaign_state,
                {
                    "lot_id": lid,
                    "title": lot["title"],
                    "status": "failed_post_lot_cmd",
                    "lot_start_sha": lot_start_sha,
                    "lot_start_tree": lot_start_tree,
                    "rounds_used": rounds_used,
                    "red_proof_status": red_proof_status,
                    "post_lot_result": post_lot_result,
                },
            )
            _save_ledger(ledger_json_path, ledger_md_path, campaign_state)
            halted = True
            break

    # Optional checkpoint commit (strictly obeying zero-AI-traces & forbidden paths guard)
    commit_sha = ""
    if auto_commit:
        bad_paths = _find_forbidden_git_paths()
        if bad_paths:
            campaign_state["status"] = "halted_hygiene_violation"
            campaign_state["halt_reason"] = (
                f"Refused auto_commit on Lot {lid}: forbidden agent/config paths in git status: {bad_paths}"
            )
            _save_ledger(ledger_json_path, ledger_md_path, campaign_state)
            halted = True
            break
        raw_msg = (impl_res.get("commit_message") or lot.get("commit_title") or f"chore({lid.lower()}): {lot['title']}").strip()
        first_line = raw_msg.splitlines()[0].strip()
        if AI_ATTRIBUTION_RE.search(first_line):
            first_line = f"fix({lid.lower()}): {lot['title']}"
        rc_add, _, err_add = _run_git(["add", "-A"])
        rc_cmt, _, err_cmt = _run_git(["commit", "-m", first_line]) if rc_add == 0 else (rc_add, "", err_add)
        if rc_cmt == 0:
            _, sha_out, _ = _run_git(["rev-parse", "--short", "HEAD"])
            commit_sha = sha_out.strip()
            log(f"[{lid}] Checkpoint committed: {commit_sha} — {first_line}")
        else:
            log(f"[{lid}] WARNING: git commit skipped/failed (rc={rc_cmt}): {err_cmt.strip()}")

    _upsert_lot_record(
        campaign_state,
        {
            "lot_id": lid,
            "title": lot["title"],
            "status": "verified",
            "lot_start_sha": lot_start_sha,
            "lot_start_tree": lot_start_tree,
            "commit_sha": commit_sha,
            "rounds_used": rounds_used,
            "red_proof_status": red_proof_status,
            "verify_summary": [
                {"cmd": v["cmd"], "ok": v["ok"], "duration_sec": v["duration_sec"]}
                for v in last_verify_results
            ],
            "post_lot_result": post_lot_result,
        },
    )
    _save_ledger(ledger_json_path, ledger_md_path, campaign_state)

# Phase 2: Post-Campaign Cross-Lot Integration Audit
final_integration = None
if not halted:
    phase("2. Post-Campaign Cross-Lot Integration Contradicteur")
    start_ref = campaign_state.get("campaign_start_tree") or campaign_state.get("campaign_start_sha") or "HEAD"
    cum_diff = _capture_diff(start_ref)
    final_verify = [_run_shell(cmd, verify_timeout_sec) for cmd in verify_commands]
    all_final_green = all(v["ok"] for v in final_verify)

    final_integration = await agent(
        prompt=f"""Read-only post-campaign CROSS-LOT integration audit in `{workspace_root}`.
Do NOT edit any file. Output language: {language}.

Campaign objective: {objective}
Completed lots:
{json.dumps(campaign_state['completed_lots'], ensure_ascii=False, indent=2)}

Final full verification results (all_green={all_final_green}):
{json.dumps(final_verify, ensure_ascii=False, indent=2)}

Cumulative diff stat since campaign start `{start_ref}`:
{cum_diff['stat']}

Changed files:
{cum_diff['name_status']}

Cumulative diff:
{cum_diff['diff']}

Focus specifically on INTERACTIONS BETWEEN LOTS:
1. Did a later lot silently break an invariant, helper, or assumption established by an earlier lot?
2. Are all original objective requirements satisfied end-to-end?
3. List exact `file:line` paths the Lead must personally `read_file` before closing (`top_paths_for_lead_verification`).
Set `overall_verdict` to `"BLOCK"` if `all_final_green` is False or any cross-lot regression exists; otherwise `"PASS_WITH_LEAD_CHECK"`.""",
        schema=FINAL_AUDIT_SCHEMA,
        role="Cross-Lot Integration Contradicteur",
        model="inherit",
        workspace="inherit",
    )
    campaign_state["final_verify"] = [
        {"cmd": v["cmd"], "ok": v["ok"], "duration_sec": v["duration_sec"]} for v in final_verify
    ]
    campaign_state["final_integration"] = final_integration
    campaign_state["status"] = (
        "completed_verified"
        if all_final_green and final_integration["overall_verdict"] == "PASS_WITH_LEAD_CHECK"
        else "completed_with_blockers"
    )
    _save_ledger(ledger_json_path, ledger_md_path, campaign_state)

output = {
    "ledger_json": str(ledger_json_path),
    "ledger_md": str(ledger_md_path),
    "state": campaign_state,
}
print(json.dumps(output, ensure_ascii=False, indent=2))
