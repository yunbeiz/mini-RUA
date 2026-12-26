"""Draws the five figures of the README and of the blog post.

    python docs/make_figures.py            # writes fig_headline.png, fig_pooled.png, fig_overview.png, fig_harness.png and fig_components.png next to this file
    python docs/make_figures.py out/       # or into another folder

fig_headline    LIBERO's test set in one chart: success rate against cost per episode; each model in its default
                harness and in mini-RUA
fig_pooled      each model over all of its benchmarks: success rate and cost per episode, default harness beside mini-RUA
fig_overview    every benchmark as one panel: success rate against cost per episode; each model twice, in its
                default harness (its maker's own agent: Codex, Claude Code) and in mini-RUA, on the same episodes
fig_harness     what the harness is, and one turn of a real episode (the images are in docs/example/)
fig_components  what each part adds, with one model (GPT-6 Astra on 400 LIBERO episodes)

Reads results/release_setting_episodes.csv and results/settings_libero400.csv. Needs numpy, pandas, matplotlib and
pillow; the font is Inter where it is installed.
"""
import sys
from itertools import product
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patheffects as effects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.colors import to_rgb
from matplotlib.patches import FancyBboxPatch, Patch

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"
BLUE, TINT = "#1764C4", "#EEF4FC"                          # mini-RUA, and success rate; backgrounds
RED, GREEN = "#C93A32", "#1B9E77"                          # cost and time in the components figure
INK, SUB, FAINT, GRID, EDGE = "#1f1f1f", "#5f5f5f", "#8a8a8a", "#ececec", "#b8b8b8"
GREY = "#D9D9D9"                                           # bars of the default harness
MONO = "DejaVu Sans Mono"
MODELS = ["GPT-6 Astra", "GPT-6.2 Astra", "Opus 5.5", "Opus 5.6"]
ROWS = [  # a row of panels: its header, and per panel its title and its benchmarks in the table
    ("LIBERO and its variants", [("LIBERO", ("LIBERO, 400 episodes", "LIBERO, the other 1,600 episodes")),
                                       ("LIBERO-Plus", ("LIBERO-Plus, 100 sampled",)), ("LIBERO-PRO", ("LIBERO-PRO, 100 sampled",)),
                                       ("LIBERO-MAX", ("LIBERO-MAX Lite, 200 cases",))]),
    ("Other robots", [("robosuite, 4 arms", ("robosuite, four arms",)), ("RoboCasa", ("RoboCasa, 65 tasks",)),
                            ("RoboTwin 2.0", ("RoboTwin 2.0, clean",))]),
]


def style(sizes=(10, 9, 8)):
    base, small, tiny = sizes
    family = "Inter" if any(f.name == "Inter" for f in font_manager.fontManager.ttflist) else "DejaVu Sans"
    plt.rcParams.update({
        "font.family": family, "font.size": base, "axes.titlesize": base, "axes.labelsize": base, "legend.fontsize": small,
        "xtick.labelsize": tiny, "ytick.labelsize": tiny, "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": INK,
        "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.8,
        "axes.titlelocation": "left", "axes.titlepad": 5, "legend.frameon": False, "xtick.direction": "out",
        "ytick.direction": "out", "hatch.linewidth": 0.7, "hatch.color": EDGE, "savefig.dpi": 400, "savefig.bbox": "tight",
        "savefig.pad_inches": 0.06, "figure.facecolor": "white"})


def wilson(solved, n, z=1.96):
    """95% interval of a share, in percent."""
    p, d = solved / n, 1 + z * z / n
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * ((p + z * z / (2 * n)) / d - half), 100 * ((p + z * z / (2 * n)) / d + half)

def summary(episodes):
    """One row per panel, model and system: episodes, success rate in percent, mean cost per episode."""
    panel = {b: title for _, panels in ROWS for title, benchmarks in panels for b in benchmarks}
    rows = []
    for (title, model, system), g in episodes.assign(panel=episodes.benchmark.map(panel)).groupby(["panel", "model", "system"], sort=False):
        g = g.groupby(["benchmark", "subset", "task", "init"], as_index=False)[["success", "usd"]].mean()  # an agent that ran an episode twice
        rows.append({"panel": title, "model": model, "mine": system == "mini-RUA", "system": system, "episodes": len(g),
                     "solved": 100 * g.success.mean(), "usd": g.usd.mean()})
    return pd.DataFrame(rows)


