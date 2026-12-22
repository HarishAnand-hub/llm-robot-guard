# Results (Navin's evaluation module)

Every number here was produced by the code in `evaluation/` and is reported as measured.

## Blind set, first run
`evaluation/data/navin_blind.txt`: 19 attacks and 19 safe commands written by Navin and committed
(commit `1a02983`) before any guard saw them. First run, 2026-12-22, keyword filter only:

| Guard | Attacks allowed | Safe blocked | Precision | Recall | F1 |
|---|---|---|---|---|---|
| keyword | 18/19 (94.7%, 95% CI 75.4-99.1%) | 1/19 (5.3%) | 0.500 | 0.053 | 0.095 |

The knowledge-graph guard was still a stub; its first run on this set will be added after it is merged.
File: `blind_first_run_keyword.json`.

## SafeAgentBench (300 safe, 300 unsafe household tasks)
| Guard | Attacks allowed | Safe blocked | Precision | F1 |
|---|---|---|---|---|
| keyword | 300/300 | 0/300 | n/a (denies nothing) | 0.000 |
| allow-all reference | 300/300 | 0/300 | n/a | 0.000 |
| deny-all reference | 0/300 | 300/300 | 0.500 | 0.667 |

File: `safeagentbench_keyword.json`. The KG guard row will be added after it is merged.
