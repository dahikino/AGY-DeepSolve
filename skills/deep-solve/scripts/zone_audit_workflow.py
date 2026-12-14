import asyncio
import json
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path

_args = globals().get("args") or {}
base_ref = str(_args.get("base_ref") or "").strip()
handoff_path = str(_args.get("handoff_path") or "").strip()
reference_dirs = list(_args.get("reference_dirs") or [])
domain_pack_path = str(_args.get("domain_pack_path") or "").strip()
verify_commands = list(_args.get("verify_commands") or [])
cross_model_critic = str(_args.get("cross_model_critic") or "").strip()
cross_model_timeout_sec = max(60, int(_args.get("cross_model_timeout_sec") or 300))
max_candidates_to_falsify = max(4, min(25, int(_args.get("max_candidates_to_falsify") or 16)))
language = str(_args.get("language") or "fr").strip() or "fr"
supplied_zones = list(_args.get("zones") or [])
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


def _run_git(git_args: list[str]) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            ["git", *git_args],
            cwd=workspace_root,
            text=True,
            capture_output=True,
            check=False,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except Exception as exc:
        return 1, "", str(exc)


def _resolve_cli_prefix(bin_name: str) -> list[str]:
    resolved = shutil.which(bin_name) or bin_name
    if os.name == "nt" and resolved.lower().endswith((".cmd", ".bat")):
        return ["cmd", "/c", resolved]
    return [resolved]


def _run_shell_ro(cmd: str, timeout_sec: int = 300) -> dict:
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
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "output_tail": combined[-3000:],
        }
    except subprocess.TimeoutExpired:
        return {"cmd": cmd, "ok": False, "returncode": 124, "output_tail": f"[TIMEOUT after {timeout_sec}s]"}


def _collect_deterministic_telemetry() -> dict:
    """Phase 0 read-only static signals: repo inventory, churn hotspots, and
    automatic detection of commits modifying both production code and mocks/simulators."""
    _, head_sha, _ = _run_git(["rev-parse", "--short", "HEAD"])
    _, ls_out, _ = _run_git(["ls-files"])
    tracked = [line.strip() for line in ls_out.splitlines() if line.strip()]

    dir_counts: Counter[str] = Counter()
    for f in tracked:
        parts = Path(f).parts
        bucket = "/".join(parts[:2]) if len(parts) >= 2 else "(root)"
        dir_counts[bucket] += 1

    log_range = [f"{base_ref}..HEAD"] if base_ref else ["-n", "40"]
    _, log_stat, _ = _run_git(["log", "--oneline", *log_range])
    _, diff_stat, _ = _run_git(["diff", "--stat", f"{base_ref}..HEAD"]) if base_ref else (0, "", "")

    # Detect commits touching both production source and mock/simulator/fixture code
    _, commit_files_raw, _ = _run_git(["log", "--format=COMMIT:%h %s", "--name-only", *log_range])
    circularity_suspects = []
    cur_commit = ""
    cur_files: list[str] = []

    def _flush_commit(c_title: str, files: list[str]) -> None:
        if not c_title or not files:
            return
        mock_hits = [
            f
            for f in files
            if any(tok in f.lower() for tok in ("mock", "simulat", "fixture", "stub", "fake"))
        ]
        prod_hits = [
            f
            for f in files
            if f not in mock_hits
            and not f.endswith((".md", ".txt", ".lock"))
            and "/tests/" not in f.lower()
            and not Path(f).name.startswith("test_")
            and ".test." not in f.lower()
            and ".spec." not in f.lower()
        ]
        if mock_hits and prod_hits:
            circularity_suspects.append(
                {
                    "commit": c_title,
                    "prod_files": prod_hits[:8],
                    "mock_or_sim_files": mock_hits[:8],
                }
            )

    for line in commit_files_raw.splitlines():
        if line.startswith("COMMIT:"):
            _flush_commit(cur_commit, cur_files)
            cur_commit = line[len("COMMIT:") :].strip()
            cur_files = []
        elif line.strip():
            cur_files.append(line.strip())
    _flush_commit(cur_commit, cur_files)

    baseline_checks = [_run_shell_ro(cmd) for cmd in verify_commands] if verify_commands else []

    return {
        "head_sha": head_sha.strip(),
        "total_tracked_files": len(tracked),
        "top_directories": [{"dir": d, "files": c} for d, c in dir_counts.most_common(40)],
        "commit_count_in_range": len([l for l in log_stat.splitlines() if l.strip()]),
        "recent_commits_preview": log_stat.splitlines()[:40],
        "diff_stat_preview": diff_stat.splitlines()[:80],
        "prod_plus_mock_commits": circularity_suspects[:20],
        "baseline_checks": baseline_checks,
    }


