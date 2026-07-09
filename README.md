# APU characterization

Host-CPU characterization instrument for LangGraph-style agent sessions.
This repository is a **standalone extract** of the `apu_characterization/` package
from [gnn-hls-accel](https://github.com/zjohnson2005/gnn-hls-accel), prepared for
collaborator handoff (Rithwik and others). The original monorepo is unchanged;
this tree is a copy, not a move.

## What this measures

Exclusive-nesting timers, thread-identity tracing (`instr_version >= 3`),
residual/audit gating (process CPU = tagged + residual; per-session residual
provenance gate < 15%), and a 14-task mixed suite.

Publishable baseline: live-OpenAI c=1 replication
(`apu_characterization/out/replication_remote_search_v3.json`, audit PASS,
n=5 seeds, Linux/WSL2). Quotable CPU shares still require
`VERIFIABLE_DATA.md` gates and `tools/validate_publishable.py`.

## Layout

Package root: `apu_characterization/`

- `harness/` - session runner, OrchEngine mirror, thread hooks, mock LLM/API
- `taxonomy.py` - functional CPU categories
- `tasks.py` / `profiles.py` - 14-task main pool
- `instr.py`, `thread_identity.py`, `audit.py`, `attribution.py`
- `experiments/` - live/mock drivers
- `tools/` - validate_publishable, sweep/latency-collapse reporters
- `tests/` - resolution, provenance, audit unit tests
- `fixtures/` - corpus + vectors
- `out/` - curated artifacts (see `out/ARTIFACT_NOTES.md`)

## Start here

| Doc | Purpose |
|-----|---------|
| `apu_characterization/METHODOLOGY.md` | Clocks and measurement model |
| `apu_characterization/VERIFIABLE_DATA.md` | What is quotable |
| `apu_characterization/STABILITY.md` | Stable vs in-flux surfaces |
| `apu_characterization/OPEN_QUESTIONS.md` | Open questions for adapters |
| `apu_characterization/RUNBOOK.md` | How to run |
| `apu_characterization/out/latency_collapse_promo_report.md` | Mock latency-collapse promotion |
| `apu_characterization/out/replication_remote_search_v3.md` | Publishable v3 summary |

## Install

From this repo root:

```
py -3 -m pip install -r apu_characterization/requirements-langgraph.txt
```

## Workflow

```
make apu-gate
make apu-replicate-v3
make apu-validate
```

Windows PowerShell (no make required):

```
.\apu_characterization\run_apu_gate.ps1
```

Never commit `OPENAI_API_KEY`; read it from the environment only.

## Provenance

Split from `gnn-hls-accel` for sharing the characterization instrument without
the rest of that monorepo. Keep publishability policy in
`VERIFIABLE_DATA.md` and the Cursor rule notes in mind before quoting CPU shares.

## Fixtures note

`apu_characterization/fixtures/vectors.npy` is large (~146 MB) and is not
shipped in this repo (GitHub 100 MB limit). Generate it locally:

```
py -3 apu_characterization/fixtures/generate_fixtures.py
```
