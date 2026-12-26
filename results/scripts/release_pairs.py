"""release_pairs.py [--libero-as-one | --by-model] [episodes.csv] [pairs.csv]: the release setting against each model's own agent
(its default harness), episode by episode.

Reads results/release_setting_episodes.csv (one row per episode run: benchmark, model, system, subset, task, init,
success, wall, usd, input) and writes results/release_setting_pairs.csv: per benchmark and model, the episodes both
systems ran, how many each solved, the difference in points, cost and median time as a share of the own agent's, each
with a 95% interval from resampling the paired episodes 4,000 times (seed 0). Where an own agent ran an episode more than
once (Codex with GPT-6 Astra on RoboCasa), its runs are averaged per episode first. With --libero-as-one, LIBERO is one
benchmark (each model's 2,000 or 400 episodes) instead of two rows, as in the figures, and the table goes to
results/release_setting_pairs_libero_pooled.csv. With --by-model, one row per model over all of its benchmarks, to
results/release_setting_by_model.csv. Needs numpy and pandas.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["subset", "task", "init"]
EXPECTED = {"LIBERO, 400 episodes": 400, "LIBERO, the other 1,600 episodes": 1600, "LIBERO-Plus, 100 sampled": 100,
            "LIBERO-PRO, 100 sampled": 100, "LIBERO-MAX Lite, 200 cases": 200, "robosuite, four arms": 48,
            "RoboCasa, 65 tasks": 65, "RoboTwin 2.0, clean": 49}
MODELS = ["GPT-6 Astra", "GPT-6.2 Astra", "Opus 5.5", "Opus 5.6"]
LIBERO = ["LIBERO, 400 episodes", "LIBERO, the other 1,600 episodes"]


def pairs(episodes, libero_as_one=False):
    expected = EXPECTED
    if libero_as_one:
        episodes = episodes.assign(benchmark=episodes.benchmark.replace(dict.fromkeys(LIBERO, "LIBERO")))
        expected = {"LIBERO": None, **{b: n for b, n in EXPECTED.items() if b not in LIBERO}}
    rows = []
    for benchmark in expected:
        for model in MODELS:
            both = episodes[(episodes.benchmark == benchmark) & (episodes.model == model)]
            mine = both[both.system == "mini-RUA"]
            own = both[both.system != "mini-RUA"]
            if mine.empty or own.empty:
                continue
            assert not mine.duplicated(KEY).any(), (benchmark, model)
            agent = own.system.iloc[0]
            own = own.groupby(KEY, as_index=False)[["success", "wall", "usd", "input"]].mean()
            m = mine[KEY + ["success", "wall", "usd", "input"]].merge(own, on=KEY, suffixes=("", "_o"))
            m = m.sort_values(KEY).reset_index(drop=True)  # so that the resampling does not depend on the order of the rows
            n = len(m)
            pick = np.random.default_rng(0).integers(0, n, (4000, n))
            s, so = m.success.to_numpy(float), m.success_o.to_numpy(float)
            u, uo = m.usd.to_numpy(float), m.usd_o.to_numpy(float)
            w, wo = m.wall.to_numpy(float), m.wall_o.to_numpy(float)
            span = lambda v, digits: [round(float(np.percentile(v, q)), digits) for q in (2.5, 97.5)]
            t = m.dropna(subset=["input", "input_o"])  # one episode has no token count (see the notes under the table)
            points = span(100 * (s[pick].mean(1) - so[pick].mean(1)), 1)
            cost = span(100 * u[pick].sum(1) / uo[pick].sum(1), 0)
            time = span(100 * np.median(w[pick], 1) / np.median(wo[pick], 1), 0)
            rows.append({
                "benchmark": benchmark, "model": model, "setting": mine.setting.iloc[0], "own agent": agent,
                "episodes": n, "of": expected[benchmark] or n, "solved": round(float(s.sum()), 1), "own solved": round(float(so.sum()), 1),
                "points": round(100 * (s.mean() - so.mean()), 1), "points lo": points[0], "points hi": points[1],
                "$ per episode": round(u.mean(), 3), "own $": round(uo.mean(), 3),
                "cost %": round(100 * u.sum() / uo.sum()), "cost lo": cost[0], "cost hi": cost[1],
                "median s": round(float(np.median(w))), "own median s": round(float(np.median(wo))),
                "time %": round(100 * np.median(w) / np.median(wo)), "time lo": time[0], "time hi": time[1],
                "mean time %": round(100 * w.mean() / wo.mean()),
                "input tokens k": round(t.input.mean() / 1e3), "own input tokens k": round(t.input_o.mean() / 1e3),
                "tokens %": round(100 * t.input.sum() / t.input_o.sum())})
    return pd.DataFrame(rows)


def by_model(episodes):
    """Each model over all of its benchmarks, LIBERO counted once: its episodes pooled, and its benchmarks weighted equally."""
    episodes = episodes.assign(benchmark=episodes.benchmark.replace(dict.fromkeys(LIBERO, "LIBERO")))
    rng, rows = np.random.default_rng(0), []
    span = lambda v, digits: [round(float(np.percentile(v, q)), digits) for q in (2.5, 97.5)]
    for model in MODELS:
        parts = []
        for benchmark in ["LIBERO"] + [b for b in EXPECTED if b not in LIBERO]:
            both = episodes[(episodes.benchmark == benchmark) & (episodes.model == model)]
            own = both[both.system != "mini-RUA"].groupby(KEY, as_index=False)[["success", "usd"]].mean()
            parts.append(both[both.system == "mini-RUA"][KEY + ["success", "usd"]].merge(own, on=KEY, suffixes=("", "_o")).sort_values(KEY))
        m = pd.concat(parts)
        s, so, u, uo = (m[c].to_numpy(float) for c in ("success", "success_o", "usd", "usd_o"))
        pick = rng.integers(0, len(m), (4000, len(m)))
        points, cost, equal = 100 * (s[pick].mean(1) - so[pick].mean(1)), 100 * u[pick].sum(1) / uo[pick].sum(1), np.zeros(4000)
        for part in parts:  # every benchmark resampled by itself and given the same weight
            again = rng.integers(0, len(part), (4000, len(part)))
            equal += 100 * (part.success.to_numpy(float)[again].mean(1) - part.success_o.to_numpy(float)[again].mean(1)) / len(parts)
        rows.append({"model": model, "benchmarks": len(parts), "episodes": len(m), "solved": round(float(s.sum()), 1), "own solved": round(float(so.sum()), 1),
                     "solved %": round(100 * s.mean(), 1), "own solved %": round(100 * so.mean(), 1),
                     "points": round(100 * (s.mean() - so.mean()), 1), "points lo": span(points, 1)[0], "points hi": span(points, 1)[1],
                     "cost %": round(100 * u.sum() / uo.sum()), "cost lo": span(cost, 0)[0], "cost hi": span(cost, 0)[1],
                     "benchmarks equal, points": round(float(np.mean([100 * (q.success.mean() - q.success_o.mean()) for q in parts])), 1),
                     "equal lo": span(equal, 1)[0], "equal hi": span(equal, 1)[1]})
    return pd.DataFrame(rows)


def markdown(table):
    """The README's table: one line per benchmark and model."""
    lines = ["| Benchmark | Model | Episodes | Solved: mini-RUA / own agent | Difference, points | Cost, % of own agent's | Median time, % |",
             "|---|---|---|---|---|---|---|"]
    last = None
    whole = lambda v: f"{v:.0f}" if float(v).is_integer() else f"{v}"
    signed = lambda v: "0.0" if abs(v) < 0.05 else f"{v:+.1f}"
    for d in table.to_dict("records"):
        name, last = (d["benchmark"] if d["benchmark"] != last else ""), d["benchmark"]
        model = d["model"] + (" + check" if "check" in d["setting"] else "")
        count = str(d["episodes"]) + ("" if d["episodes"] == d["of"] else f' of {d["of"]} so far')
        lines.append(f'| {name} | {model} | {count} | {whole(d["solved"])} / {whole(d["own solved"])} '
                     f'| {signed(d["points"])} ({signed(d["points lo"])} to {signed(d["points hi"])}) '
                     f'| {d["cost %"]} ({d["cost lo"]:.0f} to {d["cost hi"]:.0f}) | {d["time %"]} ({d["time lo"]:.0f} to {d["time hi"]:.0f}) |')
    return "\n".join(lines)


if __name__ == "__main__":
    here = Path(__file__).resolve().parent.parent
    one, files = "--libero-as-one" in sys.argv, [a for a in sys.argv[1:] if not a.startswith("--")]
    source = Path(files[0]) if files else here / "release_setting_episodes.csv"
    target = Path(files[1]) if len(files) > 1 else here / ("release_setting_pairs_libero_pooled.csv" if one else "release_setting_pairs.csv")
    if "--by-model" in sys.argv:  # one row per model, to results/release_setting_by_model.csv
        table = by_model(pd.read_csv(source))
        table.to_csv(Path(files[1]) if len(files) > 1 else here / "release_setting_by_model.csv", index=False)
        print(table.to_string(index=False))
    else:
        table = pairs(pd.read_csv(source), one)
        table.to_csv(target, index=False)
        print(markdown(table))