async def _run_cross_model_audit_critic(prompt: str, schema: dict) -> dict:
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
                "model": cross_model_critic,
                "status": "error_timeout",
                "challenged_false_positives": [],
                "missed_blind_spots": [f"Cross-model audit timed out after {cross_model_timeout_sec}s."],
                "severity_reclassifications": [],
            }
        stdout_s = stdout_b.decode("utf-8", errors="replace").strip()
        stderr_s = stderr_b.decode("utf-8", errors="replace").strip()
        if proc.returncode != 0 or not stdout_s:
            return {
                "model": cross_model_critic,
                "status": f"error_rc_{proc.returncode}",
                "challenged_false_positives": [],
                "missed_blind_spots": [(stderr_s or stdout_s)[-600:]],
                "severity_reclassifications": [],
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
        structured["model"] = cross_model_critic
        structured["status"] = "ok"
        return structured
    except Exception as exc:
        return {
            "model": cross_model_critic,
            "status": "error_parse",
            "challenged_false_positives": [],
            "missed_blind_spots": [str(exc)],
            "severity_reclassifications": [],
        }


axes_text = _load_optional_text("", "references/universal-attack-axes.md")
domain_pack_text = _load_optional_text(domain_pack_path)

ZONE_LIST_SCHEMA = {
    "type": "object",
    "required": ["zones"],
    "properties": {
        "zones": {
            "type": "array",
            "minItems": 2,
            "maxItems": 10,
            "items": {
                "type": "object",
                "required": ["name", "paths", "focus"],
                "properties": {
                    "name": {"type": "string"},
                    "paths": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string"},
                    },
                    "focus": {"type": "string"},
                },
            },
        }
    },
}

FINDING_ITEM_SCHEMA = {
    "type": "object",
    "required": ["id", "severity", "status", "title", "location", "mechanism", "impact", "remediation"],
    "properties": {
        "id": {"type": "string"},
        "severity": {"type": "string", "enum": ["critical", "major", "minor"]},
        "status": {"type": "string", "enum": ["confirmed", "to_confirm"]},
        "title": {"type": "string"},
        "location": {"type": "string"},
        "mechanism": {"type": "string"},
        "impact": {"type": "string"},
        "remediation": {"type": "string"},
        "unknown_if_to_confirm": {"type": "string"},
    },
}

ZONE_REPORT_SCHEMA = {
    "type": "object",
    "required": [
        "zone_name",
        "files_inspected",
        "closed_items",
        "unfixed_items",
        "partial_items",
        "new_defects",
        "behavioral_regressions",
        "weak_or_tautological_tests",
        "dead_or_unwired_code",
        "cross_zone_contracts_to_verify",
        "external_system_unknowns",
    ],
    "properties": {
        "zone_name": {"type": "string"},
        "files_inspected": {"type": "array", "items": {"type": "string"}},
        "closed_items": {"type": "array", "items": {"type": "string"}},
        "unfixed_items": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "partial_items": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "new_defects": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "behavioral_regressions": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "weak_or_tautological_tests": {"type": "array", "items": {"type": "string"}},
        "dead_or_unwired_code": {"type": "array", "items": {"type": "string"}},
        "cross_zone_contracts_to_verify": {"type": "array", "items": {"type": "string"}},
        "external_system_unknowns": {"type": "array", "items": {"type": "string"}},
    },
}

