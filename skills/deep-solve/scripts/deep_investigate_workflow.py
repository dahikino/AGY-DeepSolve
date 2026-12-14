import json
from pathlib import Path

_args = globals().get("args") or {}
symptom = str(_args.get("symptom") or "").strip()
repro_info = str(_args.get("repro_info") or "").strip()
base_ref = str(_args.get("base_ref") or "").strip()
suspected_areas = list(_args.get("suspected_areas") or [])
reference_dirs = list(_args.get("reference_dirs") or [])
domain_pack_path = str(_args.get("domain_pack_path") or "").strip()
language = str(_args.get("language") or "fr").strip() or "fr"
workspace_root = WORKSPACES[0] if WORKSPACES else "."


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
if not symptom:
    raise ValueError("deep_investigate_workflow.py requires a non-empty `symptom` argument.")

EVIDENCE_SCHEMA = {
    "type": "object",
    "required": [
        "observed_code_paths",
        "recent_relevant_changes",
        "negative_space_working_paths",
        "unknowns",
    ],
    "properties": {
        "observed_code_paths": {"type": "array", "items": {"type": "string"}},
        "recent_relevant_changes": {"type": "array", "items": {"type": "string"}},
        "negative_space_working_paths": {"type": "array", "items": {"type": "string"}},
        "unknowns": {"type": "array", "items": {"type": "string"}},
    },
}

HYPOTHESIS_SCHEMA = {
    "type": "object",
    "required": [
        "id",
        "title",
        "proposed_mechanism",
        "paths_to_inspect",
        "discriminating_prediction_if_true",
        "falsification_condition_if_false",
    ],
    "properties": {
        "id": {"type": "string"},
        "title": {"type": "string"},
        "proposed_mechanism": {"type": "string"},
        "paths_to_inspect": {"type": "array", "items": {"type": "string"}},
        "discriminating_prediction_if_true": {"type": "string"},
        "falsification_condition_if_false": {"type": "string"},
    },
}

HYPOTHESIS_LIST_SCHEMA = {
    "type": "object",
    "required": ["hypotheses"],
    "properties": {
        "hypotheses": {
            "type": "array",
            "minItems": 3,
            "maxItems": 5,
            "items": HYPOTHESIS_SCHEMA,
        }
    },
}

FALSIFICATION_RESULT_SCHEMA = {
    "type": "object",
    "required": [
        "hypothesis_id",
        "verdict",
        "evidence_for",
        "evidence_against",
        "exact_locations",
        "minimal_discriminating_probe",
        "sibling_sites_if_true",
    ],
    "properties": {
        "hypothesis_id": {"type": "string"},
        "verdict": {"type": "string", "enum": ["refuted", "surviving", "inconclusive"]},
        "evidence_for": {"type": "array", "items": {"type": "string"}},
        "evidence_against": {"type": "array", "items": {"type": "string"}},
        "exact_locations": {"type": "array", "items": {"type": "string"}},
        "minimal_discriminating_probe": {"type": "string"},
        "sibling_sites_if_true": {"type": "array", "items": {"type": "string"}},
    },
}

SYNTHESIS_SCHEMA = {
    "type": "object",
    "required": [
        "ranked_surviving_hypotheses",
        "refuted_hypotheses_summary",
        "top_paths_for_lead_verification",
        "minimal_reproducer_plan",
        "sibling_sites_to_sweep",
        "recommended_fix_lot",
    ],
    "properties": {
        "ranked_surviving_hypotheses": {"type": "array", "items": {"type": "string"}},
        "refuted_hypotheses_summary": {"type": "array", "items": {"type": "string"}},
        "top_paths_for_lead_verification": {"type": "array", "items": {"type": "string"}},
        "minimal_reproducer_plan": {"type": "string"},
        "sibling_sites_to_sweep": {"type": "array", "items": {"type": "string"}},
        "recommended_fix_lot": {"type": "string"},
    },
}

diff_context = (
    f"Inspect git history since `{base_ref}..HEAD` for behavioral regressions."
    if base_ref
    else "Inspect recent relevant git history if helpful."
)
ref_context = (
    f"External reference directories mounted: {reference_dirs}."
    if reference_dirs
    else "No external reference directories mounted."
)
domain_context = (
    f"Domain-specific failure patterns:\n{domain_pack_text}"
    if domain_pack_text
    else ""
)

