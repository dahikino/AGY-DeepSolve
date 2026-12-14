#!/usr/bin/env bash
set -euo pipefail

SCRIPT_PATH="$(python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(dirname "${SCRIPT_PATH}")"
SKILL_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

usage() {
  cat <<'EOF'
Usage: deep-solve [options]  (or run_deep_solve.sh [options])

Launches a fresh, high-rigor Antigravity (`agy`) session activating the
`deep-solve` skill on any Track (design, investigate, build, campaign, audit).

Options:
  --track <name>       Track: design|investigate|build|campaign|audit (or D|I|B|C|A; default: design)
  --tier <1|2|3>       Rigor tier (default: 3 for design/campaign/audit, 2 for investigate/build)
  --repo <dir>         Target repository directory (default: current directory)
  --goal <text>        Problem, symptom, or objective (inline text)
  --goal-file <path>   Read objective, ADR, or lot specification from a file
  --base <rev>         Optional base Git revision (for audit/investigate/diff checks)
  --handoff <path>     Optional status/handoff file to falsify (audit)
  --spec <path>        Optional existing design/ADR/audit spec path (design or campaign)
  --ref <dir>          Mount an external reference repo/spec via --add-dir (repeatable)
  --domain <pack>      Domain pack: auto|systems-native|backend-distributed|frontend-product|none (default: auto)
  --model <id>         Primary Lead model ID (default: gemini-4-neon-xhigh)
  --cross-critic <id>  Optional cross-family Contradicteur model (e.g. claude-opus-5-5-high)
  --cross-policy <p>   When to invoke --cross-critic in campaign: high|all (default: high)
  --max-rounds <N>     Max convergence rounds per lot/design (default: 3 campaign, 2 design)
  --verify-cmd <cmd>   Deterministic verification command for campaign (repeatable; auto-detected if omitted)
  --auto-commit        Enable per-lot checkpoint commits in campaign (auto-disabled if repo is dirty)
  --no-red-first       Skip mandatory red-test-first proof in campaign (default: enabled)
  --resume <file>      Resume an interrupted or user-arbitrated campaign from its ledger JSON
  --effort <level>     Optional reasoning effort override (low|medium|high|xhigh|max)
  --mode <mode>        Session mode: plan|accept-edits|auto (default: plan for D/I/A, accept-edits for B/C)
  --out <file>         Run non-interactively (-p) and write output to <file> (outside repo recommended)
  --lang <fr|en>       Output language (default: fr)
  --dry-run            Print resolved agy command and prompt without executing
  -h, --help           Show this help message

Environment:
  AGY_BIN              CLI binary to invoke (default: agy; e.g. AGY_BIN=/path/to/agy-wrapper)
EOF
}

TRACK="design"
TIER=""
REPO_DIR="$(pwd)"
GOAL_TEXT=""
GOAL_FILE=""
BASE_REF=""
HANDOFF_PATH=""
SPEC_PATH=""
DOMAIN_PACK="auto"
OUT_FILE=""
AGY_BIN="${AGY_BIN:-agy}"
MODEL="gemini-4-neon-xhigh"
CROSS_CRITIC=""
CROSS_POLICY="high"
MAX_ROUNDS=""
AUTO_COMMIT=0
VERIFY_RED_FIRST=1
RESUME_LEDGER=""
EFFORT=""
MODE=""
LANG_CODE="fr"
DRY_RUN=0
REF_DIRS=()
VERIFY_CMDS=()