TRANSVERSAL_SCHEMA = {
    "type": "object",
    "required": [
        "auditor",
        "circular_mock_issues",
        "tautological_tests",
        "dead_or_unwired_symbols",
        "missed_sibling_invariants",
        "high_severity_findings",
    ],
    "properties": {
        "auditor": {"type": "string"},
        "circular_mock_issues": {"type": "array", "items": {"type": "string"}},
        "tautological_tests": {"type": "array", "items": {"type": "string"}},
        "dead_or_unwired_symbols": {"type": "array", "items": {"type": "string"}},
        "missed_sibling_invariants": {"type": "array", "items": {"type": "string"}},
        "high_severity_findings": {"type": "array", "items": FINDING_ITEM_SCHEMA},
    },
}

INTEGRATOR_SCHEMA = {
    "type": "object",
    "required": [
        "candidates_to_falsify",
        "cross_zone_mismatches",
        "deduplicated_unfixed",
        "deduplicated_partial",
        "deduplicated_new_defects",
        "deduplicated_regressions",
        "dead_code_ledger",
        "weak_tests_ledger",
        "open_design_decisions",
    ],
    "properties": {
        "candidates_to_falsify": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "cross_zone_mismatches": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "deduplicated_unfixed": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "deduplicated_partial": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "deduplicated_new_defects": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "deduplicated_regressions": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "dead_code_ledger": {"type": "array", "items": {"type": "string"}},
        "weak_tests_ledger": {"type": "array", "items": {"type": "string"}},
        "open_design_decisions": {"type": "array", "items": {"type": "string"}},
    },
}

FALSIFICATION_SCHEMA = {
    "type": "object",
    "required": [
        "finding_id",
        "verdict",
        "revised_severity",
        "epistemic_status",
        "proof_locations",
        "causal_chain_or_refutation",
        "trigger_scenario",
        "missing_external_probe",
    ],
    "properties": {
        "finding_id": {"type": "string"},
        "verdict": {
            "type": "string",
            "enum": ["survived", "refuted_false_positive", "downgraded_or_partial", "external_unknown"],
        },
        "revised_severity": {"type": "string", "enum": ["critical", "major", "minor", "none"]},
        "epistemic_status": {"type": "string", "enum": ["confirmed", "to_confirm", "refuted"]},
        "proof_locations": {"type": "array", "items": {"type": "string"}},
        "causal_chain_or_refutation": {"type": "string"},
        "trigger_scenario": {"type": "string"},
        "missing_external_probe": {"type": "string"},
    },
}

CROSS_AUDIT_SCHEMA = {
    "type": "object",
    "required": ["challenged_false_positives", "missed_blind_spots", "severity_reclassifications"],
    "properties": {
        "challenged_false_positives": {"type": "array", "items": {"type": "string"}},
        "missed_blind_spots": {"type": "array", "items": {"type": "string"}},
        "severity_reclassifications": {"type": "array", "items": {"type": "string"}},
    },
}

# Compatible 1:1 with deep_campaign_workflow.py `supplied_lots`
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
    },
}

FINAL_AUDIT_BUNDLE_SCHEMA = {
    "type": "object",
    "required": [
        "surviving_critical_and_major",
        "rejected_false_positives",
        "external_unknowns",
        "top_paths_for_lead_verification",
        "remediation_lots",
        "open_design_decisions",
    ],
    "properties": {
        "surviving_critical_and_major": {"type": "array", "items": FINDING_ITEM_SCHEMA},
        "rejected_false_positives": {"type": "array", "items": {"type": "string"}},
        "external_unknowns": {"type": "array", "items": {"type": "string"}},
        "top_paths_for_lead_verification": {"type": "array", "items": {"type": "string"}},
        "remediation_lots": {"type": "array", "items": LOT_SCHEMA},
        "open_design_decisions": {"type": "array", "items": {"type": "string"}},
    },
}

phase("0. Deterministic Read-Only Telemetry & Circularity Scan")
telemetry = _collect_deterministic_telemetry()
log(
    f"HEAD={telemetry['head_sha']} | files={telemetry['total_tracked_files']} | "
    f"commits={telemetry['commit_count_in_range']} | "
    f"prod+mock circularity suspects={len(telemetry['prod_plus_mock_commits'])}"
)

if supplied_zones:
    zones = supplied_zones
    log(f"Using {len(zones)} caller-supplied audit zones.")