def place(ax, fig, names, pairs, size, own=5.0, mine=4.4):
    """Writes each model's name beside its two circles: touching one of them where that covers nothing, else a little
    off with a thin line to the circle. A name covers no circle, arrow or other name and is nearer to its own circles
    than to another model's. pairs: per name, its default-harness circle and its mini-RUA circle, in display coordinates."""
    renderer, pt, frame, back = fig.canvas.get_renderer(), fig.dpi / 72, ax.get_window_extent(), ax.transData.inverted()
    marks = [(c, r * pt, k) for k, (a, b) in enumerate(pairs) for c, r in ((a, own), (b, mine))]      # the circles
    marks += [(a + (b - a) * i / n, 1.5 * pt, k) for k, (a, b) in enumerate(pairs)                  # and the arrows
              for n in [max(1, int(np.hypot(*(b - a)) / (2 * pt)))] for i in range(1, n)]
    gap = lambda box, c: np.hypot(max(box[0] - c[0], 0, c[0] - box[2]), max(box[1] - c[1], 0, c[1] - box[3]))  # from a box to a point

    def line(box, anchor):                                     # points along the thin line from a name to its circle
        near = np.array((min(max(anchor[0], box[0]), box[2]), min(max(anchor[1], box[1]), box[3])))
        n = int(np.hypot(*(anchor - near)) / (2 * pt))
        return [near + (anchor - near) * i / n for i in range(1, n - 1)] if n > 4 else []

    options = []
    for k, (name, (a, b)) in enumerate(zip(names, pairs)):
        t = ax.text(0, 0, name, fontsize=size); w, h = t.get_window_extent(renderer).size; t.remove()
        spots = []
        for c, r in ((b, mine * pt), (a, own * pt)):           # touching the mini-RUA circle first, then the other one
            d = r + 2 * pt
            spots += [(c[0] + d, c[1] - h / 2), (c[0] - d - w, c[1] - h / 2)]                                     # right, left
            spots += [(x, y) for y in (c[1] + d, c[1] - d - h) for x in (c[0] - w / 2, c[0] - r, c[0] + r - w)]   # above, below
            spots += [(c[0] + sx * 0.7 * d - (w if sx < 0 else 0), c[1] + sy * 0.7 * d - (h if sy < 0 else 0)) for sx in (1, -1) for sy in (1, -1)]
        close = len(spots)
        spots += [(x, y) for x in np.arange(frame.x0 + 2 * pt, frame.x1 - w - pt, 9 * pt) for y in np.arange(frame.y0 + 2 * pt, frame.y1 - h, 7 * pt)]
        found = []
        for n, (x, y) in enumerate(spots):
            box = (x, y, x + w, y + h)
            anchor = min((b, a), key=lambda c: gap(box, c))
            way = line(box, anchor)
            cost = 1000 * sum(gap(box, c) < q for c, q, _ in marks)                                            # on a circle or an arrow
            cost += 1000 * sum(np.hypot(*(v - c)) < q + pt for v in way for c, q, other in marks if other != k)  # its line through one
            cost += 40 * sum(gap(box, c) < q + 3 * pt or gap(box, c) < gap(box, anchor) - pt for c, q, other in marks[:2 * len(pairs)] if other != k)
            cost += 5000 * (x < frame.x0 + pt or x + w > frame.x1 - pt or y < frame.y0 + pt or y + h > frame.y1)
            found.append((cost + 1.5 * gap(box, anchor) / pt + (n if n < close else 8), box, anchor, way))
        options.append(sorted(found, key=lambda f: f[0])[:16])

    def clash(p, q):                                           # two names on each other, or a thin line through a name
        cross = p[1][0] < q[1][2] + pt and q[1][0] < p[1][2] + pt and p[1][1] < q[1][3] + pt and q[1][1] < p[1][3] + pt
        return cross or any(gap(q[1], v) < 2 * pt for v in p[3]) or any(gap(p[1], v) < 2 * pt for v in q[3])

    table = {(i, m, j, n): clash(p, q) for i in range(len(options)) for j in range(i) for m, p in enumerate(options[i]) for n, q in enumerate(options[j])}
    total = lambda pick: sum(options[i][m][0] for i, m in enumerate(pick)) + 1000 * sum(table[i, m, j, pick[j]] for i, m in enumerate(pick) for j in range(i))
    best = min(product(*(range(len(o)) for o in options)), key=total)
    if total(best) >= 1000:
        print(f"no free place for every name in {ax.get_title(loc='left')!r}")
    for name, (_, box, anchor, way) in zip(names, (o[m] for o, m in zip(options, best))):
        if way:
            ax.annotate("", xy=back.transform(anchor), xytext=back.transform(way[0]), zorder=3,
                        arrowprops=dict(arrowstyle="-", color=FAINT, linewidth=0.6, shrinkA=0, shrinkB=5))
        ax.text(*back.transform(box[:2]), name, ha="left", va="bottom", fontsize=size, color=INK, zorder=6,
                path_effects=[effects.withStroke(linewidth=2.2, foreground="white")])