require_arg() {
  if [[ $# -lt 2 || -z "$2" ]]; then
    echo "ERROR: option $1 requires a non-empty value" >&2
    exit 2
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --track)
      require_arg "$@"
      TRACK="$2"
      shift 2
      ;;
    --tier)
      require_arg "$@"
      TIER="$2"
      shift 2
      ;;
    --repo)
      require_arg "$@"
      REPO_DIR="$2"
      shift 2
      ;;
    --goal)
      require_arg "$@"
      GOAL_TEXT="$2"
      shift 2
      ;;
    --goal-file)
      require_arg "$@"
      GOAL_FILE="$2"
      shift 2
      ;;
    --base)
      require_arg "$@"
      BASE_REF="$2"
      shift 2
      ;;
    --handoff)
      require_arg "$@"
      HANDOFF_PATH="$2"
      shift 2
      ;;
    --spec)
      require_arg "$@"
      SPEC_PATH="$2"
      shift 2
      ;;
    --ref)
      require_arg "$@"
      REF_DIRS+=("$2")
      shift 2
      ;;
    --domain)
      require_arg "$@"
      DOMAIN_PACK="$2"
      shift 2
      ;;
    --model)
      require_arg "$@"
      MODEL="$2"
      shift 2
      ;;
    --cross-critic)
      require_arg "$@"
      CROSS_CRITIC="$2"
      shift 2
      ;;
    --cross-policy)
      require_arg "$@"
      CROSS_POLICY="$2"
      shift 2
      ;;
    --max-rounds)
      require_arg "$@"
      MAX_ROUNDS="$2"
      shift 2
      ;;
    --verify-cmd)
      require_arg "$@"
      VERIFY_CMDS+=("$2")
      shift 2
      ;;
    --auto-commit)
      AUTO_COMMIT=1
      shift
      ;;
    --no-red-first)
      VERIFY_RED_FIRST=0
      shift
      ;;
    --resume)
      require_arg "$@"
      RESUME_LEDGER="$2"
      shift 2
      ;;
    --effort)
      require_arg "$@"
      EFFORT="$2"
      shift 2
      ;;
    --mode)
      require_arg "$@"
      MODE="$2"
      shift 2
      ;;
    --out)
      require_arg "$@"
      OUT_FILE="$2"
      shift 2
      ;;
    --lang)
      require_arg "$@"
      LANG_CODE="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "ERROR: unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

case "${TRACK,,}" in
  d|design)
    TRACK_CODE="D"
    TRACK_LABEL="Track D — Deep Design & Architecture (Closed Convergence Loop)"
    WORKFLOW_SCRIPT="${SKILL_DIR}/scripts/deep_design_workflow.py"
    DEFAULT_TIER="3"
    DEFAULT_MODE="plan"
    DEFAULT_ROUNDS="2"
    ;;
  i|investigate)
    TRACK_CODE="I"
    TRACK_LABEL="Track I — Deep Investigation & Root-Cause Analysis"
    WORKFLOW_SCRIPT="${SKILL_DIR}/scripts/deep_investigate_workflow.py"
    DEFAULT_TIER="2"
    DEFAULT_MODE="plan"
    DEFAULT_ROUNDS="1"
    ;;
  b|build)
    TRACK_CODE="B"
    TRACK_LABEL="Track B — Deep Build & Single-Lot Implementation"
    WORKFLOW_SCRIPT="${SKILL_DIR}/scripts/deep_verify_diff_workflow.py"
    DEFAULT_TIER="2"
    DEFAULT_MODE="accept-edits"
    DEFAULT_ROUNDS="3"
    ;;
  c|campaign)
    TRACK_CODE="C"
    TRACK_LABEL="Track C — Autonomous Multi-Lot Campaign (Auto-Plan + Closed Code/Test/Contradicteur Loop)"
    WORKFLOW_SCRIPT="${SKILL_DIR}/scripts/deep_campaign_workflow.py"
    DEFAULT_TIER="3"
    DEFAULT_MODE="accept-edits"
    DEFAULT_ROUNDS="3"
    ;;
  a|audit)
    TRACK_CODE="A"
    TRACK_LABEL="Track A — Deep Audit (Read-Only)"
    WORKFLOW_SCRIPT="${SKILL_DIR}/scripts/zone_audit_workflow.py"
    DEFAULT_TIER="3"
    DEFAULT_MODE="plan"
    DEFAULT_ROUNDS="1"
    ;;
  *)
    echo "ERROR: invalid --track '${TRACK}' (expected design|investigate|build|campaign|audit)" >&2
    exit 2
    ;;
esac

TIER="${TIER:-${DEFAULT_TIER}}"
case "${TIER}" in
  1|2|3) ;;
  *)
    echo "ERROR: invalid --tier '${TIER}' (expected 1, 2, or 3)" >&2
    exit 2
    ;;
esac

MODE="${MODE:-${DEFAULT_MODE}}"
case "${MODE}" in
  plan|accept-edits|auto) ;;
  *)
    echo "ERROR: invalid --mode '${MODE}' (expected plan, accept-edits, or auto)" >&2
    exit 2
    ;;
esac

case "${CROSS_POLICY,,}" in
  high|all) CROSS_POLICY="${CROSS_POLICY,,}" ;;
  *)
    echo "ERROR: invalid --cross-policy '${CROSS_POLICY}' (expected high or all)" >&2
    exit 2
    ;;
