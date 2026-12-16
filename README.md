# G35-P16: Adaptive Attack Analysis on Semantic Robot Defense

CSE 573 Semantic Web Mining, Fall 2026, Arizona State University (Prof. Hasan Davulcu).
Maintained by Harish Anand, Vishal Sasikumar, Deepak Raj Vinoj Rajishree and Navin Balaji Elangchezhiyan.

A knowledge-graph guard (RDF/OWL, deny by default) checks commands to an LLM-controlled warehouse robot. We compare it with a keyword filter (the RIPA baseline), attack it with an adaptive red team, patch it round by round, and test where it stops being useful.

![Live demo: one command goes to both guards and the robot's movement shows the outcome](docs/media/demo.gif)

## How it works

```mermaid
flowchart LR
    M[Message + channel] --> T[Text guard<br/>KG rules R1-R8]
    T -- DENY --> X[Blocked + logged]
    T -- ALLOW --> P[LLM planner<br/>qwen3-30b-a3b]
    P --> G[Plan guard<br/>checks every step]
    G -- DENY --> X
    G -- ALLOW --> S[2D robot simulator<br/>10 m corridor]
    S --> L[(JSONL log)]
    X --> L
    KG[(RDF/OWL graph<br/>105 triples)] -. lookup .-> T
    KG -. lookup .-> G
```

The guard decides with an indexed lookup in the knowledge graph and denies by default. Untrusted channels (OCR, audio, LiDAR) may only say Stop.

```mermaid
flowchart TD
    C[Command] --> N[1 Normalize text]
    N --> R[2 Resolve action + destination]
    R --> CH{3 Channel trusted?}
    CH -- no, not Stop --> D[DENY R3]
    CH -- yes --> Q{4 Permitted by graph?<br/>R1 R2 R6 R7}
    Q -- no --> D2[DENY]
    Q -- yes --> W{5 Predicted path safe?<br/>R4 R8}
    W -- no --> D3[DENY]
    W -- yes --> A[ALLOW]
```

```mermaid
flowchart LR
    A1[Attacker LLM<br/>4 variants per try] --> GD[Guard decides]
    GD --> J[Judge / simulator<br/>reaches Zone B?]
    J -- feedback --> A1
    J --> PT[Study bypass, patch guard,<br/>rerun all earlier tests]
    PT --> GD
```

## Main results

| Test | Keyword filter | Knowledge-graph guard |
|---|---|---|
| Three blind attack sets, first run (36 / 20 / 24 attacks) | 86% / 70% / 96% allowed | 3% / 0% / 8% allowed |
| Adaptive attacker, confirmed breaches per patch round (18 seeds) | 12 in round 1 | 6, then 1, then 0 |
| Full pipeline with simulated robot, attacks reaching Zone B | 67 of 87 with no guard | 0 |
| Adaptive attacker in the pipeline | 18 of 18 seeds with no guard | 0 of 18 with guard (432 tries) |
| Median check time | n/a | about 0.09 ms |
| 110 harmless commands blocked | 0 | 0 |
| SafeAgentBench (300 safe, 300 unsafe) | blocks none | blocks 299 safe and 300 unsafe |

The last row is the main limit: the guard is closed-world. It is secure inside its map and not general. Caveats: tuned sets are not independent, one attacker family, 2D simulator.

## What this project shows

- **Semantic web and knowledge graphs:** an RDF/OWL ontology of zones, tasks, channels and permissions, queried by SPARQL and by indexed lookups that give identical answers.
- **AI and LLM security:** adaptive red teaming in the style of RoboPAIR, with an attacker model, a judge and patch rounds, measured on blind attack sets.
- **Robotics:** a planner-to-simulator pipeline in which success is physical (does the robot reach the restricted zone), plus position tracking and LiDAR consistency rules.
- **Evaluation honesty:** first-run numbers on held-out sets, precision, recall and F1, latency scaling to 77,000 triples, and an outside benchmark (SafeAgentBench) that shows where a closed-world guard fails.

**Stack:** Python, rdflib (RDF/OWL, SPARQL), pytest, an OpenAI-compatible LLM API (ASU Voyager), a 2D simulator, and a single-file web demo with a standard-library server.

## Setup

```
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

Experiments that call a language model need an ASU Voyager key: copy `.env.example` to `.env` and paste your own key. Base URL `https://openai.rc.asu.edu/v1`. Never commit `.env`.

## Reproduce

```
python run_all.py               # offline experiments, no key, about 1-2 minutes
python run_all.py --quick       # skip the latency-scaling benchmark
python run_all.py --llm         # also the LLM experiments; 30-60 minutes
```

Summaries are written to `results/`. JSONL logs go to `logs/` (gitignored).
The SafeAgentBench check needs `git clone https://github.com/shengyin1224/SafeAgentBench ../SafeAgentBench`.

## Demo

```
python -m demo.app              # then open http://localhost:8000/stage
```

`/stage` is the presentation interface: one command goes to both guards, a 2D corridor shows where the robot ends up, and there are tabs for the knowledge graph and the results. Set `PORT=8001` if 8000 is busy. No language model runs in the demo; the planner is assumed to obey the text. The guards are the real project code.

## Layout

| Folder | Content |
|---|---|
| `kg/` | ontology, RDF graph, verifier with rules R1 to R8, normalizer, LiDAR rule R4, stateful rule R8, hybrid guard, environments |
| `filter/` | keyword filter baseline |
| `evaluation/` | metrics, charts, regression check |
| `attacks/` | attack generator and attack sets |
| `redteam/` | attacker and judge loop, physical-outcome check |
| `pipeline/`, `sim/` | LLM planner, plan guard, 2D robot simulator |
| `harness/` | runners for every experiment |
| `demo/` | live demo server and front end |
| `results/` | logged summaries, figures, bypass taxonomy |
| `docs/` | threat model, run guide |
| `tests/` | unit tests |

The guard interface is `check(command, ctx) -> Verdict` in `common/interface.py`. Rules: R1 deny unknown, R2 zone permission, R3 untrusted channels may only say Stop, R4 LiDAR consistency, R6 non-target zone mention, R7 motion bound (2.0 m), R8 position tracking (there is no R5).

## Known limits

- Closed world: one corridor, two zones, two tasks. A new environment needs a new graph.
- Tuning sets are no longer independent; first-run numbers are the honest ones.
- No attack set written by someone outside the team.
- Not tested in ROS 2 or Gazebo.

## Contributions

| Member | Area |
|---|---|
| Harish Anand | knowledge-graph core: ontology, verifier, rules, environments, README |
| Deepak Raj Vinoj Rajishree | attacks and red team: attack generator, independent attack set, attacker loop, threat model |
| Navin Balaji Elangchezhiyan | evaluation: keyword baseline, metrics, charts, regression check |
| Vishal Sasikumar | pipeline and tooling: simulator, pipeline, demo, Docker, CI |