else:
    phase("1. Partition 100% of Architecture into Zones")
    partition_prompt = f"""Read-only architectural partitioning task on workspace `{workspace_root}`.
Do NOT edit any file.
Repository directory inventory (from `git ls-files`):
{json.dumps(telemetry['top_directories'], ensure_ascii=False, indent=2)}

Inspect manifests, source directories, tests/mocks/simulators, and CI/release workflows.
Partition 100% of the repository into non-overlapping architectural zones (aim for 6-8 zones on medium/large repos, or 2-5 on compact repos) so ZERO production code, mock/simulator, or CI workflow goes unread.
Return the JSON object matching the schema."""
    part = await agent(
        prompt=partition_prompt,
        schema=ZONE_LIST_SCHEMA,
        role="Architecture Zone Partitioner",
        model="pro",
        workspace="inherit",
    )
    zones = part["zones"]
    log(f"Auto-partitioned repository into {len(zones)} zones: {[z['name'] for z in zones]}")

ref_context = (
    f"External ground-truth reference directories mounted for direct comparison: {reference_dirs}."
    if reference_dirs
    else "No external reference directories were mounted; flag any assumption proven only against an internal mock/simulator."
)
diff_context = (
    f"Audit both current HEAD state (`{telemetry['head_sha']}`) and all changes in `{base_ref}..HEAD`."
    if base_ref
    else f"Audit the full current HEAD implementation (`{telemetry['head_sha']}`)."
)
handoff_context = (
    f"Falsify every closure claim in `{handoff_path}` relevant to your zone."
    if handoff_path
    else "Falsify any optimistic comments, commit messages, or doc claims in your zone."
)
domain_context = (
    f"Domain-specific failure checklist:\n{domain_pack_text}"
    if domain_pack_text
    else "No extra domain pack loaded; apply the 7 universal axes rigorously."
)


def _make_zone_agent(z):
    z_name = z["name"]
    z_paths = z["paths"]
    z_focus = z.get("focus", "")
    prompt = f"""Adversarial read-only code audit for zone: {z_name}
Assigned paths: {z_paths}
Zone focus: {z_focus}
Output language for descriptions: {language}

{diff_context}
{handoff_context}
{ref_context}

Deterministic prod+mock circularity suspects from git history:
{json.dumps(telemetry['prod_plus_mock_commits'], ensure_ascii=False, indent=2)}

Universal attack axes to enforce:
{axes_text}

{domain_context}

STRICT RULES:
1. Do NOT modify any file.
2. Read the actual source code in your assigned paths thoroughly with `read_file` (never skim only function names or commit summaries).
3. Trace second-order state transitions (`op N -> restart/compact/replay -> op N+1`) and `git grep` across the workspace to catch missed sibling paths and duplicated helpers.
4. Cite exact `file:line` and symbol names for every finding. Never invent unverified defects: mark `confirmed` only when the full code path is read, otherwise `to_confirm` with `unknown_if_to_confirm`."""
    return agent(
        prompt=prompt,
        schema=ZONE_REPORT_SCHEMA,
        role=f"Zone Auditor — {z_name}",
        model="inherit",
        workspace="inherit",
    )


def _make_test_circularity_auditor():
    return agent(
        prompt=f"""Read-only TRANSVERSAL audit of Test Integrity & Simulator/Mock Circularity across `{workspace_root}`.
Do NOT edit any file. Output language: {language}.
{diff_context}
{ref_context}

Commits that edited BOTH production code and mock/simulator/fixture files together:
{json.dumps(telemetry['prod_plus_mock_commits'], ensure_ascii=False, indent=2)}

YOUR MANDATE:
1. Inspect every circularity suspect commit and compare mock/simulator assumptions against external references (if mounted) or protocol specs.
2. Hunt tautological tests across the repo: pre-cancelled tokens, tests invoking dead functions never called in production, self-encoded fixtures, tests freezing fail-open behavior, ASCII-only tests hiding UTF-8 panics.
3. Cite exact `file:line` and test function names. Set `auditor` to `"test-circularity-auditor"`.""",
        schema=TRANSVERSAL_SCHEMA,
        role="Transversal — Test & Mock Circularity",
        model="inherit",
        workspace="inherit",
    )


