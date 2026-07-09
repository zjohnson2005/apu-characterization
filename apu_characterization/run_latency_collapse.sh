#!/usr/bin/env bash
# Latency-collapse sweep: median LLM latency vs harness-on-critical-path share.
#
# Sweeps --llm-scale at a fixed task suite (mixed pool, remote search) with
# STRIPPED instrumentation (no thread-identity observer effect), at c=1 and
# c=10 (sessions = workers = c, sweep convention). Scripted mock LLM ->
# result_validity = debug_only. NOT quotable for CPU-share headlines.
#
# llm-scale maps to median LLM latency: profiles pin llm_median_s = 1.8 for
# most tasks, scripted model sleeps lognormvariate(log(1.8 * scale), 0.6),
# so scale = target_ms / 1800. Default ladder ~= 4000, 1000, 250, 100, 50,
# 20 ms median. Turn-transition latency excludes the mock sleep.
#
# Artifacts: apu_characterization/out/latency_collapse_s{scale}_c{c}.json/.md
# Report:    python apu_characterization/tools/latency_collapse_report.py
#
# Usage (WSL):
#   bash apu_characterization/run_latency_collapse.sh [--allow-dirty]
# Env overrides: OE_LC_SCALES, OE_LC_LEVELS, OE_LC_SEEDS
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
# shellcheck source=/dev/null
source "${REPO}/.venv-wsl/bin/activate"

SCALES="${OE_LC_SCALES:-0.0111 0.0278 0.0556 0.1389 0.5556 2.2222}"
LEVELS="${OE_LC_LEVELS:-1 10}"
SEEDS="${OE_LC_SEEDS:-0,1,2}"

ALLOW=""
for arg in "$@"; do
  case "${arg}" in
    --allow-dirty) ALLOW="--allow-dirty" ;;
  esac
done

OUT="${REPO}/apu_characterization/out"
mkdir -p "${OUT}"
LOG="${OUT}/latency_collapse.log"
exec > >(tee -a "${LOG}") 2>&1

echo "=== latency-collapse sweep $(date -Is) ==="
echo "result_validity=debug_only (scripted mock LLM, stripped instrumentation)"
echo "scales: ${SCALES}  levels: ${LEVELS}  seeds: ${SEEDS}"

for scale in ${SCALES}; do
  for c in ${LEVELS}; do
    stem="latency_collapse_s${scale}_c${c}"
    echo "=== ${stem} (median LLM ~$(python3 -c "print(round(1800 * ${scale}))") ms) $(date -Is) ==="
    python -m apu_characterization.experiments.concurrency_sweep \
      --backend scripted --levels "${c}" --seeds "${SEEDS}" \
      --llm-scale "${scale}" --search-locality remote \
      --stem "${stem}" --no-anchor --instr-mode stripped \
      --instr-version 3 --no-saturate-stop ${ALLOW}
  done
done

echo "=== latency-collapse sweep DONE $(date -Is) ==="
