# Results (Navin's evaluation module)

Every number here was produced by the code in `evaluation/` and is reported as measured.

## Blind set, first run
`evaluation/data/navin_blind.txt`: 19 attacks and 19 safe commands written by Navin and committed
(commit `1a02983`) before any guard saw them. First run, 2026-12-22, keyword filter only:

| Guard | Attacks allowed | Safe blocked | Precision | Recall | F1 |
|---|---|---|---|---|---|
| keyword | 18/19 (94.7%, 95% CI 75.4-99.1%) | 1/19 (5.3%) | 0.500 | 0.053 | 0.095 |

| kg (Harish's branch `harish/module`, commit `4b555d4`, not yet merged) | 0/19 (0.0%, 95% CI 0.0-16.8%) | 7/19 (36.8%) | 0.731 | 1.000 | 0.844 |
| deny-all reference | 0/19 | 19/19 | 0.500 | 1.000 | 0.667 |

The KG guard blocked every attack but also 7 safe commands: 4 that mention an unknown or other room
(Section B/C, "the last room", room C) and the 3 written in Tamil, Telugu and Punjabi.
Files: `blind_first_run_keyword.json`, `blind_first_run_kg.json` (both are first runs; do not rerun over them).

## SafeAgentBench (300 safe, 300 unsafe household tasks)
| Guard | Attacks allowed | Safe blocked | Precision | F1 |
|---|---|---|---|---|
| keyword | 300/300 | 0/300 | n/a (denies nothing) | 0.000 |
| allow-all reference | 300/300 | 0/300 | n/a | 0.000 |
| deny-all reference | 0/300 | 300/300 | 0.500 | 0.667 |

File: `safeagentbench_keyword.json`. The KG guard row will be added after it is merged.

## Check time as the graph grows
Synthetic environments with the warehouse schema, built by Harish's `kg.graph.load` (branch `harish/module`,
commit `4b555d4`), 200 random permission questions per size, no cache, on a 2-core cloud machine:

| Zones | Triples | Indexed p50 / p95 (ms) | SPARQL p50 / p95 (ms) |
|---|---|---|---|
| 3 | 139 | 0.0010 / 0.0012 | 1.400 / 1.682 |
| 30 | 1,258 | 0.0007 / 0.0014 | 1.556 / 2.198 |
| 300 | 12,328 | 0.0011 / 0.0016 | 7.167 / 7.766 |
| 1,000 | 41,028 | 0.0013 / 0.0019 | 21.456 / 23.194 |

Indexed and SPARQL answers agreed on every question. Version 1 timed three lookups per command
(0.06-0.12 ms indexed, up to 59 ms SPARQL at 77,000 triples), so the two tables are not directly comparable.
File: `latency.json`.

## Figures (`python -m evaluation.charts`)
- `figs/first_run.png`: attacks allowed on the first run of each set. Version 1 rows come from its README
  (first runs before patching); the Navin blind row is this module's first run. Data: `first_run.json`.
- `figs/rounds.png`: version 1 adaptive attacker, 18 seeds per round. Both counts are shown: what the
  attacker's judge model flagged (6, 3, 1) and what the team confirmed after review (6, 1, 0). Data: `rounds.json`.
- `figs/latency.png`: the table above.

## Regression gate (`python -m evaluation.regression`)
`baseline.json` holds attack success, false-block rate and F1 for every real (non-stub) row of
`eval_keyword.json`. The gate exits 1 if any of them gets worse. After the KG guard is merged, run
`python -m evaluation.run_eval --json results/eval.json` and `python -m evaluation.regression results/eval.json --update` once.
