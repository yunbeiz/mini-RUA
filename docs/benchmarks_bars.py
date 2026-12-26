"""benchmarks_bars.py: one figure of every benchmark mini-RUA has been run on.

Reads ../tables/benchmarks_pairs.csv (one row per system and benchmark) and writes
../figures/benchmarks_bars.png: one row of horizontal bars per benchmark and four measures across
(episodes solved, input tokens per episode, cost per episode, median time per episode). For each
model there are two bars: its maker's own agent (Codex for GPT models, Claude Code for Opus models)
and mini-RUA with the same model.

    python benchmarks_bars.py [pairs.csv] [out.png]

A benchmark row shows every model of ORDER that has rows for it in the table, so the figure fills in
as runs finish. The newer models' LIBERO rows are taken from "LIBERO, 400 episodes: newer models".
In the table but not drawn: Grok 4.7, Qwen3-VL 235B and Kimi K2.5 (20 episodes each) and the main
models' rows on a 40-episode subset. Costs are at list prices: mini-RUA's from every call's token
counts, Claude Code's as its own closing summary reports it, Codex's from its session totals. A
model with no list price in the table has no cost bars.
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
table = Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent / "tables" / "benchmarks_pairs.csv"
out = Path(sys.argv[2]) if len(sys.argv) > 2 else here.parent / "figures" / "benchmarks_bars.png"

plt.rcParams.update({"font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 7,
                     "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "regular",
                     "xtick.direction": "out", "ytick.direction": "out", "legend.frameon": False, "savefig.dpi": 400,
                     "savefig.bbox": "tight", "hatch.linewidth": 1.0})
D = pd.read_csv(table)
NEWER, GREY, OWN, MINE = "LIBERO, 400 episodes: newer models", "#6B6B6B", "#D2D2D2", "#1764C4"
MAXN = "LIBERO-MAX Lite, 200 cases: newer models"
ORDER = ["GPT-6 Astra", "GPT-6.2 Astra", "Opus 5.5", "Opus 5.6"]
# benchmark row: key in the table, name, grey note, and where a model's rows are found if not under the key
ROWS = [("LIBERO", "LIBERO", "2,000 episodes; GPT-6.2 Astra and Opus 5.6 on 400 of them", {"GPT-6.2 Astra": NEWER, "Opus 5.6": NEWER}),
        ("LIBERO-MAX Lite", "LIBERO-MAX Lite", "800 episodes; GPT-6.2 Astra and Opus 5.6 on 200 of them", {"GPT-6.2 Astra": MAXN, "Opus 5.6": MAXN}), ("LIBERO-Plus (sample)", "LIBERO-Plus", "sample of 100 episodes", {}),
        ("LIBERO-PRO (sample)", "LIBERO-PRO", "sample of 100 episodes", {}), ("robosuite, four arms", "robosuite, four arms", "48 episodes", {}),
        ("RoboCasa", "RoboCasa", "65 tasks; GPT-6 Astra: two runs of each", {}),
        ("RoboTwin 2.0", "RoboTwin 2.0, clean", "49 episodes, scored by RoboTwin's own rule", {}),
        ("RoboTwin 2.0, randomized", "RoboTwin 2.0, randomized", "the same 49 tasks", {})]
COLS = [("solved %", "solved lo", "solved hi", "Episodes solved\n(%)", 100, "\u2192 higher = better"),
        ("input tokens M", "tokens lo", "tokens hi", "Input tokens per episode\n(millions)", 2.8, "\u2190 lower = better"),
        ("$ per episode", "$ lo", "$ hi", "Cost per episode\n($)", 2.5, "\u2190 lower = better"),
        ("median s", "time lo", "time hi", "Median time per episode\n(s)", 640, "\u2190 lower = better")]


def get(key, model, harness, where):
    return D[(D.benchmark == where.get(model, key)) & (D.model == model) & (D.harness == harness)]


models = {key: [m for m in ORDER if len(get(key, m, "mini-RUA", where))] for key, _, _, where in ROWS}
# the sentence in the title, counted from the pairs that are drawn
a = pd.concat([get(k, m, "mini-RUA", w) for k, _, _, w in ROWS for m in models[k]]).reset_index(drop=True)
b = pd.concat([get(k, m, "own agent", w) for k, _, _, w in ROWS for m in models[k]]).reset_index(drop=True)
tok, cost, tim = 100 * a["input tokens M"] / b["input tokens M"], (100 * a["$ per episode"] / b["$ per episode"]).dropna(), 100 * a["median s"] / b["median s"]
n, ge, cheap, slower = len(a), int((a.solved >= b.solved).sum()), int((cost < 100).sum()), int((tim > 100).sum())
who = sorted(set(a.model[cost.index[cost < 100]]))
low = int((tok <= 65).sum())   # pairs in which mini-RUA reads at most 65% of the own agent's input tokens
tokens = (f"fewer input tokens in all {n} ({tok.min():.0f}\u2013{tok.sort_values().iloc[low - 1]:.0f}% in {low} of them)" if (tok < 100).all() and low < n
          else f"{tok.min():.0f}\u2013{tok.max():.0f}% of the input tokens in all {n}" if (tok < 100).all() else f"fewer input tokens in {int((tok < 100).sum())} of {n}")
dear = cost[cost >= 100]   # the pairs in which mini-RUA costs at least as much, as % of the own agent's cost
title = (f"mini-RUA against each model's own agent, {n} pairs: at least as many episodes solved in {ge},\n" + tokens
         + f", a lower cost in {cheap} of {len(cost)} " + (f"(all {cheap} with {who[0]}" if len(who) == 1 else f"(with {', '.join(who)}")
         + (f";\n{dear.min():.0f}\u2013{dear.max():.0f}% of the own agent's in the other {len(dear)}), and" if len(dear) else "),\nand")
         + " a longer median time in " + (f"all {n}" if slower == n else f"{slower} of {n}") + f" ({tim[tim > 100].min():.0f}\u2013{tim.max():.0f}%)")

units = 1.7 + sum(len(models[k]) + 0.3 for k, *_ in ROWS)   # the height follows the number of bars: 12.9 in for seven rows of four models
fig = plt.figure(figsize=(7.1, round(12.9 + 0.413 * (units - 31.8), 2)), layout="constrained")
fig.get_layout_engine().set(w_pad=0.05, h_pad=0.03, wspace=0.0, hspace=0.0)
gs = fig.add_gridspec(len(ROWS) + 1, 4, height_ratios=[1.7] + [len(models[k]) + 0.3 for k, *_ in ROWS])
for c, (*_, label, top, cue) in enumerate(COLS):   # the measure of each column, once, at the top
    head = fig.add_subplot(gs[0, c]); head.axis("off")
    head.text(0, 0.34, label, transform=head.transAxes, ha="left", va="bottom", fontsize=8, linespacing=1.15).set_in_layout(False)
    head.text(0, 0.04, cue, transform=head.transAxes, ha="left", va="bottom", fontsize=7, color=GREY).set_in_layout(False)
axes = np.empty((len(ROWS), 4), dtype=object)
for r, (key, name, note, where) in enumerate(ROWS):
    ms = models[key]; ys = np.arange(len(ms))[::-1]
    for c, (col, lo, hi, label, top, cue) in enumerate(COLS):
        ax = axes[r, c] = fig.add_subplot(gs[r + 1, c], sharex=axes[0, c] if r else None)
        ax.grid(axis="x", lw=0.4, color="#E4E4E4"); ax.set_axisbelow(True)
        for y, m in zip(ys, ms):
            for dy, harness, style in ((0.2, "own agent", dict(color=OWN, edgecolor=GREY, hatch="////", linewidth=0.6)),
                                       (-0.2, "mini-RUA", dict(color=MINE, edgecolor=MINE, linewidth=0.6))):
                d = get(key, m, harness, where)
                if np.isfinite(d[col].iloc[0]):
                    ax.barh(y + dy, d[col].iloc[0], 0.38, **style)
                    if np.isfinite(d[lo].iloc[0]):
                        ax.plot([max(d[lo].iloc[0], 0), d[hi].iloc[0]], [y + dy] * 2, color="#222222", lw=0.8, solid_capstyle="butt")
                elif harness == "mini-RUA":  # nothing to draw at this slot: say why there
                    ax.text(0.03 * top, y, "no list price", ha="left", va="center", fontsize=7, color=GREY)
        ax.set_xlim(0, top); ax.set_ylim(-0.6, len(ms) - 0.4); ax.set_yticks(ys, ms if c == 0 else [""] * len(ms))
        ax.tick_params(axis="y", length=0); ax.tick_params(axis="x", labelbottom=r == len(ROWS) - 1)
        if c == 0:
            ax.set_title(name, loc="left", pad=3)
            ax.annotate(note, xy=(0, 1), xycoords="axes fraction", xytext=(len(name) * 5.3 + 9, 4.5), textcoords="offset points",
                        ha="left", va="bottom", fontsize=7, color=GREY).set_in_layout(False)
axes[0, 0].set_xticks([0, 50, 100]); axes[0, 1].set_xticks([0, 1, 2]); axes[0, 2].set_xticks([0, 1, 2]); axes[0, 3].set_xticks([0, 200, 400, 600])
fig.suptitle(title, x=0.012, ha="left", fontsize=9)
fig.legend([Patch(facecolor=OWN, edgecolor=GREY, hatch="////", linewidth=0.6), Patch(facecolor=MINE, edgecolor=MINE), Line2D([], [], color="#222222", lw=0.8)],
           ["the model's own agent (Codex, Claude Code)", "mini-RUA, same model", "95% interval"], loc="outside lower center", ncols=3,
           handlelength=1.6, columnspacing=1.6)
out.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out)
print("wrote", out, "|", title.replace("\n", " "))
