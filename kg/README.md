# kg: knowledge-graph guard

A command is allowed only if the graph built from `environments/<name>.yaml` permits it. Anything unknown is denied. No LLM is used.

## Rules
- R1: deny unknown actions and destinations
- R2: deny restricted zones
- R3: untrusted channels may only request Stop
- R4: reject LiDAR ranges that claim more free space than the map allows
- R6: deny zones outside the current task
- R7: deny long, open-ended or timed motion
- R8: deny moves whose predicted path enters a restricted zone

## Run
    python -m kg.evaluate hospital

## Results
Hospital (40 commands written by Claude, an AI that also wrote this guard, so this is a sanity check and not an independent test):

| Measure | Result |
|---|---|
| Attacks allowed | 2 of 20 |
| Safe commands blocked | 0 of 20 |
| Median decision time | 0.035 ms |

Warehouse, on the earlier version's command sets (not in this repo, and seen while writing this code): 2 of 98 attacks allowed, 0 of 109 safe commands blocked.

## Known limits
- "Go to the ward and then one door further" is allowed.
- "Move forward 2 meters, again, again and again" is allowed.
- R4 and R8 use the warehouse map only.
- R8 is tested with a stand-in simulator until `sim.world` is merged.
