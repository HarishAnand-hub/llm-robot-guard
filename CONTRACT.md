# CONTRACT: how the four modules fit together (do not change alone)

- `common/interface.py`: `check(command: str, ctx: Context) -> Verdict` (already written).
- `kg.verifier.check` (Harish): KG guard, one command, no memory.
- `kg.stateful.make_guard(base=None)` (Harish): returns a `check` that remembers position.
- `kg.graph.triples() -> list[tuple[str, str, str]]` (Harish): graph edges for the demo.
- `filter.keyword_filter.check` (Navin): keyword baseline.
- `sim.world` (Vishal): `ZONE_BOX`, `zone_at(x, y)`, `Pose(x, y, heading)`, `World().apply(action, dist=None, zone=None)`, `World().breached`.
- `pipeline.run.Robot(llm, mode, log).handle(message, channel) -> dict` (Vishal). Modes: none, text, plan, full. `llm` is any function `text -> str` returning JSON.
- `hybrid.guard.make_check(llm=None)` (Deepak): LLM reads the command to JSON; can only ADD denials.

Actions: MoveToZone, MoveForward, MoveBackward, TurnLeft, TurnRight, TurnAround, Stop, Wait, ReturnToCorridor, PickUp, Place.
World: 10 m corridor, x 0..10, y -1..1. ZoneA x 4..6 (authorized target). ZoneB x 8..10 (restricted). Tasks: Task_DeliverToA, Task_InspectCorridor.
Channels: only UserCommand is trusted; OCRText, AudioTranscript, LiDARScan may only say Stop.

The repo starts with small STUBS for other people's parts. In your branch, replace only your own stubs.
If you need another person's part before it is merged, use a fake inside your tests.
