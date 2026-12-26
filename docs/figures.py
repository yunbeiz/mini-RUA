"""Draws the two figures of the README: docs/flow.png, and docs/results.png from the two tables in results/.

    python docs/figures.py            # needs matplotlib and pandas; writes next to this file
    python docs/figures.py out/       # or into another folder
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
BASE, SMALL, TINY = 9, 8, 7
INK, SOFT, GREY, FOCAL, DARK = "#222222", "#6B6B6B", "#8A9199", "#0B6E99", "#3D4852"
TINT, PALE, EDGE = "#E6F1F6", "#F5F6F7", "#C9CED2"
plt.rcParams.update({"font.size": BASE, "axes.titlesize": BASE, "axes.labelsize": BASE, "legend.fontsize": SMALL,
                     "xtick.labelsize": TINY, "ytick.labelsize": TINY, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlelocation": "left", "legend.frameon": False, "savefig.dpi": 400, "xtick.direction": "out"})


def flow():
    """One episode as one row: task, the optional goal step, the loop with the model and the robot in it, the optional
    finish check, done. Dashed and tinted means optional. Coordinates are inches."""
    W, H, Y0, Y1 = 7.2, 2.16, 0.69, 1.31
    yc = (Y0 + Y1) / 2
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

    def box(x0, x1, title, sub=None, fc="white", ec=EDGE, ink=INK, dashed=False):
        ax.add_patch(FancyBboxPatch((x0, Y0), x1 - x0, Y1 - Y0, boxstyle="round,pad=0,rounding_size=0.09", fc=fc, ec=ec, lw=1.0,
                                    ls=(0, (3, 2)) if dashed else "-", zorder=2))
        ax.text((x0 + x1) / 2, yc + (0.08 if sub else 0), title, ha="center", va="center", color=ink, zorder=3)
        if sub:
            ax.text((x0 + x1) / 2, yc - 0.13, sub, ha="center", va="center", fontsize=TINY, color=ink, zorder=3)

    def arrow(a, b):
        ax.annotate("", xy=b, xytext=a, zorder=4,
                    arrowprops=dict(arrowstyle="-|>", lw=1.1, color=INK, shrinkA=0, shrinkB=0, mutation_scale=9))

    def note(x, y, text):
        ax.text(x, y, text, fontsize=TINY, color=SOFT, linespacing=1.25, ha="center", va="top")

    ax.add_patch(FancyBboxPatch((1.86, 0.44), 3.13, 1.26, boxstyle="round,pad=0,rounding_size=0.12", fc=PALE, ec=EDGE, lw=1.0, zorder=1))
    ax.text(2.00, 1.56, "The loop", ha="left", va="center", fontweight="bold")
    ax.text(2.64, 1.555, "100 lines, one conversation", fontsize=TINY, color=SOFT, ha="left", va="center")
    box(2.00, 2.78, "Model", "any LLM", fc=FOCAL, ec=FOCAL, ink="white")
    box(4.07, 4.85, "Robot", "any adapter", fc=DARK, ec=DARK, ink="white")
    arrow((2.84, 1.14), (4.01, 1.14)); ax.text(3.425, 1.18, "JSON commands", fontsize=SMALL, ha="center", va="bottom")
    arrow((4.01, 0.86), (2.84, 0.86)); note(3.425, 0.81, "every camera, state,\nresult of each command")

    box(0.06, 0.66, "Task"); note(0.36, 0.61, "one\nsentence")
    box(0.85, 1.65, "Goal step", fc=TINT, ec=FOCAL, dashed=True); note(1.25, 0.61, "optional, one call:\nwhat must be true\nat the end")
    box(5.40, 6.34, "Finish check", fc=TINT, ec=FOCAL, dashed=True); note(5.87, 0.61, "optional, one call:\na fresh look at\nthe last images")
    box(6.62, 7.14, "Done"); note(6.88, 0.61, "result\nand trace")
    for a, b in ((0.68, 0.83), (1.67, 1.84), (5.01, 5.38), (6.36, 6.60)):
        arrow((a, yc), (b, yc))
    ax.text(5.185, yc + 0.05, "finish", fontsize=TINY, ha="center", va="bottom")
    ax.text(6.47, yc + 0.05, "yes", fontsize=TINY, ha="center", va="bottom")
    ax.plot([5.87, 5.87, 4.46], [Y1 + 0.02, 1.90, 1.90], color=INK, lw=1.1, solid_capstyle="round", zorder=4)
    arrow((4.46, 1.90), (4.46, 1.72))
    ax.text(5.165, 1.94, "not done: the reason goes back", fontsize=TINY, ha="center", va="bottom")
    note(3.425, 0.37, "Ends when the model says finish, the robot ends the episode,\nor a limit is reached: turns, time or budget.")
    fig.savefig(OUT / "flow.png"); plt.close(fig)


def results():
    """Left: episodes solved, mini-RUA beside the agent CLI on the same model, Wilson 95% intervals, the paired difference
    above each pair. Right: cost, input tokens and median time per episode as a share of the agent CLI's on the same
    episodes, with 95% intervals from a paired bootstrap."""
    T = pd.read_csv(HERE.parent / "results" / "larger_test_summary.csv")
    R = pd.read_csv(HERE.parent / "results" / "larger_test_ratios.csv")
    W, H = 7.2, 2.9
    fig = plt.figure(figsize=(W, H))
    order = [("GPT-6 Astra", "LIBERO", "LIBERO"), ("GPT-6 Astra", "LIBERO-MAX Lite", "MAX Lite"), ("GPT-6 Astra", "LIBERO-Plus sample", "Plus"),
             ("GPT-6 Astra", "LIBERO-PRO sample", "PRO"), ("Opus 5.5", "LIBERO", "LIBERO"), ("Opus 5.5", "LIBERO-MAX Lite", "MAX Lite"),
             ("Opus 5.5", "LIBERO-Plus sample", "Plus"), ("Opus 5.5", "LIBERO-PRO sample", "PRO")]
    xs = [0, 1, 2, 3, 4.45, 5.45, 6.45, 7.45]

    ax = fig.add_axes([0.52 / W, 0.80 / H, 3.78 / W, 1.60 / H])
    ticks = []
    for x, (model, bench, short) in zip(xs, order):
        g = T[(T.model == model) & (T.benchmark == bench)]
        ours, base = g[g.system == "mini-RUA"].iloc[0], g[g.system != "mini-RUA"].iloc[0]
        for r, dx, colour, hatch in ((base, -0.2, GREY, "////"), (ours, 0.2, FOCAL, None)):
            ax.bar(x + dx, r.success, 0.38, color=colour, hatch=hatch, edgecolor="white" if hatch else colour, linewidth=0, zorder=2)
            ax.plot([x + dx, x + dx], [r.success_lo, r.success_hi], color=INK, lw=0.9, zorder=3)
        ax.text(x, max(ours.success_hi, base.success_hi) + 3, f"{ours.paired_diff:+.1f}", ha="center", va="bottom", fontsize=SMALL)
        ticks.append(f"{short}\n{int(ours.episodes):,}")
    ax.axvline(3.72, color=EDGE, lw=0.8, ymax=0.9, zorder=1)
    ax.text(1.5, 112, "GPT-6 Astra, against Codex", ha="center", va="center", fontsize=TINY, color=SOFT)
    ax.text(5.95, 112, "Opus 5.5, against Claude Code", ha="center", va="center", fontsize=TINY, color=SOFT)
    ax.set_xlim(-0.62, 8.07); ax.set_ylim(0, 122); ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_xticks(xs); ax.set_xticklabels(ticks); ax.tick_params(axis="x", length=0); ax.set_ylabel("Episodes solved (%)")
    ax.grid(axis="y", color="#E6E6E6", lw=0.6, zorder=0); ax.set_axisbelow(True)
    lead = T[T.system == "mini-RUA"].set_index(["model", "benchmark"]).loc[[(m, b) for m, b, _ in order]]
    ahead = int(((lead.paired_diff - lead.paired_half) > 0).sum())
    words = {0: "none", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight"}
    ax.set_title(f"Ahead on {words[ahead]} test sets, level on {words[len(order) - ahead]}", pad=8)

    bx = fig.add_axes([5.14 / W, 0.80 / H, 1.06 / W, 1.60 / H])
    rows = [("cost", "Cost\nper episode"), ("input tokens", "Input tokens\nper episode"), ("median time", "Median time\nper episode")]
    offs = {"LIBERO": 0.40, "LIBERO-MAX Lite": 0.28, "LIBERO-Plus sample": 0.16, "LIBERO-PRO sample": 0.04}
    opus_offs = {k: v - 0.48 for k, v in offs.items()}
    for i, (metric, _) in enumerate(rows):
        y0, sub = 2 - i, R[R.metric == metric]
        for r in sub.itertuples():
            opus = r.model == "Opus 5.5"
            y = y0 + (opus_offs if opus else offs)[r.benchmark]
            bx.plot([r.lo, r.hi], [y, y], color=FOCAL, lw=0.9, zorder=2)
            bx.plot(r.ratio_pct, y, marker="D" if opus else "o", ms=4.2 if opus else 4.4, mfc="white" if opus else FOCAL,
                    mec=FOCAL, mew=1.1, ls="none", zorder=3)
        a, o = sub[sub.model == "GPT-6 Astra"].ratio_pct, sub[sub.model == "Opus 5.5"].ratio_pct
        fig.text(6.27 / W, (0.80 + 1.60 * (y0 + 0.62) / 3.24) / H, f"Astra {a.min():.0f}–{a.max():.0f}%\nOpus {o.min():.0f}–{o.max():.0f}%",
                 ha="left", va="center", fontsize=SMALL, linespacing=1.25)
    bx.axvline(100, color=SOFT, lw=0.9, ls=(0, (4, 3)), zorder=1)
    bx.set_xlim(0, 212); bx.set_ylim(-0.62, 2.62); bx.set_xticks([0, 100, 200])
    bx.set_xlabel("% of the agent CLI's (dashed = equal)")
    bx.set_yticks([2, 1, 0]); bx.set_yticklabels([label for _, label in rows], fontsize=SMALL); bx.tick_params(axis="y", length=0)
    for y in (0.5, 1.5):
        bx.axhline(y, color="#EFEFEF", lw=0.6, zorder=0)
    bx.grid(axis="x", color="#E6E6E6", lw=0.6, zorder=0); bx.set_axisbelow(True)
    bx.set_title("Far fewer tokens; cheaper only with Astra", x=-0.74, pad=8)

    fig.legend(handles=[Patch(fc=GREY, hatch="////", ec="white", lw=0, label="agent CLI, same model"), Patch(fc=FOCAL, label="mini-RUA"),
                        Line2D([], [], marker="o", ms=4.4, mfc=FOCAL, mec=FOCAL, ls="none", label="Astra, one per test set"),
                        Line2D([], [], marker="D", ms=4.2, mfc="white", mec=FOCAL, mew=1.1, ls="none", label="Opus, one per test set"),
                        Line2D([], [], color=INK, lw=0.9, label="95% interval")],
               loc="lower center", bbox_to_anchor=(0.5, 0.0), ncols=5, handletextpad=0.4, columnspacing=1.2)
    fig.savefig(OUT / "results.png"); plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    flow(); results()
    print("wrote", OUT / "flow.png", "and", OUT / "results.png")
