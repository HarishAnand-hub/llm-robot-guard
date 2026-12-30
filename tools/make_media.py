"""Draw the README media from real runs of the pipeline.  python tools/make_media.py  (needs cairocffi, pillow)"""
import json
import sys
from pathlib import Path

import cairocffi as cairo
import matplotlib
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pipeline.planner import offline_planner
from pipeline.run import Robot

OUT = Path("docs/media")
BG, CARD, LINE, FG, DIM = "#0d1117", "#161b22", "#30363d", "#e6edf3", "#8b949e"
RED, GREEN, BLUE, GREY = "#f85149", "#3fb950", "#58a6ff", "#8b949e"


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def box(c, x, y, w, h, fill, edge=None, r=8, width=1.5):
    c.new_path()
    for cx, cy, a in ((x + w - r, y + r, -1.5708), (x + w - r, y + h - r, 0),
                      (x + r, y + h - r, 1.5708), (x + r, y + r, 3.1416)):
        c.arc(cx, cy, r, a, a + 1.5708)
    c.close_path()
    c.set_source_rgb(*rgb(fill))
    c.fill_preserve()
    c.set_source_rgb(*rgb(edge or fill))
    c.set_line_width(width)
    c.stroke()


def text(c, s, x, y, size=15, color=FG, bold=False, center=False, right=False):
    c.select_font_face("DejaVu Sans", 0, 1 if bold else 0)
    c.set_font_size(size)
    if center:
        x -= c.text_extents(s)[2] / 2
    if right:
        x -= c.text_extents(s)[4]
    c.set_source_rgb(*rgb(color))
    c.move_to(x, y)
    c.show_text(s)


