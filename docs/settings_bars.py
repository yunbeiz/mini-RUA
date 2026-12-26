"""settings_bars.py: which parts of mini-RUA it takes, per model, on the same 400 LIBERO episodes.

Reads ../tables/settings_libero400.csv (one row per model and setting) and writes
../figures/settings_libero400.png: one block per model, three measures across (episodes solved, cost
per episode, median time per episode), one bar for the model's own agent and one for each setting of
mini-RUA (the loop alone; with the finish check; with the goal step; with the goal step and the images
of older turns kept; with goal step and finish check).

    python settings_bars.py [settings.csv] [out.png]

A setting with no row in the table is marked "not run". A row whose "complete" column is false is a
run that had not finished: it is drawn paler, on the episodes done so far, with their number beside
it. Costs are at list prices as the runs were billed; a diamond is the same logged calls priced with
the cache mark on the newest message, where that differs (the Opus models before the fix). Intervals: Wilson for the share solved, bootstrap over episodes for
cost and median time.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

here = Path(__file__).resolve().parent
table = Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent / "tables" / "settings_libero400.csv"
out = Path(sys.argv[2]) if len(sys.argv) > 2 else here.parent / "figures" / "settings_libero400.png"

plt.rcParams.update({"font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 7,
                     "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "regular",
                     "xtick.direction": "out", "ytick.direction": "out", "legend.frameon": False, "savefig.dpi": 400,
                     "savefig.bbox": "tight", "hatch.linewidth": 1.0})
T = pd.read_csv(table)
GREY, OWN, MINE = "#6B6B6B", "#D2D2D2", "#1764C4"
MODELS = [m for m in ["GPT-6 Astra", "GPT-6.2 Astra", "Opus 5.5", "Opus 5.6"] if (T.model == m).any()]
KEEP = "loop + goal step, images kept"
SET = ["own agent", "loop alone", "loop + finish check", "loop + goal step", KEEP, "loop + goal step + finish check"]
SET = [s for s in SET if s == "own agent" or (T.setting == s).any()]
LABEL = {"own agent": "own agent", "loop alone": "mini-RUA: loop alone", "loop + finish check": "+ finish check",
         "loop + goal step": "+ goal step", KEEP: "+ goal step, images kept",
         "loop + goal step + finish check": "+ goal step + finish check"}
if "complete" not in T:
    T["complete"], T["episodes"] = True, 400
COLS = [("solved %", "solved lo", "solved hi", "Episodes solved (%)", 100, "\u2192 higher = better", [0, 25, 50, 75, 100]),
        ("$ per episode, as run", "$ lo", "$ hi", "Cost per episode ($)", 1.5, "\u2190 lower = better", [0, 0.5, 1.0, 1.5]),
        ("median s", "time lo", "time hi", "Median time per episode (s)", 400, "\u2190 lower = better", [0, 100, 200, 300, 400])]


def row(model, setting):
    return T[(T.model == model) & (T.setting.str.startswith(setting) if setting == "own agent" else (T.setting == setting))]


def said(k, m):   # one model's result in the title: points, cost and time against its own agent
    part = "" if k.loc[m, "complete"] else f" ({k.loc[m, 'episodes']} of 400 so far)"
    return (f"{m} {k.loc[m, 'points vs own agent']:+.1f}, {k.loc[m, 'cost % of own agent, as run']:.0f}%, "
            f"{k.loc[m, 'time % of own agent']:.0f}%{part}")


which = KEEP if KEEP in SET else "loop + goal step"
k = T[T.setting == which].set_index("model")
parts = [said(k, m) for m in MODELS if m in k.index]
title = (("Goal step alone with images kept" if which == KEEP else "Goal step alone") + ", against the model's own agent on the same episodes\n"
         "(points of success, share of its cost, share of its median time): " + parts[0] + ";\n"
         + ";\n".join("; ".join(parts[i:i + 2]) for i in range(1, len(parts), 2)))

fig = plt.figure(figsize=(7.0, 2.6 + 1.17 * len(SET)), layout="constrained")
fig.get_layout_engine().set(w_pad=0.05, h_pad=0.04, wspace=0.0, hspace=0.0)
grid = fig.add_gridspec(len(MODELS), 3)
axes = np.empty((len(MODELS), 3), dtype=object)
ys = np.arange(len(SET))[::-1]
for r, m in enumerate(MODELS):
    for c, (col, lo, hi, label, top, cue, ticks) in enumerate(COLS):
        ax = axes[r, c] = fig.add_subplot(grid[r, c], sharex=axes[0, c] if r else None)
        ax.grid(axis="x", lw=0.4, color="#E4E4E4")
        ax.set_axisbelow(True)
        for y, s in zip(ys, SET):
            d = row(m, s)
            if not len(d):
                if c == 0:
                    ax.text(0.03 * top, y, "not run", ha="left", va="center", fontsize=7, color=GREY)
                continue
            d = d.iloc[0]
            style = (dict(color=OWN, edgecolor=GREY, hatch="////", linewidth=0.6) if s == "own agent"
                     else dict(color=MINE, edgecolor=MINE, linewidth=0.6, alpha=1.0 if d["complete"] else 0.45))
            ax.barh(y, d[col], 0.62, **style)
            ax.plot([max(d[lo], 0), d[hi]], [y, y], color="#222222", lw=0.8, solid_capstyle="butt")
            if c == 1 and s != "own agent" and abs(d["$ per episode, cache mark fixed"] - d[col]) > 1e-9:
                ax.plot([d["$ per episode, cache mark fixed"]], [y], marker="D", ms=3.6, mfc="white", mec="#222222", mew=0.8, ls="none", zorder=5)
            if c == 0 and not d["complete"]:
                ax.text(d[hi] + 2, y, f"{d['episodes']} of 400", ha="left", va="center", fontsize=7, color=GREY)
        ax.set_xlim(0, top)
        ax.set_ylim(-0.6, len(SET) - 0.4)
        ax.set_yticks(ys, [LABEL[s] for s in SET] if c == 0 else [""] * len(SET))
        ax.tick_params(axis="y", length=0)
        ax.tick_params(axis="x", labelbottom=r == len(MODELS) - 1)
        if c == 0:
            ax.set_title(m, loc="left", pad=3)
        if r == len(MODELS) - 1:
            ax.set_xlabel(f"{label}\n{cue}")
        if r == 0:
            ax.set_xticks(ticks)
fig.suptitle(title, x=0.012, ha="left", fontsize=9)
fig.legend([Patch(facecolor=OWN, edgecolor=GREY, hatch="////", linewidth=0.6), Patch(facecolor=MINE, edgecolor=MINE),
            Patch(facecolor=MINE, edgecolor=MINE, alpha=0.45), Line2D([], [], color="#222222", lw=0.8),
            Line2D([], [], marker="D", ms=3.6, mfc="white", mec="#222222", mew=0.8, ls="none")],
           ["the model's own agent (Codex, Claude Code)", "mini-RUA, same model, 400 episodes", "mini-RUA, run not complete (episodes so far)",
            "95% interval", "same calls, cache mark fixed (Opus)"],
           loc="outside lower center", ncols=2, handlelength=1.6, columnspacing=1.6)
out.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out)
print("wrote", out, "|", title.replace("\n", " "))