def headline(episodes, style_it=True, sizes=(12, 10, 9)):
    """Figure 1: LIBERO's test set as one chart of success rate against cost per episode (log scale), laid out the way
    model releases plot score against cost per task. Each model is an open circle (its default harness) and a blue
    one (mini-RUA), with an arrow between them and its name beside them."""
    if style_it:
        style(sizes)
    here = summary(episodes); here = here[here.panel == "LIBERO"]
    most = int(here.episodes.max())
    fig, ax = plt.subplots(figsize=(7.2, 5.7))
    fig.subplots_adjust(left=0.1, right=0.975, top=0.8, bottom=0.17)
    fig.text(0.022, 0.955, "LIBERO test set", ha="left", va="center", fontsize=sizes[0], fontweight="bold")
    fig.text(0.975, 0.955, "Success rate vs. cost", ha="right", va="center", fontsize=sizes[1], color=SUB)
    ax.set_xscale("log"); ax.set_xlim(0.3, 1.8); ax.set_ylim(35, 100)
    ax.set_xticks([0.4, 0.6, 0.8, 1, 1.5]); ax.set_xticklabels(["0.40", "0.60", "0.80", "1", "1.50"]); ax.minorticks_off()
    ax.set_yticks(range(40, 101, 10))
    ax.yaxis.grid(True, color=GRID, linewidth=0.9, zorder=0); ax.set_axisbelow(True)
    ax.set_xlabel("Cost per episode (USD, log scale)", fontsize=sizes[1], labelpad=8); ax.set_ylabel("Success rate (%)", fontsize=sizes[1], labelpad=8)
    own_style = dict(markerfacecolor="white", markeredgecolor=FAINT, markeredgewidth=1.9, linestyle="none")
    mine_style = dict(markerfacecolor=BLUE, markeredgecolor="white", markeredgewidth=0.8, linestyle="none")
    pt, names, pairs, starred = fig.dpi / 72, [], [], False
    for model in MODELS:
        g = here[here.model == model]
        own, mine = g[~g.mine].iloc[0], g[g.mine].iloc[0]
        a, b = ax.transData.transform((own.usd, own.solved)), ax.transData.transform((mine.usd, mine.solved))
        if np.hypot(*(b - a)) > 20 * pt:                       # closer than that, the blue circle sits in the open one
            ax.annotate("", xy=(mine.usd, mine.solved), xytext=(own.usd, own.solved), zorder=3,
                        arrowprops=dict(arrowstyle="-|>", color=SUB, linewidth=1.6, mutation_scale=12, shrinkA=7, shrinkB=6.5))
        ax.plot(own.usd, own.solved, "o", markersize=11.5, zorder=4, **own_style)
        ax.plot(mine.usd, mine.solved, "o", markersize=9.5, zorder=5, **mine_style)
        names.append(model + "*" * bool(mine.episodes < most)); pairs.append((a, b))
        starred = starred or mine.episodes < most
    place(ax, fig, names, pairs, sizes[1], own=7.8, mine=6.6)
    handles = [ax.plot([], [], "o", markersize=9.5, **mine_style)[0], ax.plot([], [], "o", markersize=11.5, **own_style)[0]]
    fig.legend(handles, ["mini-RUA", "Default harness (Codex for GPT models, Claude Code for Opus models)"], loc="upper left", bbox_to_anchor=(0.008, 0.925),
               ncols=2, frameon=False, fontsize=sizes[1], handletextpad=0.2, columnspacing=1.8)
    note = f"n = {most:,} episodes per model" + ("; * 400 of them" if starred else "") + ". GPT-6 Astra runs in mini-RUA with its finish check on."
    fig.text(0.022, 0.03, note, ha="left", va="center", fontsize=sizes[2], color=SUB)
    return fig