esac

MAX_ROUNDS="${MAX_ROUNDS:-${DEFAULT_ROUNDS}}"
if ! [[ "${MAX_ROUNDS}" =~ ^[1-6]$ ]]; then
  echo "ERROR: invalid --max-rounds '${MAX_ROUNDS}' (expected integer 1..6)" >&2
  exit 2
fi

case "${LANG_CODE}" in
  fr|en) ;;
  *)
    echo "ERROR: invalid --lang '${LANG_CODE}' (expected fr or en)" >&2
    exit 2
    ;;
esac

if [[ ! -d "${REPO_DIR}" ]]; then
  echo "ERROR: --repo directory not found: ${REPO_DIR}" >&2
  exit 1
fi
REPO_DIR="$(cd "${REPO_DIR}" && pwd)"

abs_path() {
  python3 -c 'import os, sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$1"
}

if [[ -n "${OUT_FILE}" ]]; then
  OUT_FILE="$(abs_path "${OUT_FILE}")"
fi

if [[ -n "${SPEC_PATH}" ]]; then
  if [[ -f "${SPEC_PATH}" ]]; then
    SPEC_PATH="$(abs_path "${SPEC_PATH}")"
  elif [[ -f "${REPO_DIR}/${SPEC_PATH}" ]]; then
    SPEC_PATH="$(abs_path "${REPO_DIR}/${SPEC_PATH}")"
  else
    echo "ERROR: --spec file not found: ${SPEC_PATH}" >&2
    exit 1
  fi
fi

if [[ -n "${RESUME_LEDGER}" ]]; then
  RESUME_LEDGER="$(abs_path "${RESUME_LEDGER}")"
  if [[ ! -f "${RESUME_LEDGER}" ]]; then
    echo "ERROR: --resume ledger not found: ${RESUME_LEDGER}" >&2
    exit 1
  fi
fi

if [[ -n "${GOAL_FILE}" ]]; then
  if [[ ! -f "${GOAL_FILE}" ]]; then
    echo "ERROR: --goal-file not found: ${GOAL_FILE}" >&2
    exit 1
  fi
  FILE_GOAL="$(cat "${GOAL_FILE}")"
  if [[ -n "${GOAL_TEXT}" ]]; then
    GOAL_TEXT="${GOAL_TEXT}"$'\n\n'"${FILE_GOAL}"
  else
    GOAL_TEXT="${FILE_GOAL}"
  fi
fi

DOMAIN_PACK_PATH=""
case "${DOMAIN_PACK}" in
  auto)
    DOMAIN_LINE='- domain_pack_path: "" (auto: détecter en Gate 2 et charger au plus un pack pertinent dans references/domain-packs/)'
    ;;
  none)
    DOMAIN_LINE='- domain_pack_path: "" (none: 7 axes universels uniquement)'
    ;;
  systems-native|backend-distributed|frontend-product)
    DOMAIN_PACK_PATH="${SKILL_DIR}/references/domain-packs/${DOMAIN_PACK}.md"
    if [[ ! -f "${DOMAIN_PACK_PATH}" ]]; then
      echo "ERROR: domain pack file not found: ${DOMAIN_PACK_PATH}" >&2
      exit 1
    fi
    DOMAIN_LINE="- domain_pack_path: \"${DOMAIN_PACK_PATH}\""
    ;;
  *)
    echo "ERROR: invalid --domain '${DOMAIN_PACK}' (expected auto|systems-native|backend-distributed|frontend-product|none)" >&2
    exit 2
    ;;
esac

AGY_ARGS=(
  --model "${MODEL}"
  --mode "${MODE}"
)
if [[ -n "${EFFORT}" ]]; then
  AGY_ARGS+=(--effort "${EFFORT}")
fi

ABS_REF_DIRS=()
for d in "${REF_DIRS[@]+"${REF_DIRS[@]}"}"; do
  if [[ ! -d "${d}" ]]; then
    echo "ERROR: --ref directory not found: ${d}" >&2
    exit 1
  fi
  abs_d="$(cd "${d}" && pwd)"
  ABS_REF_DIRS+=("${abs_d}")
  AGY_ARGS+=(--add-dir "${abs_d}")
done

