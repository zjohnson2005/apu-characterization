#!/usr/bin/env bash
# Mock CPU-saturation arm: scripted LLM (no OpenAI TPM), drive c until host
# CPU util binds or throughput stalls under load.
#
# result_validity = debug_only — NOT quotable for CPU-share headlines.
# Purpose: measured CPU-bound N_max / k after the openai ladder hit rate limits.
#
# Artifacts:
#   apu_characterization/out/concurrency_sweep_mock.json
#   apu_characterization/out/concurrency_sweep_mock.md
#   apu_characterization/out/mock_sweep.log / mock_sweep.state.json / mock_sweep.pid
#
# Usage:
#   bash apu_characterization/run_sweep_mock_saturation.sh [--allow-dirty] [--resume]
#   bash apu_characterization/run_sweep_mock_saturation.sh --worker ...  (internal)
set -euo pipefail
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:${HOME}/.local/bin:${PATH}"

if [[ -n "${APU_REPO_ROOT:-}" ]]; then
  REPO="${APU_REPO_ROOT}"
elif [[ -n "${BASH_SOURCE[0]:-}" && "${BASH_SOURCE[0]}" != bash && -f "${BASH_SOURCE[0]}" ]]; then
  REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
else
  REPO="$(cd "$(dirname "$0")/.." && pwd)"
fi
cd "${REPO}"
export APU_REPO_ROOT="${REPO}"
# shellcheck source=apu_env.sh
source "${REPO}/apu_characterization/apu_env.sh"

# Dense ladder into the extrapolated CPU-bound regime (~280–350).
# Start above the soft-throughput collapse (~c=50) so we can climb util.
LEVELS="${OE_MOCK_LEVELS:-50,100,150,200,300,400,500}"
SEEDS="${OE_MOCK_SEEDS:-0,1,2}"
LLM_SCALE="${OE_MOCK_LLM_SCALE:-0.01}"
STEM="concurrency_sweep_mock"
OUT_DIR="${REPO}/apu_characterization/out"
PID_FILE="${OUT_DIR}/mock_sweep.pid"
LOG_FILE="${OUT_DIR}/mock_sweep.log"
STATE_FILE="${OUT_DIR}/mock_sweep.state.json"

MODE="launcher"
ALLOW=""
RESUME=""
for arg in "$@"; do
  case "${arg}" in
    --worker) MODE="worker" ;;
    --allow-dirty) ALLOW="--allow-dirty" ;;
    --resume) RESUME="--resume" ;;
  esac
done

write_state() {
  local status="$1"
  python3 - "$status" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

status = sys.argv[1]
path = Path("apu_characterization/out/mock_sweep.state.json")
state = {}
if path.is_file():
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        state = {}
pid_file = Path("apu_characterization/out/mock_sweep.pid")
if pid_file.is_file():
    try:
        state["pid"] = int(pid_file.read_text().strip())
    except ValueError:
        pass
state["status"] = status
state.setdefault("started_at", datetime.now(timezone.utc).isoformat())
state["updated_at"] = datetime.now(timezone.utc).isoformat()
state["log"] = "apu_characterization/out/mock_sweep.log"
state["artifact"] = "apu_characterization/out/concurrency_sweep_mock.json"
state["report"] = "apu_characterization/out/concurrency_sweep_mock.md"
state["arm"] = "mock_cpu_saturation"
state["result_validity"] = "debug_only"
path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
PY
}

if [[ "${MODE}" == "worker" ]]; then
  VENV="${REPO}/.venv-wsl"
  # shellcheck source=/dev/null
  source "${VENV}/bin/activate"
  write_state "running"
  set +e
  python -m apu_characterization.experiments.concurrency_sweep \
    --backend scripted --levels "${LEVELS}" --seeds "${SEEDS}" \
    --llm-scale "${LLM_SCALE}" --search-locality remote \
    --stem "${STEM}" --no-anchor --saturate-on-cpu-only ${ALLOW} ${RESUME}
  rc=$?
  if [[ ${rc} -eq 0 ]]; then
    python apu_characterization/tools/sweep_report.py \
      --artifact "apu_characterization/out/${STEM}.json" \
      --out "apu_characterization/out/${STEM}_report.md" || rc=$?
    python apu_characterization/tools/sweep_figures.py \
      --artifact "apu_characterization/out/${STEM}.json" \
      --out-dir "apu_characterization/out/figures_mock" || true
  fi
  set -e
  if [[ ${rc} -eq 0 ]]; then
    write_state "done"
  else
    write_state "failed"
  fi
  exit ${rc}
fi

# ------------------------------------------------------------- launcher path
# Mock arm does not need OPENAI_API_KEY.
if [[ -z "${ALLOW}" ]] && [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
  echo "ERROR: uncommitted tracked changes. Commit first or pass --allow-dirty." >&2
  git status --short --untracked-files=no >&2
  exit 1
fi

if [[ ! -f "${REPO}/.venv-wsl/bin/activate" ]]; then
  bash apu_characterization/run_wsl_bootstrap.sh
fi

mkdir -p "${OUT_DIR}"
if [[ -f "${PID_FILE}" ]]; then
  old="$(cat "${PID_FILE}" 2>/dev/null || echo 0)"
  if kill -0 "${old}" 2>/dev/null; then
    echo "Mock saturation sweep already running (pid ${old}). Check ${LOG_FILE}." >&2
    exit 2
  fi
fi

echo "WARNING: mock-saturation arm is debug_only (scripted LLM). Not publishable for CPU shares." >&2
nohup bash -c "tr -d '\r' < apu_characterization/run_sweep_mock_saturation.sh | bash -s -- --worker ${ALLOW} ${RESUME}" \
  >> "${LOG_FILE}" 2>&1 &
echo $! > "${PID_FILE}"
write_state "running"

echo "Started mock CPU-saturation sweep pid=$(cat "${PID_FILE}")"
echo "Levels: ${LEVELS}, seeds: ${SEEDS}, llm-scale: ${LLM_SCALE}"
echo "Log:   ${LOG_FILE}"
echo "State: ${STATE_FILE}"
echo "Artifact: apu_characterization/out/${STEM}.json (debug_only)"