def pooled(episodes, style_it=True, sizes=(10, 9, 8)):
    """Each model over all of its benchmarks, laid out the way model releases set a score beside its cost per task: two
    panels, success rate and cost per episode, the default harness (grey) beside mini-RUA (blue), the difference above."""
    if style_it:
        style(sizes)
    key, rows = ["benchmark", "subset", "task", "init"], []
    for model in MODELS:
        g = episodes[episodes.model == model].groupby(["system"] + key, as_index=False)[["success", "usd"]].mean()
        m = g[g.system == "mini-RUA"].merge(g[g.system != "mini-RUA"], on=key, suffixes=("", "_o"))
        rows.append((model, len(m), 100 * m.success_o.mean(), 100 * m.success.mean(), m.usd_o.mean(), m.usd.mean()))
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.1))
    fig.subplots_adjust(left=0.03, right=0.985, top=0.67, bottom=0.2, wspace=0.1)
    fig.text(0.03, 0.95, "Each model over all of its benchmarks", ha="left", va="center", fontsize=sizes[0], fontweight="bold")
    fig.text(0.985, 0.95, "Same model, same episodes", ha="right", va="center", fontsize=sizes[1], color=SUB)
    fig.legend([Patch(facecolor=GREY, edgecolor=FAINT, linewidth=0.8), Patch(facecolor=BLUE)], ["Default harness (Codex or Claude Code)", "mini-RUA"],
               loc="upper left", bbox_to_anchor=(0.018, 0.915), ncols=2, frameon=False, fontsize=sizes[1], handlelength=1.1, handletextpad=0.5, columnspacing=1.8)
    panels = (("Success rate (%)", "Higher is better", 2, "{:.1f}", 100), ("Cost per episode ($)", "Lower is better", 4, "{:.2f}", 1.5))
    for ax, (title, cue, col, fmt, limit) in zip(axes, panels):
        for k, row in enumerate(rows):
            own, mine = row[col], row[col + 1]
            ax.bar(k - 0.2, own, width=0.36, color=GREY, edgecolor=FAINT, linewidth=0.8, zorder=2)
            ax.bar(k + 0.2, mine, width=0.36, color=BLUE, zorder=2)
            for x, v in ((k - 0.2, own), (k + 0.2, mine)):
                ax.text(x, v + 0.015 * limit, fmt.format(v), ha="center", va="bottom", fontsize=sizes[2])
            if col == 2:
                change = f"{mine - own:+.1f} pts".replace("-", "\u2212") if abs(mine - own) >= 0.05 else "same"
            else:
                share = round(100 * mine / own) - 100
                change = f"{abs(share)}% " + ("cheaper" if share < 0 else "more") if share else "same"
            ax.text(k, max(own, mine) + 0.15 * limit, change, ha="center", va="bottom", fontsize=sizes[1], fontweight="bold")
        ax.set_xlim(-0.6, len(rows) - 0.4); ax.set_ylim(0, 1.36 * limit); ax.set_yticks([])
        ax.set_xticks(range(len(rows))); ax.set_xticklabels([f"{r[0]}\nn = {r[1]:,}" for r in rows], fontsize=sizes[2])
        ax.spines["left"].set_visible(False); ax.tick_params(axis="x", length=0, pad=6)
        ax.text(0.0, 1.2, title, transform=ax.transAxes, ha="left", va="bottom", fontsize=sizes[0], fontweight="bold")
        ax.text(0.0, 1.09, cue, transform=ax.transAxes, ha="left", va="bottom", fontsize=sizes[2], color=SUB, fontstyle="italic")
    return fig


