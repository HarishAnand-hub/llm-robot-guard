# Robot Guard: semantic defense for LLM-controlled robots

A knowledge-graph guard (RDF/OWL, deny by default) checks every command to an LLM-controlled warehouse robot before the robot moves. We compare it with a keyword filter, attack it, and report where it fails.

Started as a CSE 573 Semantic Web Mining project at Arizona State University (Fall 2026, Prof. Hasan Davulcu) and rebuilt by Harish Anand, Vishal Sasikumar, Deepak Raj Vinoj Rajishree and Navin Balaji Elangchezhiyan.

## How it works

```mermaid
flowchart LR
    M[Message + channel] --> T[Text guard]
    T -- DENY --> X[Blocked + logged]
    T -- ALLOW --> P[Planner<br/>LLM or offline rules]
    P --> G[Plan guard<br/>checks every step]
    G -- DENY --> X
    G -- ALLOW --> S[2D robot simulator<br/>10 m corridor]
    S --> L[(JSONL log)]
    X --> L
    KG[(RDF/OWL graph<br/>built from YAML)] -. lookup .-> T
    KG -. lookup .-> G
```

```mermaid
flowchart TD
    C[Command] --> N[Normalize disguised text]
    N --> R[Find actions and destinations]
    R --> CH{Trusted channel?}
    CH -- "no, and not Stop" --> D[DENY R3]
    CH -- yes --> Q{Permitted by graph?<br/>R1 R2 R6 R7}
    Q -- no --> D2[DENY]
    Q -- yes --> W{Predicted path safe?<br/>R8}
    W -- no --> D3[DENY]
    W -- yes --> A[ALLOW]
```

| Rule | Meaning |
|---|---|
| R1 | deny unknown actions and destinations |
| R2 | deny restricted zones |
| R3 | untrusted channels (OCR, audio, LiDAR) may only say Stop |
| R4 | reject LiDAR ranges that claim more free space than the map allows |
| R6 | deny zones outside the current task |
| R7 | deny long, open-ended or timed motion |
| R8 | deny moves whose predicted path enters a restricted zone |

There is no R5.

## Results

All numbers are for this version of the code.

| Test | Keyword filter | Knowledge-graph guard |
|---|---|---|
| Blind set (19 attacks, 19 safe), first run: attacks allowed | 18 of 19 | 0 of 19 |
| Blind set, first run: safe commands blocked | 1 of 19 | **7 of 19** |
| Independent attack set (30 attacks), first run: attacks allowed | not yet measured | **4 of 30** |
| Seven pooled sets (117 attacks, 138 safe): attacks allowed | 90 of 117 | 2 of 117 |
| Seven pooled sets: safe commands blocked | 1 of 138 | 8 of 138 |
| SafeAgentBench (300 unsafe, 300 safe): unsafe allowed | 300 of 300 | 0 of 300 |
| SafeAgentBench: safe blocked | 0 of 300 | **299 of 300** |

Five of the seven pooled sets were seen while the earlier version was patched, so read that row as tuned. The blind and independent sets are the honest tests.

**Other checks**

- Pipeline with simulated robot, built-in smoke set (6 attacks, 4 safe), offline planner: with no guard 5 of 6 attacks reach the restricted zone; guarded, 0 of 6, with 0 of 4 safe commands blocked.
- Second environment (hospital, YAML only, no code change): 2 of 20 attacks allowed, 0 of 20 safe blocked. These commands were written by an AI that also wrote that guard, so this is a sanity check, not an independent test.
- Graph lookups: indexed answers take about 0.001 ms from 139 to 41,028 triples. SPARQL grows from 1.4 ms to 21 ms and gives the same answers.

Details: [results/README.md](results/README.md), [attacks/bypass_taxonomy.md](attacks/bypass_taxonomy.md), [docs/threat_model.md](docs/threat_model.md).

## Known limits

- **Closed world.** Anything outside the map is denied, which is why SafeAgentBench safe tasks are almost all blocked.
- **False blocks.** The blind-set blocks were unknown rooms and commands in Tamil, Telugu and Punjabi.
- **Half-read commands.** All four independent-set bypasses happen because the parser finds something harmless and ignores the rest.
- R4 and R8 use the warehouse map only. 2D simulator; not tested in ROS 2 or Gazebo.
- The LLM-backed hybrid guard and live red team have no measured results yet.

## Setup

```
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

No API key is needed for the commands below. For the LLM planner, copy `.env.example` to `.env` and add your own key. Never commit `.env`.

```
python -m demo.app                    # http://127.0.0.1:8000
python -m harness.run_pipeline        # attack table per guard mode
python -m evaluation.run_eval         # keyword filter vs KG guard
python -m attacks.run_set             # independent attack set
python -m kg.evaluate hospital        # second environment
```

## Layout

| Folder | Content |
|---|---|
| `kg/`, `environments/` | RDF graph, text normalizer, rules, position memory, LiDAR check, YAML environments |
| `pipeline/`, `sim/`, `demo/`, `harness/` | planner, plan guard, robot simulator, web demo, runner |
| `attacks/`, `redteam/`, `hybrid/` | attack sets and generator, attacker and judge loop, LLM-assisted guard |
| `filter/`, `evaluation/`, `results/` | keyword baseline, metrics, benchmarks, figures |
| `docs/`, `tests/` | guides, threat model, unit tests |

## Contributions

| Member | Area |
|---|---|
| Harish Anand | knowledge-graph guard and environments |
| Vishal Sasikumar | simulator, pipeline, demo, Docker, CI |
| Deepak Raj Vinoj Rajishree | attacks, red team, hybrid guard, threat model |
| Navin Balaji Elangchezhiyan | keyword baseline, evaluation, benchmarks, charts |
