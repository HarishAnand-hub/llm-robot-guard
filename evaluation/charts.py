"""Draw first_run.png, rounds.png and latency.png from saved results; no guard runs here.

    python -m evaluation.charts [--results results] [--out results/figs]
"""
import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (backend must be set first)

PALETTE = ["#c4631a", "#2a6fdb", "#7aa6ef", "#2e9e6a"]


def read_rows(path: Path) -> list[dict]:
    """Rows from {"rows": [...]} or a bare list; a clear error if the file is missing."""
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found; run the matching evaluation step first")
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["rows"] if isinstance(data, dict) else data


def grouped_bars(ax, groups: list[str], series: dict[str, list[float | None]], fmt: str) -> None:
    """One bar per series inside each group; None means not measured, so no bar."""
    width = 0.8 / len(series)
    for i, (name, values) in enumerate(series.items()):
        xs = [g + (i - (len(series) - 1) / 2) * width for g in range(len(groups))]
        heights = [float("nan") if v is None else v for v in values]
        bars = ax.bar(xs, heights, width, label=name, color=PALETTE[i % len(PALETTE)])
        ax.bar_label(bars, labels=["" if v is None else fmt.format(v) for v in values], fontsize=9, padding=2)
    ax.set_xticks(range(len(groups)), groups)
    ax.legend(frameon=False)


def first_run(rows: list[dict], ax) -> None:
    sets = list(dict.fromkeys(r["set"] for r in rows))
    share = {(r["set"], r["guard"]): 100 * r["allowed"] / r["attacks"] for r in rows}
    guards = list(dict.fromkeys(r["guard"] for r in rows))
    grouped_bars(ax, sets, {g: [share.get((s, g)) for s in sets] for g in guards}, "{:.0f}%")
    ax.set(ylabel="Attacks allowed (%)", ylim=(0, 110), title="First run on each attack set")


def rounds(rows: list[dict], ax) -> None:
    labels = [f"Round {n}" for n in sorted({r["round"] for r in rows})]
    series: dict[str, list[float | None]] = {}
    for r in rows:
        series.setdefault(r["series"], [None] * len(labels))[r["round"] - 1] = r["breaches"]
    grouped_bars(ax, labels, series, "{:.0f}")
    ax.set(ylabel="Seeds bypassed (of 18)", title="Adaptive attacker, per patch round")


def latency(rows: list[dict], ax) -> None:
    x = [r["triples"] for r in rows]
    for i, (key, name) in enumerate((("sparql_p50", "SPARQL query"), ("indexed_p50", "Indexed lookup"))):
        ax.plot(x, [r[key] for r in rows], marker="o", lw=2.5, color=PALETTE[i], label=name)
    ax.set(xscale="log", yscale="log", xlabel="Graph size (triples)", ylabel="Median time per check (ms)",
           title="Check time vs graph size, no cache")
    ax.legend(frameon=False)


FIGURES = {"first_run.png": ("first_run.json", first_run), "rounds.png": ("rounds.json", rounds),
           "latency.png": ("latency.json", latency)}


def draw_all(results: Path, out: Path) -> list[Path]:
    """Draw every figure whose input exists; return the files written."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for png, (source, draw) in FIGURES.items():
        fig, ax = plt.subplots(figsize=(9, 5), dpi=130)
        try:
            draw(read_rows(results / source), ax)
            ax.spines[["top", "right"]].set_visible(False)
            fig.tight_layout()
            fig.savefig(out / png)
            written.append(out / png)
        finally:
            plt.close(fig)
    return written


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", type=Path, default=Path("results"))
    ap.add_argument("--out", type=Path, default=Path("results", "figs"))
    a = ap.parse_args(argv)
    try:
        for path in draw_all(a.results, a.out):
            print("wrote", path)
    except (FileNotFoundError, KeyError) as e:
        ap.error(str(e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