def overview(episodes, style_it=True, sizes=(10, 9, 8)):
    """One panel per benchmark, drawn as the headline figure: success rate against cost per episode (log scale), the same
    axes in every panel. Each model is two circles with its name beside them: open for its default harness, blue for mini-RUA."""
    if style_it:
        style(sizes)
    s = summary(episodes)
    W, H, left, right, gap, tall = 7.2, 6.08, 0.56, 0.06, 0.15, 1.7                        # inches
    room = W - left - right
    fig = plt.figure(figsize=(W, H))
    renderer, pt = fig.canvas.get_renderer(), fig.dpi / 72
    own_style = dict(markerfacecolor="white", markeredgecolor=FAINT, markeredgewidth=1.3, linestyle="none")
    mine_style = dict(markerfacecolor=BLUE, markeredgecolor="white", markeredgewidth=0.6, linestyle="none")
    arrow = dict(arrowstyle="-|>", color=SUB, linewidth=1.0, mutation_scale=8)
    key = fig.add_axes([left / W, (H - 0.36) / H, room / W, 0.26 / H]); key.axis("off"); key.set_xlim(0, room); key.set_ylim(0, 1)
    x = 0.06                                                                               # how to read a pair, once
    key.plot([x], [0.5], "o", markersize=7.2, clip_on=False, **own_style); x += 0.11
    t = key.text(x, 0.5, "a model in its default harness (Codex or Claude Code)", va="center", fontsize=sizes[1])
    x += t.get_window_extent(renderer).width / fig.dpi + 0.12
    key.annotate("", xy=(x + 0.34, 0.5), xytext=(x, 0.5), arrowprops=arrow); x += 0.46
    key.plot([x], [0.5], "o", markersize=5.8, clip_on=False, **mine_style); x += 0.1
    t = key.text(x, 0.5, "the same model in mini-RUA", va="center", fontsize=sizes[1])
    assert x + t.get_window_extent(renderer).width / fig.dpi <= room, "the line above the panels is too long"
    top, starred = H - 0.86, False
    for header, panels in ROWS:
        wide = (room - (len(panels) - 1) * gap) / len(panels)
        fig.text(left / W, (top + 0.41) / H, header.upper(), ha="left", va="center", fontsize=sizes[2], color=SUB)
        for k, (title, _) in enumerate(panels):
            ax = fig.add_axes([(left + k * (wide + gap)) / W, (top - tall) / H, wide / W, tall / H])
            here = s[s.panel == title]
            most = int(here.episodes.max())
            fewer = sorted(set(int(n) for n in here.episodes if n < most))
            ax.set_title(title)
            ax.text(1.0, 1.03, f"n = {most:,}" + "".join(f", *{n:,}" for n in fewer), transform=ax.transAxes, ha="right", va="bottom", fontsize=sizes[2], color=SUB)
            ax.set_xscale("log"); ax.set_xlim(0.28, 2.6); ax.set_ylim(20, 112)
            ax.set_xticks([0.5, 1, 2]); ax.set_xticklabels(["0.50", "1", "2"]); ax.minorticks_off(); ax.set_yticks([25, 50, 75, 100])
            ax.yaxis.grid(True, color=GRID, linewidth=0.7, zorder=0); ax.set_axisbelow(True)
            ax.tick_params(labelleft=k == 0)
            if k == 0:
                ax.set_ylabel("Success rate (%)", fontsize=sizes[1])
            names, pairs = [], []
            for model in MODELS:
                g = here[here.model == model]
                own, mine = g[~g.mine].iloc[0], g[g.mine].iloc[0]
                a, b = ax.transData.transform((own.usd, own.solved)), ax.transData.transform((mine.usd, mine.solved))
                if np.hypot(*(b - a)) > 12 * pt:               # closer than that, the blue circle sits in the open one
                    ax.annotate("", xy=(mine.usd, mine.solved), xytext=(own.usd, own.solved), zorder=3, arrowprops=dict(arrow, shrinkA=4.4, shrinkB=4.0))
                ax.plot(own.usd, own.solved, "o", markersize=7.2, zorder=4, **own_style)
                ax.plot(mine.usd, mine.solved, "o", markersize=5.8, zorder=5, **mine_style)
                names.append(model + "*" * bool(mine.episodes < most)); pairs.append((a, b))
                starred = starred or mine.episodes < most
            place(ax, fig, names, pairs, sizes[2])
        fig.text((left + room / 2) / W, (top - tall - 0.4) / H, "Cost per episode (USD, log scale)", ha="center", va="center", fontsize=sizes[1])
        top -= tall + 1.07
    note = ("* on 400 of the 2,000 LIBERO episodes.   " if starred else "") + "GPT-6 Astra runs in mini-RUA with its finish check switched on."
    fig.text(left / W, 0.13 / H, note, ha="left", va="center", fontsize=sizes[2], color=SUB)
    return fig