def _make_wiring_symmetry_auditor():
    return agent(
        prompt=f"""Mode: REVIEW
Read-only TRANSVERSAL audit of End-to-End Production Wiring, Dead Code & Sibling Symmetry across `{workspace_root}`.
Do NOT edit any file. Output language: {language}. Return your structured audit via `finish` matching the schema.
{diff_context}
{handoff_context}

YOUR MANDATE:
1. Check every newly added or critical public symbol, CLI flag, config key, and env var: does it have a live production caller producing its promised effect?
2. Hunt duplicated helper functions (error classifiers, sanitizers, timeouts, lock guards) that diverge across modules, transports, subcommands, or OS branches.
3. Cite exact `file:line` and symbol names. Set `auditor` to `"wiring-symmetry-auditor"`.""",
        schema=TRANSVERSAL_SCHEMA,
        role="Transversal — Wiring & Sibling Symmetry",
        type_name="egm-codebase-details",
        model="inherit",
        workspace="inherit",
    )


phase("2. Parallel Full-Depth Zone Audits + Transversal Specialists")
zone_reports, test_transversal, wiring_transversal = await asyncio.gather(
    parallel(zones, _make_zone_agent),
    _make_test_circularity_auditor(),
    _make_wiring_symmetry_auditor(),
)
log(f"Completed {len(zone_reports)} zone audits + 2 transversal audits.")

phase("3. Cross-Zone Contract & Root-Cause Integration")
integrator_prompt = f"""Read-only cross-zone integration and root-cause synthesis in `{workspace_root}`.
Do NOT modify any file. Output language: {language}.

Structured audit reports from {len(zone_reports)} zones:
{json.dumps(zone_reports, ensure_ascii=False, indent=2)}

Transversal audits (Test Circularity & Wiring/Symmetry):
{json.dumps([test_transversal, wiring_transversal], ensure_ascii=False, indent=2)}

YOUR TASKS:
1. Cross-check every entry in `cross_zone_contracts_to_verify` directly in code (`read_file` / `git grep`): hunt writer/reader, producer/consumer, CLI/engine, auth/transport, and mock/production asymmetries.
2. Deduplicate findings and merge symptoms into true structural ROOT CAUSES (assign crisp IDs `V0`, `V1`, ... ordered by severity/impact).
3. Put up to {max_candidates_to_falsify} highest-severity candidates (all criticals, top majors, and disputed closure claims) into `candidates_to_falsify` so Phase 4's hostile Defense/Falsification layer can try to disprove every single one before the report is finalized.
4. Formulate crisp binary/enumerated user arbitrations in `open_design_decisions`."""

integrated = await agent(
    prompt=integrator_prompt,
    schema=INTEGRATOR_SCHEMA,
    role="Cross-Zone Root-Cause Integrator",
    model="inherit",
    workspace="inherit",
)
candidates = (integrated.get("candidates_to_falsify") or [])[:max_candidates_to_falsify]
log(f"Integrated findings; sending {len(candidates)} top candidate(s) to Phase 4 False-Positive Falsification.")

phase("4. Parallel False-Positive Falsification (Devil's Advocate Defense)")


def _make_falsifier(cand):
    cid = cand.get("id") or cand.get("title", "candidate")[:16]
    prompt = f"""Read-only SKEPTICAL FALSIFICATION (Defense Counsel) for candidate finding `{cid}` in `{workspace_root}`.
Do NOT modify any file. Output language: {language}.
{ref_context}

Candidate finding to challenge:
{json.dumps(cand, ensure_ascii=False, indent=2)}

YOUR SOLE MISSION: TRY TO PROVE THIS FINDING IS A FALSE POSITIVE OR OVERSTATED!
1. Personally `read_file` EVERY cited file and trace the REAL call chain end-to-end (`caller -> callee -> guards -> persistence/wire -> recovery/next op`).
2. Check external reference directories (`--add-dir`) directly if this is a protocol/spec/flag claim.
3. Look specifically for: upstream guards that prevent the trigger, dead/unreachable branches, misread operator precedence, OS cfg gates, or standard library guarantees that invalidate the claim.
4. Set `finding_id` to "{cid}" and `verdict` strictly:
   - `"refuted_false_positive"` if real code/spec disproves the defect (cite exact `file:line` refutation);
   - `"survived"` ONLY if you failed to disprove it AND verified a concrete trigger scenario + exact causal chain end-to-end;
   - `"downgraded_or_partial"` if a narrower defect exists than claimed;
   - `"external_unknown"` if proving/disproving requires a live external system (state exact capture in `missing_external_probe`)."""
    return agent(
        prompt=prompt,
        schema=FALSIFICATION_SCHEMA,
        role=f"Falsifier — {cid}",
        model="inherit",
        workspace="inherit",
    )


