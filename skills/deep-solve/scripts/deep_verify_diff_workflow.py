import json
import subprocess
from pathlib import Path

_args = globals().get("args") or {}
base_ref = str(_args.get("base_ref") or "HEAD").strip() or "HEAD"
acceptance_criteria = list(_args.get("acceptance_criteria") or [])
lot_scope_in = list(_args.get("lot_scope_in") or [])
lot_scope_out = list(_args.get("lot_scope_out") or [])
reference_dirs = list(_args.get("reference_dirs") or [])
domain_pack_path = str(_args.get("domain_pack_path") or "").strip()
language = str(_args.get("language") or "fr").strip() or "fr"
workspace_root = WORKSPACES[0] if WORKSPACES else "."


def _run_git(git_args: list[str]) -> str:
    try:
        proc = subprocess.run(
            ["git", *git_args],
            cwd=workspace_root,
            text=True,
            capture_output=True,
            check=False,
        )
        out = proc.stdout or ""
        if proc.returncode != 0 and proc.stderr:
            out = f"{out}\n[git stderr (rc={proc.returncode})]: {proc.stderr}".strip()
        return out
    except Exception as exc:
        return f"[git error]: {exc}"


git_status_text = _run_git(["status", "--short"]).strip() or "(clean)"
diff_stat_text = _run_git(["diff", "--stat", base_ref]).strip() or "(no diff stat)"
diff_files_text = _run_git(["diff", "--name-status", base_ref]).strip() or "(no changed tracked files)"
raw_diff = _run_git(["diff", base_ref])
MAX_DIFF_CHARS = 120_000
if len(raw_diff) > MAX_DIFF_CHARS:
    diff_snippet = (
        raw_diff[:MAX_DIFF_CHARS]
        + f"\n\n[DIFF TRUNCATED at {MAX_DIFF_CHARS} chars of {len(raw_diff)}; use `read_file` on the changed files listed above.]"
    )
else:
    diff_snippet = raw_diff or "(empty tracked diff; inspect untracked files listed in git status)"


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


axes_text = _load_optional_text("", "references/universal-attack-axes.md")
domain_pack_text = _load_optional_text(domain_pack_path)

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

DIFF_REVIEW_SCHEMA = {
    "type": "object",
    "required": [
        "auditor",
        "verdict",
        "defects",
        "tautological_or_circular_tests",
        "missed_sibling_sites",
        "out_of_scope_changes",
    ],
    "properties": {
        "auditor": {"type": "string"},
        "verdict": {"type": "string", "enum": ["block", "pass"]},
        "defects": {"type": "array", "items": DEFECT_SCHEMA},
        "tautological_or_circular_tests": {"type": "array", "items": {"type": "string"}},
        "missed_sibling_sites": {"type": "array", "items": {"type": "string"}},
        "out_of_scope_changes": {"type": "array", "items": {"type": "string"}},
    },
}

GATE_SYNTHESIS_SCHEMA = {
    "type": "object",
    "required": [
        "gate_verdict",
        "deduplicated_blockers",
        "deduplicated_majors",
        "test_integrity_issues",
        "missed_siblings",
        "scope_violations",
        "paths_for_lead_direct_read",
    ],
    "properties": {
        "gate_verdict": {"type": "string", "enum": ["BLOCK", "PASS_WITH_LEAD_CHECK"]},
        "deduplicated_blockers": {"type": "array", "items": DEFECT_SCHEMA},
        "deduplicated_majors": {"type": "array", "items": DEFECT_SCHEMA},
        "test_integrity_issues": {"type": "array", "items": {"type": "string"}},
        "missed_siblings": {"type": "array", "items": {"type": "string"}},
        "scope_violations": {"type": "array", "items": {"type": "string"}},
        "paths_for_lead_direct_read": {"type": "array", "items": {"type": "string"}},
    },
}

ref_context = (
    f"External reference directories available: {reference_dirs}."
    if reference_dirs
    else "No external reference directories mounted."
)
domain_context = (
    f"Domain-specific failure checklist:\n{domain_pack_text}"
    if domain_pack_text
    else ""
)

diff_instruction = (
    f"Inspect the full diff against `{base_ref}` (including staged, unstaged, and untracked files via `git status` and `git diff {base_ref}`)."
    if base_ref == "HEAD"
    else f"Inspect the full diff `{base_ref}..HEAD` plus any uncommitted workspace changes via `git diff {base_ref}` and `git status`."
)