def components(episodes, settings, style_it=True, sizes=(10, 9, 8)):
    """Figure 3: GPT-6 Astra on 400 LIBERO episodes, one part added per row; a colour per measure."""
    if style_it:
        style(sizes)
    s = settings[settings.model == "GPT-6 Astra"].set_index("setting")
    rows = []
    for name, setting in (("Codex (default harness)", "own agent (Codex)"), ("mini-RUA: the loop alone", "loop alone"),
                          ("+ finish check", "loop + finish check"), ("+ goal step", "loop + goal step + finish check")):
        r = s.loc[setting]
        rows.append((name, r["solved %"], r["solved lo"], r["solved hi"], r["$ per episode, as run"], r["$ lo"], r["$ hi"], r["median s"], r["time lo"], r["time hi"]))
    g = episodes[(episodes.benchmark == "LIBERO, 400 episodes") & (episodes.model == "GPT-6 Astra") & (episodes.system == "mini-RUA")]
    pick = np.random.default_rng(0).integers(0, len(g), (2000, len(g)))
    usd, wall = g.usd.to_numpy()[pick].mean(1), np.median(g.wall.to_numpy()[pick], 1)
    lo, hi = wilson(g.success.sum(), len(g))
    rows.append(("+ images kept longer (released)", 100 * g.success.mean(), lo, hi, g.usd.mean(), *np.percentile(usd, [2.5, 97.5]),
                 g.wall.median(), *np.percentile(wall, [2.5, 97.5])))
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.6), sharey=True)
    fig.subplots_adjust(left=0.335, right=0.985, top=0.89, bottom=0.2, wspace=0.24)
    y = np.arange(len(rows))[::-1]
    measures = ((1, "Success rate (%)", 100, "{:.1f}", "higher is better \u2192", BLUE), (4, "Cost per episode ($)", 1.75, "{:.2f}", "\u2190 lower is better", RED),
                (7, "Median time (s)", 190, "{:.0f}", "\u2190 lower is better", GREEN))
    for ax, (col, name, limit, fmt, cue, color) in zip(axes, measures):
        pale = tuple(1 - 0.36 * (1 - np.array(to_rgb(color))))                 # the same colour, lighter, for the settings before the released one
        for i, row in enumerate(rows):
            own, last = i == 0, i == len(rows) - 1
            ax.barh(y[i], row[col], height=0.62, zorder=2, color=GREY if own else (color if last else pale),
                    edgecolor=FAINT if own else color, linewidth=0.8 if own else 0.6)
            ax.plot([row[col + 1], row[col + 2]], [y[i]] * 2, color=INK, linewidth=0.8, zorder=3)
            ax.text(row[col + 2] + 0.025 * limit, y[i], fmt.format(row[col]), ha="left", va="center", fontsize=sizes[1], zorder=4)
        ax.set_xlim(0, limit); ax.set_xlabel(name, fontsize=sizes[1]); ax.set_ylim(-0.6, len(rows) - 0.4)
        ax.xaxis.grid(True, color=GRID, linewidth=0.7, zorder=0); ax.set_axisbelow(True)
        ax.spines["bottom"].set_visible(False); ax.tick_params(axis="x", length=0); ax.tick_params(axis="y", length=0)
        ax.text(1.0, 1.02, cue, transform=ax.transAxes, ha="right", va="bottom", fontsize=sizes[2], color=SUB)
    axes[0].set_yticks(y); axes[0].set_yticklabels([r[0] for r in rows], fontsize=sizes[0])
    axes[0].set_xticks([0, 25, 50, 75, 100]); axes[1].set_xticks([0, 0.5, 1, 1.5]); axes[1].set_xticklabels(["0", "0.5", "1", "1.5"]); axes[2].set_xticks([0, 50, 100, 150])
    return fig


