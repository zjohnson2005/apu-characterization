# Artifact notes (handoff)

Notes for raw JSON handed to collaborators. Prefer the companion `.md` summary
when one exists. All paths below are under `apu_characterization/out/`.

## `replication_remote_search_v3.json` (publishable c=1 baseline)

1. **Scope:** c=1 baseline (10 sessions per seed, sequential `workers=1`). This
   is not concurrency-scaling data. The live OpenAI concurrency ladder
   (`concurrency_sweep.json`) hit a provider rate-limit / throughput plateau
   near c=25 (~37-38 sessions/min at c=10 and c=25; collapse at c=50) while
   host CPU stayed ~1.5-2% of wall. That ladder is a separate, blocked track
   for host-bound N_max (see `METHODOLOGY.md` and `VERIFIABLE_DATA.md`).
2. **Task rotation:** Not every task appears in every seed. Per-task n varies.
   Treat tasks with n<3 as directional only (not headline-stable):
   - n=1: SO-01, SH-01 (SH-01 also excluded; see below)
   - n=2: SW-01, SH-02
   - n=3: CN-01, CH-01
   - n=4: FO-01, CH-02
   - n=5: LH-01, RH-01, RH-02, RE-01, RE-02, LH-02
   Source: `replication_remote_search_v3_per_task.md`.
3. **SH-01 exclusion:** n=1 anomaly (~97.6% FRAMEWORK). Live agent short-circuited
   the planned 10-turn search/calculator path to 3 remote searches. Excluded
   from equal-weight / pooled headline stats
   (`excluded_pending_investigation`). Root cause not investigated; see
   `SH01_DISPOSITION.md`. Audit still PASS; exclusion is hygiene, not a gate
   failure.
4. **Other caveats (from VERIFIABLE_DATA.md / replication summary):**
   - Quotable only with `--backend openai`, Linux/WSL2 resolution PASS,
     `instr_version` >= 3 measured thread-identity, per-session residual
     provenance < 15%, n>=5 seeds, and `validate_publishable.py` exit 0.
   - Remote search is a deliberate mock-HTTP deployment model (tool body
     off-host), not a claim about production search latency or a vendor API.
   - Tool bodies (local search regex, NumPy retrieve, SymPy calculator,
     bounded `code_exec`) are real; do not substitute sleeps when citing
     shares.
   - Platform: WSL2 baseline; native-VM Track A returned DELTA (footnote-grade;
     see `bare_metal_comparison.md`). Scheduling-sensitive categories carry a
     WSL2 platform caveat.
   - FO-01 is included (sweep canary); median residual ~7.9% of host, bounded
     <11% at c=1, under the 15% gate. See `FO01_RESIDUAL.md`.

## Other raw JSON often nearby

| Artifact | Validity | Note |
|----------|----------|------|
| `concurrency_sweep.json` | publishable ladder, rate-limit bound | Not host N_max; util ~2% |
| `concurrency_sweep_mock*.json` | `debug_only` | CPU-saturation / instr_mode arm only |
| `latency_collapse_promo_*.json` | `debug_only` | Mock LLM; see `latency_collapse_promo_report.md` |
| `*_debug.json` | never cite | Instrumentation tests |
