#!/usr/bin/env bash
# Latency-collapse PROMOTION run (mock; result_validity stays debug_only).
#
# Differs from run_latency_collapse.sh (exploratory stripped n=3):
#   - --instr-mode throttle  (9.6% residual tax at c=100 vs stripped;
#     category shares usable; state the tax in captions)
#   - seeds 0,1,2,3,4        (n>=5)
#   - Groq-class band point: llm-scale 0.1667 ~ 300 ms median
#     (commercial fast-inference regime; 100-400 ms short-turn band)
#   - stem prefix latency_collapse_promo_ so exploratory artifacts stay intact
#   - self-describing --arm-label promotion block in every combined artifact
#   - load hygiene: refuses start if 1-min loadavg > 1.0; logs loadavg
#     before and after every batch
#   - after the main sweep, chains the retrieve-locality bounding variant
#     (never concurrently): scales 0.5556 and 0.0278, c=1, seeds 0,1,2,
#     --retrieve-locality remote, stems latency_collapse_promo_retr_*
#   - regenerates the promo report from promo + variant stems on success
#
# Scripted mock LLM: result_validity=debug_only. Quotable ONLY per the
# "Mock latency-collapse promotion class" section of VERIFIABLE_DATA.md
# (harness-floor band, per-category ms/turn composition, crossover range,
# mock caveat in every caption). NEVER production CPU shares or latency.
#
# Usage (WSL):
#   bash apu_characterization/run_latency_collapse_promote.sh [--allow-dirty]
#     launcher: backgrounds itself with nohup, writes
#     out/latency_collapse_promo.state.json (pid, status, started_at, log)
#   bash apu_characterization/run_latency_collapse_promote.sh --worker ...
#     internal: runs the sweep in the foreground (used by the launcher)
# Env: OE_LC_SCALES, OE_LC_LEVELS, OE_LC_SEEDS, OE_LC_INSTR_MODE,
#      OE_LC_STEM_PREFIX, OE_LC_RETR_SCALES, OE_LC_RETR_SEEDS,
#      OE_LC_MAX_LOADAVG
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

# 4000, 1000, 300 (Groq-band), 250, 100, 50, 20 ms nominal medians
SCALES="${OE_LC_SCALES:-2.2222 0.5556 0.1667 0.1389 0.0556 0.0278 0.0111}"
LEVELS="${OE_LC_LEVELS:-1 10}"
SEEDS="${OE_LC_SEEDS:-0,1,2,3,4}"
INSTR_MODE="${OE_LC_INSTR_MODE:-throttle}"
STEM_PREFIX="${OE_LC_STEM_PREFIX:-latency_collapse_promo}"
RETR_SCALES="${OE_LC_RETR_SCALES:-0.5556 0.0278}"
RETR_SEEDS="${OE_LC_RETR_SEEDS:-0,1,2}"
MAX_LOADAVG="${OE_LC_MAX_LOADAVG:-1.0}"

ARM_LABEL="mock-latency-sweep, seeded lognormal LLM (sigma 0.6), throttle instrumentation (9.6 percent residual tax at c=100 vs stripped), audit-gated, n=5"
RETR_ARM_LABEL="mock-latency-sweep retrieve-remote bounding variant, seeded lognormal LLM (sigma 0.6), throttle instrumentation, audit-gated, n=3, matched seeds vs primary"

OUT="${REPO}/apu_characterization/out"
mkdir -p "${OUT}"
LOG="${OUT}/latency_collapse_promo.log"
PID_FILE="${OUT}/latency_collapse_promo.pid"
STATE_FILE="${OUT}/latency_collapse_promo.state.json"

MODE="launcher"
ALLOW=""
for arg in "$@"; do
  case "${arg}" in
    --worker) MODE="worker" ;;
    --allow-dirty) ALLOW="--allow-dirty" ;;
  esac
done

write_state() {
  local status="$1"
  local phase="${2:-}"
  python3 - "$status" "$phase" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

status, phase = sys.argv[1], sys.argv[2]
path = Path("apu_characterization/out/latency_collapse_promo.state.json")
state = {}
if path.is_file():
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        state = {}
pid_file = Path("apu_characterization/out/latency_collapse_promo.pid")
if pid_file.is_file():
    try:
        state["pid"] = int(pid_file.read_text().strip())
    except ValueError:
        pass
state["status"] = status
if phase:
    state["phase"] = phase
state.setdefault("started_at", datetime.now(timezone.utc).isoformat())
state["updated_at"] = datetime.now(timezone.utc).isoformat()
state["log"] = "apu_characterization/out/latency_collapse_promo.log"
state["stem_prefix"] = "latency_collapse_promo"
state["report"] = "apu_characterization/out/latency_collapse_promo_report.md"
state["arm"] = "mock_latency_sweep_promotion"
state["result_validity"] = "debug_only"
path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
PY
}

loadavg_1min() {
  awk '{print $1}' /proc/loadavg
}

log_loadavg() {
  echo "loadavg ${1}: $(cat /proc/loadavg) ($(date -Is))"
}

refuse_if_loaded() {
  local load
  load="$(loadavg_1min)"
  if awk -v l="${load}" -v m="${MAX_LOADAVG}" 'BEGIN { exit !(l > m) }'; then
    echo "ERROR: 1-min loadavg ${load} > ${MAX_LOADAVG}; refusing to start" \
         "(load hygiene; wait for the host to go idle)" >&2
    exit 3
  fi
  echo "load hygiene OK: 1-min loadavg ${load} <= ${MAX_LOADAVG}"
}

