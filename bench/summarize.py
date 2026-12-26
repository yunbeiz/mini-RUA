"""Aggregate result.json files: python -m bench.summarize [LABEL=]RUNS_DIR ... > summary.md

A label (v2=runs/v2) is appended to the harness name, so different versions can share one table.
Rows are grouped by model, harness and condition. Runs from before the image-only harness have no
condition; they all read simulator ground truth and are kept only as history."""
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path


PERIOD = .05  # seconds per control step (LIBERO runs at 20 Hz)


def wilson(k, n, z=1.96):
    if not n:
        return 0., 0.
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0., c - h), min(1., c + h)


def mean(xs):
    xs = [x for x in xs if x is not None]
    return st.mean(xs) if xs else None


def fmt(x, digits=1):
    return "–" if x is None else f"{x:.{digits}f}"


def redirect_table(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["model"], r["harness"]].append(r)
    out = ["| Model | Harness | Episodes | Old-goal steps after the change: mean (min–max) | Seconds to first "
           "new-goal step | New goal solved | Wall s | Cost $ |", "|" + "---|" * 8]
    for (model, harness), rs in sorted(groups.items()):
        old = [r["old_steps"] for r in rs]
        out.append(f"| {model} | {harness} | {len(rs)} | {st.mean(old):.1f} ({min(old)}–{max(old)}) | "
                   f"{fmt(mean(r['react'] for r in rs), 2)} | {sum(r['success'] for r in rs)}/{len(rs)} | "
                   f"{fmt(mean(r['wall'] for r in rs))} | {sum(r['cost'] for r in rs) / len(rs):.3f} |")
    print("\n".join(out) + "\n")


def main(dirs):
    rows = []
    for arg in dirs:
        label, _, d = arg.rpartition("=")
        for p in Path(d).rglob("result.json"):
            r = json.loads(p.read_text())
            r["harness"] += (f" [{r['condition']}]" if r.get("condition") else "") + (f" {label}" if label else "")
            rows.append(r)
    redirects = [r for r in rows if "old_steps" in r]
    rows = [r for r in rows if "old_steps" not in r]
    if redirects:
        redirect_table(redirects)
    if not rows:
        return
    groups = defaultdict(list)
    for r in rows:
        groups[r["model"], r["harness"]].append(r)
    order = {h: i for i, h in enumerate(sorted({r["harness"] for r in rows}, key=lambda h: (h.split()[0] != "miniswe", h)))}
    out = ["| Model | Harness | Episodes | Success | 95% CI | Wall s | Time to success s | TTFA s | Steps | "
           "Calls | Input tok | Output tok | Cost $ | $ per success | Arm moving | Thinking s | Acting s |",
           "|" + "---|" * 17]
    summary = {}
    for (model, harness), rs in sorted(groups.items(), key=lambda kv: (kv[0][0], order.get(kv[0][1], 9))):
        k, n = sum(r["success"] for r in rs), len(rs)
        lo, hi = wilson(k, n)
        cost = sum(r["cost"] for r in rs)
        s = dict(episodes=n, success=k / n, ci=[lo, hi], wall=mean(r["wall"] for r in rs),
                 t_success=mean(r.get("t_success") for r in rs if r["success"]), ttfa=mean(r["ttfa"] for r in rs),
                 steps=mean(r["steps"] for r in rs), calls=mean(r["calls"] for r in rs),
                 input=mean(r["input"] for r in rs), output=mean(r["output"] for r in rs), cost=cost / n,
                 cost_per_success=cost / k if k else None,
                 moving=sum((r["steps"] or 0) * PERIOD for r in rs) / max(1e-9, sum(r["wall"] for r in rs)),
                 think=mean(r.get("think_time") for r in rs), act=mean(r.get("act_time") for r in rs))
        summary[f"{model}/{harness}"] = s
        out.append(f"| {model} | {harness} | {n} | {100 * s['success']:.0f}% | {100 * lo:.0f}–{100 * hi:.0f}% | "
                   f"{fmt(s['wall'])} | {fmt(s['t_success'])} | {fmt(s['ttfa'])} | {fmt(s['steps'], 0)} | "
                   f"{fmt(s['calls'])} | {fmt(s['input'], 0)} | {fmt(s['output'], 0)} | {s['cost']:.3f} | "
                   f"{fmt(s['cost_per_success'], 3)} | {100 * s['moving']:.0f}% | {fmt(s['think'])} | {fmt(s['act'])} |")

    # Speed on episodes both harnesses solved: same model, same task and init.
    out += ["", "| Model | Pair | Both solved | Median time ratio | Mean time A s | Mean time B s |", "|" + "---|" * 6]
    by = {(r["model"], r["harness"], r["task"], r["init"]): r for r in rows}
    for model in sorted({r["model"] for r in rows}):
        names = sorted({r["harness"] for r in rows if r["model"] == model}, key=lambda h: order[h])
        for a, b in [(x, y) for i, x in enumerate(names) for y in names[i + 1:]]:
            pairs = [(by[model, a, t, i], by[model, b, t, i]) for (m, h, t, i) in by
                     if m == model and h == a and (model, b, t, i) in by]
            both = [(x["t_success"], y["t_success"]) for x, y in pairs if x["success"] and y["success"]]
            if both:
                ratio = st.median(x / y for x, y in both)
                out.append(f"| {model} | {a} / {b} | {len(both)} | {ratio:.2f}× | {mean(x for x, _ in both):.1f} | "
                           f"{mean(y for _, y in both):.1f} |")
                summary[f"{model}/{a}_vs_{b}"] = dict(both=len(both), median_ratio=ratio)

    tasks = sorted({(r["task"], r["language"]) for r in rows})
    keys = [g for g in sorted(groups, key=lambda g: (g[0], order.get(g[1], 9)))]
    out += ["", "| Task | " + " | ".join(f"{m} {h}" for m, h in keys) + " |", "|" + "---|" * (len(keys) + 1)]
    for t, lang in tasks:
        cells = []
        for g in keys:
            rs = [r for r in groups[g] if r["task"] == t]
            cells.append(f"{sum(r['success'] for r in rs)}/{len(rs)}" if rs else "–")
        out.append(f"| {t}: {lang} | " + " | ".join(cells) + " |")
    exits = defaultdict(lambda: defaultdict(int))
    for r in rows:
        exits[f"{r['model']}/{r['harness']}"][r["exit"].split(":")[0]] += 1
    summary["exits"] = {k: dict(v) for k, v in exits.items()}
    print("\n".join(out))
    print("\nExit reasons:", json.dumps(summary["exits"], indent=1))
    print(f"\nTotal cost: ${sum(r['cost'] for r in rows):.2f} over {len(rows)} episodes")
    Path(dirs[0].rpartition("=")[2], "summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