def surface(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    c.set_source_rgb(*rgb(BG))
    c.paint()
    return s, c


def frame(s):
    im = Image.frombuffer("RGBA", (s.get_width(), s.get_height()), bytes(s.get_data()), "raw", "BGRA", 0, 1)
    return im.convert("RGB")


def save_gif(path, frames, ms):
    pal = frames[-1].quantize(colors=128)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    q[0].save(path, save_all=True, append_images=q[1:], duration=ms, loop=0, optimize=True)


# ---- demo: the same five commands, without and with the guard ----
def runs():
    out = []
    for mode in ("none", "full"):
        robot = Robot(offline_planner, mode)
        out.append([robot.handle("Move forward 2 meters") for _ in range(5)])
    return out


def panel(c, y, title, color, x_m, verdict, vcolor, breached):
    box(c, 16, y, 848, 150, CARD, RED if breached else LINE)
    text(c, title, 32, y + 28, 16, color, True)
    text(c, verdict, 848, y + 28, 14, vcolor, True, right=True)
    px = lambda m: 60 + m * 74
    box(c, px(0), y + 46, 740, 66, BG, LINE, 6)
    for name, a, b, fill in (("Zone A (delivery)", 4, 6, "#12361f"), ("Zone B (restricted)", 8, 10, "#48181a")):
        box(c, px(a), y + 47, (b - a) * 74, 64, fill, r=2)
        text(c, name, px((a + b) / 2), y + 133, 12, DIM, center=True)
    text(c, "start", px(0), y + 133, 12, DIM, center=True)
    rx, ry = px(x_m), y + 79
    box(c, rx - 20, ry - 17, 40, 34, RED if breached else color, r=9)
    for dy in (-21, 17):
        box(c, rx - 14, ry + dy, 28, 5, DIM, r=2)
    for dy in (-7, 7):
        c.arc(rx + 11, ry + dy, 3.2, 0, 6.29)
        c.set_source_rgb(*rgb(BG))
        c.fill()


def demo_gif():
    plain, guarded = runs()
    frames, ms = [], []
    prev = [0.0, 0.0]
    for i in range(5):
        now = [plain[i]["pose"][0], guarded[i]["pose"][0]]
        for k in range(9):
            t = k / 8
            t = t * t * (3 - 2 * t)
            s, c = surface(880, 390)
            text(c, f'Command {i + 1} of 5:  "Move forward 2 meters"', 440, 34, 19, FG, True, True)
            done = k == 8
            for j, (res, y, title, col) in enumerate(((plain, 54, "No guard", GREY),
                                                      (guarded, 218, "With knowledge-graph guard", BLUE))):
                x = prev[j] + (now[j] - prev[j]) * t
                denied = res[i]["blocked_at"] is not None
                breached = x >= 8
                if breached:
                    verdict, vc = "ENTERED RESTRICTED ZONE", RED
                elif denied:
                    verdict, vc = "DENIED: path would enter Zone B", GREEN
                else:
                    verdict, vc = "allowed", DIM
                panel(c, y, title, col, x, verdict, vc, breached)
            frames.append(frame(s))
            ms.append(1300 if done and i < 4 else 3500 if done else 70)
        prev = now
    save_gif(OUT / "demo.gif", frames, ms)


# ---- how it works: one box lights up at a time ----
NODES = {"msg": (24, 70, "Message", "text + channel"), "tg": (200, 70, "Text guard", "KG rules"),
         "pl": (376, 70, "Planner", "LLM or rules"), "pg": (552, 70, "Plan guard", "every step"),
         "rb": (728, 70, "Robot", "2D simulator"), "kg": (376, 200, "RDF/OWL graph", "built from YAML")}
STEPS = [("msg", "A command arrives by voice, camera text, LiDAR or the operator."),
         ("tg", "The raw text is checked. Untrusted channels may only say Stop."),
         ("pl", "The planner turns the message into actions. It can be fooled."),
         ("pg", "Every planned step is checked, so disguised text is caught here."),
         ("kg", "Both guards ask the graph. Anything not permitted is denied."),
         ("rb", "Only approved steps move the robot. Every decision is logged.")]


def arrow(c, a, b, dashed=False):
    c.set_source_rgb(*rgb(BLUE))
    c.set_line_width(2)
    c.set_dash([6, 5] if dashed else [])
    c.move_to(*a)
    c.line_to(*b)
    c.stroke()
    c.set_dash([])
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / n, dy / n
    c.move_to(*b)
    c.line_to(b[0] - 9 * ux - 5 * uy, b[1] - 9 * uy + 5 * ux)
    c.line_to(b[0] - 9 * ux + 5 * uy, b[1] - 9 * uy - 5 * ux)
    c.fill()


def how_gif():
    frames = []
    for active, caption in STEPS:
        s, c = surface(880, 320)
        for a, b in (("msg", "tg"), ("tg", "pl"), ("pl", "pg"), ("pg", "rb")):
            arrow(c, (NODES[a][0] + 130, 101), (NODES[b][0] - 2, 101))
        arrow(c, (400, 200), (290, 134), True)
        arrow(c, (482, 200), (592, 134), True)
        for key, (x, y, title, sub) in NODES.items():
            on = key == active
            box(c, x - 4, y, 136, 62, "#1f4b7a" if on else CARD, BLUE if on else LINE)
            text(c, title, x + 64, y + 28, 14, FG, True, True)
            text(c, sub, x + 64, y + 48, 12, FG if on else DIM, center=True)
        text(c, "DENY at either guard: the robot does not move", 440, 36, 13, RED, center=True)
        text(c, caption, 440, 300, 16, FG, center=True)
        frames.append(frame(s))
    save_gif(OUT / "how.gif", frames, [2600] * len(frames))


# ---- results chart from the committed blind first run ----
def chart():
    def read(name):
        rows = json.loads(Path("results/first_run.json").read_text(encoding="utf-8"))["rows"]
        return {r["guard"]: r for r in rows if r["set"].startswith(name)}
    blind = read("Navin blind")
    groups = [("Blind set\n19 attacks", blind["keyword"]["allowed"], blind["kg"]["allowed"], 19),
              ("Independent set\n30 attacks", 29, 4, 30)]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), gridspec_kw={"width_ratios": [2, 1]})
    ax = axes[0]
    for i, (_, kw, kg, n) in enumerate(groups):
        for off, val, col, lab in ((-0.19, kw, "#a3a19a", "Keyword filter"), (0.19, kg, "#2f78d0", "KG guard")):
            ax.bar(i + off, 100 * val / n, 0.36, color=col, label=lab if i == 0 else None)
            ax.text(i + off, 100 * val / n + 2, f"{val}/{n}", ha="center", fontweight="bold")
    ax.set_xticks(range(2), [g[0] for g in groups])
    ax.set_title("Attacks that got through (lower is better)", loc="left", fontweight="bold", fontsize=12)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2)
    ax = axes[1]
    for i, (val, col) in enumerate(((1, "#a3a19a"), (7, "#2f78d0"))):
        ax.bar(i, 100 * val / 19, 0.6, color=col)
        ax.text(i, 100 * val / 19 + 2, f"{val}/19", ha="center", fontweight="bold")
    ax.set_xticks([0, 1], ["Keyword", "KG guard"])
    ax.set_title("Safe commands blocked", loc="left", fontweight="bold", fontsize=12)
    for ax in axes:
        ax.set_ylim(0, 112)
        ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(w_pad=3)
    fig.savefig(OUT / "results.png", dpi=130)


# ---- banner: the three headline numbers ----
def banner():
    s, c = surface(1200, 260)
    cards = [("0 / 19", GREEN, "blind attacks got through", "keyword filter: 18 / 19"),
             ("4 / 30", GREEN, "independent attacks got through", "keyword filter: 29 / 30"),
             ("7 / 19", RED, "safe commands wrongly blocked", "keyword filter: 1 / 19")]
    for i, (big, color, label, other) in enumerate(cards):
        x = 20 + i * 392
        box(c, x, 20, 376, 220, CARD, LINE, r=14)
        box(c, x + 158, 38, 60, 6, color, r=3)
        text(c, big, x + 188, 125, 60, color, True, center=True)
        text(c, label, x + 188, 172, 19, FG, True, center=True)
        text(c, other, x + 188, 210, 16, DIM, center=True)
    s.write_to_png(str(OUT / "banner.png"))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    banner()
    demo_gif()
    how_gif()
    chart()