phase("1. Read-Only Symptom & Code Path Reconnaissance")
evidence = await agent(
    prompt=f"""Read-only root-cause reconnaissance in `{workspace_root}`. Do NOT edit any file. Output language: {language}.

Observed symptom: {symptom}
Repro / logs / env info: {repro_info}
Suspected areas: {json.dumps(suspected_areas, ensure_ascii=False)}
{diff_context}
{ref_context}

Trace the real execution paths with `read_file` and `git grep` (never rely on summaries or comments).
Cite exact `file:line` and symbol names. Capture negative space (what sibling paths still work).""",
    schema=EVIDENCE_SCHEMA,
    role="Symptom Evidence Collector",
    model="pro",
    workspace="inherit",
)
log(f"Mapped {len(evidence['observed_code_paths'])} code path observations.")

phase("2. Generate Competing Mutually Exclusive Hypotheses")
hyp_bundle = await agent(
    prompt=f"""Read-only hypothesis generation. Do NOT edit any file. Output language: {language}.

Observed symptom: {symptom}
Repro / env info: {repro_info}
Collected evidence:
{json.dumps(evidence, ensure_ascii=False, indent=2)}

Universal attack axes:
{axes_text}

{domain_context}

Generate 3 to 5 genuinely distinct, mutually exclusive hypotheses (IDs H1..Hk) covering different failure layers (e.g., external contract/wire mismatch, second-order state/replay transition, concurrency/OS/encoding boundary, error swallowing/fail-open, unwired config/caller path).
For each hypothesis, define a concrete discriminating prediction and an explicit falsification condition.""",
    schema=HYPOTHESIS_LIST_SCHEMA,
    role="Competing Hypotheses Generator",
    model="inherit",
    workspace="inherit",
)
hypotheses = hyp_bundle["hypotheses"]
log(f"Generated {len(hypotheses)} competing hypotheses: {[h['id'] for h in hypotheses]}")

phase("3. Parallel Adversarial Falsification")


def _make_falsifier(h):
    hid = h["id"]
    prompt = f"""Read-only hypothesis FALSIFICATION task for {hid}: {h['title']}.
Do NOT edit any file. Output language: {language}.

Your primary goal is to DISPROVE {hid} if possible — fight confirmation bias relentlessly.
Hypothesis details:
{json.dumps(h, ensure_ascii=False, indent=2)}

Observed symptom: {symptom}
Repro / env info: {repro_info}
{ref_context}

INSTRUCTIONS:
1. Read every file in `paths_to_inspect` and trace caller -> callee -> state/disk/wire -> next operation using `read_file` and `git grep`.
2. Actively look for code invariants, guards, or facts that REFUTE this hypothesis.
3. Mark `verdict`:
   - `"refuted"` if code/ref evidence disproves the mechanism;
   - `"surviving"` ONLY if the complete end-to-end failure chain is confirmed in source with exact `file:line`;
   - `"inconclusive"` if proving or disproving requires a runtime probe/external capture (specify it in `minimal_discriminating_probe`).
4. If surviving or inconclusive, `git grep` for sibling sites sharing the same bug pattern (`sibling_sites_if_true`).
5. Set `hypothesis_id` to "{hid}"."""
    return agent(
        prompt=prompt,
        schema=FALSIFICATION_RESULT_SCHEMA,
        role=f"Falsifier — {hid}",
        model="inherit",
        workspace="inherit",
    )


falsifications = await parallel(hypotheses, _make_falsifier)
log(
    "Falsification verdicts: "
    + ", ".join(f"{r['hypothesis_id']}={r['verdict']}" for r in falsifications)
)

phase("4. Root-Cause Synthesis & Minimal Reproducer Plan")
synthesis = await agent(
    prompt=f"""Read-only root-cause synthesis. Do NOT edit any file. Output language: {language}.

Symptom: {symptom}
Hypotheses:
{json.dumps(hypotheses, ensure_ascii=False, indent=2)}

Falsification results:
{json.dumps(falsifications, ensure_ascii=False, indent=2)}

Synthesize strictly from evidence:
1. Rank surviving hypotheses by direct proof strength; summarize refuted ones so we never revisit dead ends.
2. List exact `file:line` paths the Lead must personally `read_file` end-to-end (`top_paths_for_lead_verification`).
3. Define the smallest deterministic failing test or diagnostic command to prove the root cause (`minimal_reproducer_plan`).
4. Aggregate all sibling sites to sweep and propose a bounded Track B fix lot (red test first, minimal fix, second-order verification).""",
    schema=SYNTHESIS_SCHEMA,
    role="Root-Cause Synthesizer",
    model="inherit",
    workspace="inherit",
)

bundle = {
    "symptom": symptom,
    "evidence": evidence,
    "hypotheses": hypotheses,
    "falsifications": falsifications,
    "synthesis": synthesis,
}
print(json.dumps(bundle, ensure_ascii=False, indent=2))
