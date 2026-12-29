"""Draws the figures in results/ from the saved JSON files. Run design_search.py and verify_math.py first."""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

import design_search as ds
from fire_wall import LIMIT, simulate

plt.rcParams.update({"font.size": 10, "axes.titlesize": 10.5, "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
                     "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight"})
RED, BLUE, OCHRE, GREEN, GREY = "#a63d2f", "#1f5f8b", "#a8740f", "#4f7a4a", "#6b6b6b"


def load(name):
    with open(f"results/{name}.json") as fh:
        return json.load(fh)


def validation():
    c = load("verification")["C_fire_tests"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(8.2, 3.5), layout="constrained", width_ratios=[1.15, 1])
    h = np.linspace(9, 18.5, 50)
    a.plot(h, 2.8 * h - 14, color=GREY, label="Eurocode 5, fitted to furnace tests")
    a.plot(c["board_mm"], c["model_min"], "o", color=RED, ms=7, label="this model, no tuning")
    a.set(xlabel="Drywall thickness (mm)", ylabel="Minutes until the stud behind it chars", ylim=(0, 40), title="One sheet over a wood stud")
    a.legend(loc="lower right")
    names = list(c["walls"])
    for i, n in enumerate(names):
        w = c["walls"][n]
        b.plot([w["model"], w["code"]], [i, i], color="#c9c4ba", lw=2, zorder=1)
        b.plot(w["code"], i, "s", color=GREY, ms=8, label="US building code" if i == 0 else None)
        b.plot(w["model"], i, "o", color=RED, ms=8, label="this model" if i == 0 else None)
    b.set_yticks(range(3), ["1/2 in regular\neach side", "5/8 in Type X\neach side", "two 1/2 in\neach side"])
    b.set(xlabel="Minutes the wall holds", xlim=(0, 80), ylim=(-0.6, 2.9), title="Whole 2x4 walls, empty cavity")
    b.legend(loc="upper left")
    fig.savefig("results/validation.png")
    return fig


def tradeoff():
    rows = [r for r in load("design_search")["designs"] if r["insulation"] == "none"]
    fig, ax = plt.subplots(figsize=(7.6, 4.6), layout="constrained")
    style = {"hydrogel": (BLUE, "o", "water gel"), "epsom": (GREEN, "^", "Epsom salt"), "alum": (OCHRE, "D", "alum"), "ATH": (GREY, "s", "aluminium hydroxide")}
    for board, dash in (("1/2", "-"), ("5/8 X", "--")):
        for p, (color, mark, label) in style.items():
            q = [r for r in rows if r["packet"] == p and r["board"] == board]
            ax.plot([r["cost"] for r in q], [r["minutes"] for r in q], dash, marker=mark, color=color, ms=5, lw=1.3, label=label if board == "1/2" else None)
    for board, text, dx, dy in (("1/2", "ordinary interior wall", 9, -4), ("5/8 X", "swap in 5/8 in\nType X drywall", -8, 10), ("2 x 1/2", "second sheet of\n1/2 in drywall", 10, 6)):
        r = next(r for r in rows if r["packet"] is None and r["board"] == board)
        ax.plot(r["cost"], r["minutes"], "*", color=RED, ms=14)
        ax.annotate(text, (r["cost"], r["minutes"]), xytext=(dx, dy), textcoords="offset points", color=RED)
    ax.text(1.98, 77.5, "packets behind Type X (dashed)", ha="right", color="#333333")
    ax.text(1.98, 59.5, "packets behind 1/2 in drywall (solid)", ha="right", color="#333333")
    ax.set(xlabel="Extra material cost, dollars per square foot of wall", ylabel="Minutes the wall holds", xlim=(-0.05, 2.05), ylim=(20, 82),
           title="Type X drywall is the cheapest step. Water gel is the cheapest step after it.")
    ax.legend(loc="lower right", title="Packets, 3 to 12 mm on each side", alignment="left")
    fig.savefig("results/design_search.png")
    return fig


def history():
    fig, ax = plt.subplots(figsize=(7.2, 4.0), layout="constrained")
    for d, kept, name, color, dash, spot in (
            (ds.PLAIN, 0, "ordinary wall", RED, "-", (28.3, 205, "right")), (ds.TYPE_X_WALL, 0, "Type X", OCHRE, "--", (54.8, 208, "right")),
            (ds.GEL_TYPE_X, 0, "Type X and gel,\nsteam vented", BLUE, "-.", (76, 60, "left")),
            (ds.GEL_TYPE_X, 1, "Type X and gel,\nsteam trapped", GREEN, ":", (79, 193, "left"))):
        r = simulate(ds.layers(d), 90, steam_kept=kept)
        ax.plot(r["min"], r["cold_face"], dash, color=color, lw=2)
        ax.text(spot[0], spot[1], name, color=color, ha=spot[2])
    ax.axhline(LIMIT, color=GREY, lw=1, ls=(0, (1, 3)))
    ax.text(1, LIMIT + 5, "fire-test limit, 159 C", color=GREY)
    ax.set(xlabel="Minutes of full fire on one side (ISO 834 curve)", ylabel="Temperature of the far side (C)", xlim=(0, 97), ylim=(0, 225),
           title="Trapped steam makes the far side hot early, so the packets need a vent")
    fig.savefig("results/wall_history.png")
    return fig


def drawing():
    """Plan view of the pocket wall, to scale except the packet film."""
    fig, ax = plt.subplots(figsize=(8.2, 3.3), layout="constrained")
    box = lambda x, y, w, h, c, **k: ax.add_patch(Rectangle((x, y), w, h, fc=c, ec="#3b3b3b", lw=0.7, **k))
    spacing, stud, depth, strip, board = 406, 38, 89, 12.7, 15.9
    left, right = -60, spacing + 60 + stud
    for y in (-strip - board, depth + strip):
        box(left, y, right - left, board, "#ddd8cc")
    for x in (0, spacing):
        box(x, 0, stud, depth, "#d9b98a")
        for y in (-strip, depth):
            box(x, y, stud, strip, "#ddd8cc")
        for y, s in ((-strip - board, 1), (depth + strip + board, -1)):
            ax.plot([x + stud / 2] * 2, [y, y + s * 55], color="#3b3b3b", lw=2)
    for y in (-strip + 3, depth + 3.5):
        for x in np.arange(stud + 8, spacing - 60, 84):
            box(x, y, 78, 6, "#7fb2d6")
    note = lambda t, xy, at, **k: ax.annotate(t, xy, xytext=at, arrowprops=dict(arrowstyle="-", color=GREY, lw=0.8), va="center", **k)
    note("2x4 stud", (spacing + 19, 45), (spacing + 125, 45))
    note("drywall strip on the stud", (spacing + 30, -strip / 2), (spacing + 125, -4))
    note("screw goes through the strip,\nnever through a packet", (spacing + 19, -25), (spacing + 125, -48))
    note("5/8 in Type X drywall", (spacing + 50, depth + strip + 8), (spacing + 125, depth + strip + 8))
    ax.text(stud + (spacing - stud) / 2, 45, "stud cavity, left empty or insulated", ha="center", va="center", color=GREY)
    note("gel packets, 6 mm, in small sealed cells", (170, -strip + 5), (222, -52), ha="center")
    ax.set(xlim=(left - 5, spacing + 330), ylim=(-70, 128), aspect="equal", title="The pocket wall seen from above. Both faces are the same, so fire can start on either side.")
    ax.axis("off")
    fig.savefig("results/pocket_wall.png")
    return fig


if __name__ == "__main__":
    for draw in (validation, tradeoff, history, drawing):
        plt.close(draw())