# ---------------------------------------------------------------- worker path
if [[ "${MODE}" == "worker" ]]; then
  # shellcheck source=/dev/null
  source "${REPO}/.venv-wsl/bin/activate"
  exec >> "${LOG}" 2>&1

  echo "=== latency-collapse PROMOTION $(date -Is) ==="
  echo "result_validity=debug_only (scripted mock LLM, ${INSTR_MODE} instrumentation)"
  echo "arm: ${ARM_LABEL}"
  echo "scales: ${SCALES}  levels: ${LEVELS}  seeds: ${SEEDS}  instr_mode: ${INSTR_MODE}"
  echo "retrieve variant (chained after): scales ${RETR_SCALES}, c=1, seeds ${RETR_SEEDS}"

  refuse_if_loaded
  write_state "running" "main_sweep"

  rc=0
  set +e
  for scale in ${SCALES}; do
    for c in ${LEVELS}; do
      stem="${STEM_PREFIX}_s${scale}_c${c}"
      echo "=== ${stem} (median LLM ~$(python3 -c "print(round(1800 * ${scale}))") ms) $(date -Is) ==="
      log_loadavg "before ${stem}"
      python -m apu_characterization.experiments.concurrency_sweep \
        --backend scripted --levels "${c}" --seeds "${SEEDS}" \
        --llm-scale "${scale}" --search-locality remote \
        --stem "${stem}" --no-anchor --instr-mode "${INSTR_MODE}" \
        --instr-version 3 --no-saturate-stop \
        --arm-label "${ARM_LABEL}" ${ALLOW}
      rc=$?
      log_loadavg "after ${stem}"
      if [[ ${rc} -ne 0 ]]; then
        echo "ERROR: ${stem} exited ${rc}; aborting sweep" >&2
        break 2
      fi
    done
  done
  set -e

  if [[ ${rc} -eq 0 ]]; then
    echo "=== main sweep DONE; retrieve-locality variant $(date -Is) ==="
    write_state "running" "retrieve_variant"
    set +e
    for scale in ${RETR_SCALES}; do
      stem="${STEM_PREFIX}_retr_s${scale}_c1"
      echo "=== ${stem} (median LLM ~$(python3 -c "print(round(1800 * ${scale}))") ms, retrieve=remote) $(date -Is) ==="
      log_loadavg "before ${stem}"
      python -m apu_characterization.experiments.concurrency_sweep \
        --backend scripted --levels 1 --seeds "${RETR_SEEDS}" \
        --llm-scale "${scale}" --search-locality remote \
        --retrieve-locality remote \
        --stem "${stem}" --no-anchor --instr-mode "${INSTR_MODE}" \
        --instr-version 3 --no-saturate-stop \
        --arm-label "${RETR_ARM_LABEL}" ${ALLOW}
      rc=$?
      log_loadavg "after ${stem}"
      if [[ ${rc} -ne 0 ]]; then
        echo "ERROR: ${stem} exited ${rc}; aborting variant" >&2
        break
      fi
    done
    set -e
  fi

  if [[ ${rc} -eq 0 ]]; then
    write_state "running" "report"
    set +e
    python apu_characterization/tools/latency_collapse_report.py \
      --out-dir apu_characterization/out \
      --glob "latency_collapse_promo*_s*_c*.json" \
      --out apu_characterization/out/latency_collapse_promo_report.md
    rc=$?
    set -e
  fi

  if [[ ${rc} -eq 0 ]]; then
    write_state "done" "complete"
    echo "=== latency-collapse PROMOTION DONE $(date -Is) ==="
  else
    write_state "failed" ""
    echo "=== latency-collapse PROMOTION FAILED (rc=${rc}) $(date -Is) ==="
  fi
  exit ${rc}
fi

# -------------------------------------------------------------- launcher path
if [[ -z "${ALLOW}" ]] && [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
  echo "ERROR: uncommitted tracked changes. Commit first or pass --allow-dirty." >&2
  git status --short --untracked-files=no >&2
  exit 1
fi

if [[ ! -f "${REPO}/.venv-wsl/bin/activate" ]]; then
  bash apu_characterization/run_wsl_bootstrap.sh
fi

if [[ -f "${PID_FILE}" ]]; then
  old="$(cat "${PID_FILE}" 2>/dev/null || echo 0)"
  if kill -0 "${old}" 2>/dev/null; then
    echo "Promotion sweep already running (pid ${old}). Check ${LOG}." >&2
    exit 2
  fi
fi

refuse_if_loaded

echo "NOTE: promotion arm is debug_only (scripted mock LLM). Quotable only per"
echo "the 'Mock latency-collapse promotion class' in VERIFIABLE_DATA.md."
nohup bash -c "tr -d '\r' < apu_characterization/run_latency_collapse_promote.sh | bash -s -- --worker ${ALLOW}" \
  >> "${LOG}" 2>&1 &
echo $! > "${PID_FILE}"
write_state "running" "main_sweep"

echo "Started latency-collapse promotion sweep pid=$(cat "${PID_FILE}")"
echo "Scales: ${SCALES}, levels: ${LEVELS}, seeds: ${SEEDS}, instr_mode: ${INSTR_MODE}"
echo "Retrieve variant chained after main sweep: scales ${RETR_SCALES}, seeds ${RETR_SEEDS}"
echo "Log:   ${LOG}"
echo "State: ${STATE_FILE}"
echo "Report on success: apu_characterization/out/latency_collapse_promo_report.md (debug_only)"