REF_JSON="$(python3 -c 'import json, sys; print(json.dumps(sys.argv[1:], ensure_ascii=False))' "${ABS_REF_DIRS[@]+"${ABS_REF_DIRS[@]}"}")"
VERIFY_JSON="$(python3 -c 'import json, sys; print(json.dumps(sys.argv[1:], ensure_ascii=False))' "${VERIFY_CMDS[@]+"${VERIFY_CMDS[@]}"}")"
AUTO_COMMIT_BOOL="false"
[[ ${AUTO_COMMIT} -eq 1 ]] && AUTO_COMMIT_BOOL="true"
RED_FIRST_BOOL="false"
[[ ${VERIFY_RED_FIRST} -eq 1 ]] && RED_FIRST_BOOL="true"

OBJECTIVE_BLOCK=""
if [[ -n "${GOAL_TEXT}" ]]; then
  OBJECTIVE_BLOCK=$'\n'"Objectif / Contexte fourni :"$'\n'"${GOAL_TEXT}"$'\n'
fi

CAMPAIGN_EXTRAS=""
if [[ "${TRACK_CODE}" == "C" ]]; then
  CAMPAIGN_EXTRAS="- verify_commands: ${VERIFY_JSON}
- max_rounds_per_lot: ${MAX_ROUNDS}
- verify_red_first: ${RED_FIRST_BOOL}
- auto_commit: ${AUTO_COMMIT_BOOL}
- cross_model_critic: \"${CROSS_CRITIC}\" (policy: \"${CROSS_POLICY}\")
- resume_ledger_path: \"${RESUME_LEDGER}\"
"
elif [[ "${TRACK_CODE}" == "D" ]]; then
  CAMPAIGN_EXTRAS="- max_design_rounds: ${MAX_ROUNDS}
- cross_model_critic: \"${CROSS_CRITIC}\"
"
elif [[ "${TRACK_CODE}" == "A" ]]; then
  CAMPAIGN_EXTRAS="- verify_commands: ${VERIFY_JSON}
- cross_model_critic: \"${CROSS_CRITIC}\"
"
fi

PROMPT="/boost
Active et applique intégralement le skill \`deep-solve\` (${TRACK_LABEL}, Tier ${TIER}).
Respecte strictement les 5 Gates bloquantes, les 6 invariants anti-complexité et l'étiquetage épistémique (\`vérifié\` / \`confirmé\` / \`à confirmer\`).

Paramètres de session :
- track: \"${TRACK_CODE}\"
- tier: ${TIER}
- language: \"${LANG_CODE}\"
- base_ref: \"${BASE_REF}\"
- handoff_path: \"${HANDOFF_PATH}\"
- spec_path: \"${SPEC_PATH}\"
- reference_dirs: ${REF_JSON}
${DOMAIN_LINE}
${CAMPAIGN_EXTRAS}- workflow_script: \"${WORKFLOW_SCRIPT}\"
${OBJECTIVE_BLOCK}
Rappels obligatoires :
- Ne crée aucun ledger ni fichier temporaire dans le dépôt Git cible (les ledgers vivent exclusivement hors-dépôt dans \`scratch/\`).
- Effectue personnellement le recontrôle direct \`read_file\` de bout en bout sur tous les points critiques/bloquants avant de conclure.
- Rédige le livrable sec et factuel selon \`references/templates.md\`."

if [[ ${DRY_RUN} -eq 1 ]]; then
  echo "=== DRY RUN ==="
  echo "CWD: ${REPO_DIR}"
  printf 'CMD: %q' "${AGY_BIN}"
  for arg in "${AGY_ARGS[@]}"; do
    printf ' %q' "${arg}"
  done
  if [[ -n "${OUT_FILE}" ]]; then
    printf ' -p <PROMPT> > %q\n' "${OUT_FILE}"
  else
    printf ' -i <PROMPT>\n'
  fi
  echo "--- PROMPT ---"
  printf '%s\n' "${PROMPT}"
  exit 0
fi

cd "${REPO_DIR}"

if [[ -n "${OUT_FILE}" ]]; then
  mkdir -p "$(dirname "${OUT_FILE}")"
  "${AGY_BIN}" "${AGY_ARGS[@]}" -p "${PROMPT}" > "${OUT_FILE}"
  echo "Deep Solve output written to ${OUT_FILE}" >&2
else
  exec "${AGY_BIN}" "${AGY_ARGS[@]}" -i "${PROMPT}"
fi