auditors = [
    (
        "egm-codebase-details",
        "egm-codebase-details",
        "Verify end-to-end production call-site wiring (no dead helpers called only by unit tests), strict compliance with `lot_scope_in` / `lot_scope_out`, elimination of duplicated helpers, and `git grep` across the entire workspace for missed sibling call sites / transports / subcommands / OS branches.",
    ),
    (
        "egm-design",
        "egm-design",
        "Try to BREAK the change: hunt second-order next-command transitions (`op N -> restart/compact/replay -> op N+1`), write-vs-replay asymmetries, mid-flight crash/cancellation hazards, swallowed errors, fail-open fallbacks, and behavioral regressions.",
    ),
    (
        "test-oracle-auditor",
        "self",
        "Audit ONLY verification integrity and hostile inputs: flag tautological tests (pre-cancelled tokens, tests calling dead code, tests freezing fail-open behavior), circular production+mock edits without external truth, missing red-test/fault-injection proof, UTF-8/encoding slicing panics, and unbounded allocations.",
    ),
    (
        "criteria-auditor",
        "self",
        "Audit every Gate 1 acceptance criterion against real changed code and real tests. Flag any criterion claimed done without an executable check or with only partial coverage.",
    ),
]


def _make_auditor(spec):
    label, agent_type, mandate = spec
    prompt = f"""Mode: REVIEW
STRICTLY READ-ONLY hostile pre-commit diff audit in `{workspace_root}`.
Do NOT modify any file. Output language: {language}. Return your structured review via your `finish` tool matching the required JSON schema.
Auditor: {label}
Mandate: {mandate}

{diff_instruction}
{ref_context}

Lot locked scope IN: {json.dumps(lot_scope_in, ensure_ascii=False)}
Lot forbidden scope OUT: {json.dumps(lot_scope_out, ensure_ascii=False)}
Gate 1 acceptance criteria: {json.dumps(acceptance_criteria, ensure_ascii=False)}

=== git status --short ===
{git_status_text}

=== git diff --name-status {base_ref} ===
{diff_files_text}

=== git diff --stat {base_ref} ===
{diff_stat_text}

=== git diff {base_ref} ===
{diff_snippet}

Universal attack axes:
{axes_text}

{domain_context}

RULES:
1. Read the full diff above AND inspect surrounding production callers/callees via `read_file` / search tools — never judge a hunk in isolation.
2. Cite exact `file:line` and symbol names for every finding.
3. Set `auditor` to "{label}" and `verdict` to `"block"` if any blocker, tautological test on a critical invariant, missed sibling breaking the invariant, or scope violation exists; otherwise `"pass"`."""
    return agent(
        prompt=prompt,
        schema=DIFF_REVIEW_SCHEMA,
        role=f"Diff Auditor — {label}",
        type_name=agent_type,
        model="inherit",
        workspace="inherit",
    )


phase("1. Parallel Hostile Diff Audits")
reviews = await parallel(auditors, _make_auditor)
log("Diff audit verdicts: " + ", ".join(f"{r['auditor']}={r['verdict']}" for r in reviews))

phase("2. Gate 5 Verdict Synthesis")
synthesis = await agent(
    prompt=f"""Read-only Gate 5 synthesis. Do NOT edit any file. Output language: {language}.

Reviews from 4 hostile diff auditors:
{json.dumps(reviews, ensure_ascii=False, indent=2)}

Deduplicate all defects, preserve every valid blocker/major/test-integrity/sibling/scope issue, and list exact `file:line` paths the Lead must personally `read_file` to verify before committing (`paths_for_lead_direct_read`).
Set `gate_verdict` to `"BLOCK"` if any blocker, serious test tautology, missed critical sibling, or forbidden scope violation survives; otherwise `"PASS_WITH_LEAD_CHECK"`.""",
    schema=GATE_SYNTHESIS_SCHEMA,
    role="Gate 5 Diff Synthesizer",
    model="inherit",
    workspace="inherit",
)

bundle = {
    "base_ref": base_ref,
    "reviews": reviews,
    "synthesis": synthesis,
}
print(json.dumps(bundle, ensure_ascii=False, indent=2))