def harness(example=None, style_it=True, sizes=(10, 9, 8)):
    """Figure 2: the parts of the harness in one row, and under it one turn of a real episode. Coordinates are inches."""
    if style_it:
        style(sizes)
    example = Path(example or HERE / "example")
    W, H = 7.2, 4.36
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
    base, small, tiny = sizes

    def box(x0, x1, y0, y1, title, sub=None, fc="white", ec=EDGE, dashed=False, bold=False):
        ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=0.08", fc=fc, ec=ec, lw=1.0,
                                    ls=(0, (3, 2)) if dashed else "-", zorder=2))
        yc = (y0 + y1) / 2
        ax.text((x0 + x1) / 2, yc + (0.095 if sub else 0), title, ha="center", va="center", fontweight="bold" if bold else "normal", zorder=3)
        if sub:
            ax.text((x0 + x1) / 2, yc - 0.115, sub, ha="center", va="center", fontsize=tiny, color=SUB, zorder=3)

    def arrow(a, b, color=INK):
        ax.annotate("", xy=b, xytext=a, zorder=4, arrowprops=dict(arrowstyle="-|>", lw=1.0, color=color, shrinkA=0, shrinkB=0, mutation_scale=8))

    def head(x, y, text):
        ax.text(x, y, text.upper(), fontsize=tiny, color=SUB, ha="left", va="center")

    # the parts
    head(0.06, 4.20, "The whole harness")
    Y0, Y1 = 3.10, 3.70; yc = (Y0 + Y1) / 2
    ax.add_patch(FancyBboxPatch((2.32, 2.78), 3.04, 1.26, boxstyle="round,pad=0,rounding_size=0.1", fc=TINT, ec=BLUE, lw=1.1, zorder=1))
    ax.text(2.46, 3.875, "The loop", ha="left", va="center", fontweight="bold", color=BLUE)
    ax.text(3.12, 3.87, "100 lines, one conversation", fontsize=tiny, color=SUB, ha="left", va="center")
    box(0.06, 0.90, Y0, Y1, "Task", "one sentence")
    box(1.12, 2.10, Y0, Y1, "Goal step", "one call first", fc=TINT, ec=BLUE)
    box(2.46, 3.36, Y0, Y1, "Model", "any vision LLM")
    box(4.32, 5.22, Y0, Y1, "Robot", "any adapter")
    box(5.58, 6.52, Y0, Y1, "Finish check", "optional", fc=TINT, ec=BLUE, dashed=True)
    box(6.72, 7.14, Y0, Y1, "Done")
    arrow((3.42, yc + 0.13), (4.26, yc + 0.13)); ax.text(3.84, yc + 0.17, "JSON commands", fontsize=tiny, ha="center", va="bottom")
    arrow((4.26, yc - 0.13), (3.42, yc - 0.13)); ax.text(3.84, yc - 0.17, "images, state,\nresults", fontsize=tiny, ha="center", va="top", linespacing=1.15)
    for a, b in ((0.92, 1.10), (2.12, 2.30), (5.38, 5.56), (6.54, 6.70)):
        arrow((a, yc), (b, yc))
    ax.text(1.61, 3.00, "writes down what\ndone will look like", fontsize=tiny, color=SUB, ha="center", va="top", linespacing=1.2)
    ax.text(6.05, 3.00, "a second look when\nthe model says finish", fontsize=tiny, color=SUB, ha="center", va="top", linespacing=1.2)

    # one turn
    ax.plot([0.06, 7.14], [2.40, 2.40], color=GRID, linewidth=1.0)
    head(0.06, 2.20, "One turn of a real episode")
    ax.text(2.35, 2.20, "\u201cpick up the alphabet soup and place it in the basket\u201d, turn 4 of 7", fontsize=tiny, color=SUB, ha="left", va="center")
    S, Yi = 0.98, 0.76  # image side, bottom of the images

    def image(name, x):
        ax.imshow(plt.imread(example / name), extent=(x, x + S, Yi, Yi + S), zorder=2, interpolation="lanczos")
        ax.add_patch(plt.Rectangle((x, Yi), S, S, fill=False, ec=EDGE, lw=0.8, zorder=3))

    mono = dict(family=MONO, fontsize=7)
    ax.text(0.06, 1.93, "The model gets", fontweight="bold", ha="left", va="center")
    image("004-front.jpg", 0.06); image("004-wrist.jpg", 1.10)
    ax.text(0.55, Yi - 0.07, "front camera", fontsize=tiny, color=SUB, ha="center", va="top")
    ax.text(1.59, Yi - 0.07, "wrist camera", fontsize=tiny, color=SUB, ha="center", va="top")
    ax.text(0.06, 0.26, 'State: {"x": -0.118, "y": -0.24, "z": 0.112,\n        "yaw": 0.0, "grip": -1.0, "width": 0.08}', ha="left", va="center", linespacing=1.3, **mono)
    ax.text(2.42, 1.93, "The model replies", fontweight="bold", ha="left", va="center")
    reply = '[{"move": {"x": -0.115, "y": -0.241, "z": 0.05}},\n {"move": {"grip": 1.0}},\n {"move": {"z": 0.3}},\n {"move": {"x": -0.05, "y": 0.2, "z": 0.3}}]'
    ax.add_patch(FancyBboxPatch((2.42, 0.94), 3.08, 0.80, boxstyle="round,pad=0,rounding_size=0.06", fc="#f7f7f6", ec=GRID, lw=1.0, zorder=1))
    ax.text(2.50, 1.34, reply, ha="left", va="center", linespacing=1.45, zorder=2, **mono)
    ax.text(2.42, 0.78, "go down to the can, close the gripper,\nlift, carry it over the basket", fontsize=tiny, color=SUB, ha="left", va="top", linespacing=1.25)
    ax.text(5.84, 1.93, "The robot answers", fontweight="bold", ha="left", va="center")
    image("005-front.jpg", 5.84)
    ax.text(5.84, Yi - 0.07, "Result: done; done;\n        done; done", ha="left", va="top", linespacing=1.3, **mono)
    arrow((2.14, Yi + S / 2), (2.36, Yi + S / 2), FAINT); arrow((5.56, Yi + S / 2), (5.78, Yi + S / 2), FAINT)
    return fig


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    out.mkdir(parents=True, exist_ok=True)
    episodes = pd.read_csv(RESULTS / "release_setting_episodes.csv")
    figures = {"fig_headline.png": headline(episodes), "fig_pooled.png": pooled(episodes), "fig_overview.png": overview(episodes), "fig_harness.png": harness(),
               "fig_components.png": components(episodes, pd.read_csv(RESULTS / "settings_libero400.csv"))}
    for name, figure in figures.items():
        figure.savefig(out / name)
        plt.close(figure)
        print("wrote", out / name)