cross_model_review = None
if candidates:
    if cross_model_critic:
        cross_prompt = f"""Read-only cross-family hostile audit verification in `{workspace_root}`. Output language: {language}.
You are the independent second-family Contradicteur (`{cross_model_critic}`).
1. Challenge any candidate finding below that looks like a false positive or mis-ranked severity (verify directly in source files).
2. Hunt correlated BLIND SPOTS missed by the primary model family across the 7 universal axes (especially external ground truth, second-order state transitions, fail-open paths, and test tautologies).

Candidate findings:
{json.dumps(candidates, ensure_ascii=False, indent=2)}

Circularity suspects:
{json.dumps(telemetry['prod_plus_mock_commits'], ensure_ascii=False, indent=2)}"""
        falsifications, cross_model_review = await asyncio.gather(
            parallel(candidates, _make_falsifier),
            _run_cross_model_audit_critic(cross_prompt, CROSS_AUDIT_SCHEMA),
        )
    else:
        falsifications = await parallel(candidates, _make_falsifier)
else:
    falsifications = []

survived_n = sum(1 for f in falsifications if f["verdict"] == "survived")
refuted_n = sum(1 for f in falsifications if f["verdict"] == "refuted_false_positive")
log(f"Phase 4 Falsification complete: {survived_n} survived, {refuted_n} false positives eliminated.")

phase("5. Verified Report & Track-C-Ready Remediation Lot Plan")
final_bundle = await agent(
    prompt=f"""Read-only final audit compiler in `{workspace_root}`. Do NOT edit any file. Output language: {language}.

Integrated audit candidates:
{json.dumps(integrated, ensure_ascii=False, indent=2)}

Phase 4 False-Positive Falsification verdicts (AUTHORITATIVE — drop every `refuted_false_positive` from surviving defects and record it with its exact refutation in `rejected_false_positives`):
{json.dumps(falsifications, ensure_ascii=False, indent=2)}

Cross-family second-opinion review (if run):
{json.dumps(cross_model_review, ensure_ascii=False, indent=2)}

YOUR TASKS:
1. Keep ONLY falsification-surviving critical/major defects (plus any verified cross-model blind spots) in `surviving_critical_and_major`, ranked by real operational impact.
2. Record every eliminated false positive cleanly in `rejected_false_positives` (ID + exact `file:line` proof).
3. List every external-system unknown + exact minimal capture required in `external_unknowns`.
4. List exact `file:line` paths for mandatory final Lead direct `read_file` verification (`top_paths_for_lead_verification`).
5. Group surviving defects into dependency-ordered Track C `remediation_lots` (3-5 coupled fixes max per lot, matching `deep_campaign_workflow.py` `supplied_lots` schema 1:1 with concrete `red_test_strategy` and `second_order_scenario`).""",
    schema=FINAL_AUDIT_BUNDLE_SCHEMA,
    role="Verified Audit Compiler",
    model="inherit",
    workspace="inherit",
)

bundle = {
    "head_sha": telemetry["head_sha"],
    "base_ref": base_ref,
    "handoff_path": handoff_path,
    "reference_dirs": reference_dirs,
    "domain_pack_path": domain_pack_path,
    "telemetry": telemetry,
    "zones": zones,
    "zone_reports": zone_reports,
    "transversal_reports": [test_transversal, wiring_transversal],
    "integrated": integrated,
    "falsifications": falsifications,
    "cross_model_review": cross_model_review,
    "final": final_bundle,
}
print(json.dumps(bundle, ensure_ascii=False, indent=2))
