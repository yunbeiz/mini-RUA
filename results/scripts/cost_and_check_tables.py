"""cost_and_check_tables.py: where the money goes, what the finish check buys, where the time goes.

Writes four tables from per-episode collections made on the servers:

    cost_breakdown.csv         tokens and dollars by kind (fresh input, cache writes, cache reads, output)
    finish_check_paired.csv    the same 400 LIBERO episodes with and without one part of the harness
    finish_check_refusals.csv  what follows a refused finish, in runs with the check on
    time_by_ending.csv         median time per episode by how the episode ended, mini-RUA against the own agent

    python cost_and_check_tables.py <folder with the collections> [output folder]

The collections are JSON lists with one entry per episode, written by two small scripts run in the
runs/ folder of each server (they read result.json, trajectory.json, calls.jsonl and events.jsonl):

    recost*.json    from recost_episodes.py: per-call token counts priced at list prices (mini-RUA) and
                    the totals of Claude Code's own closing summary
    fin_first.json, fin_second.json, fin_k3_second.json
                    from finish_episodes.py: how each episode ended, the finish check's refusals, times

Prices are USD per million tokens: (input, cache write, cache read, output).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(".")
KEY = ["subset", "task", "init"]
LIBERO = ["libero_object", "libero_spatial", "libero_goal", "libero_10"]
PRICE = {"GPT-6 Astra": (10, 10, 1, 50), "GPT-6.2 Astra": (8, 8, .4, 40), "Opus 5.5": (4, 5, .2, 20), "Opus 5.6": (4, 5, .2, 20)}
KINDS = ["solved", "wrong finish", "robot time used up", "other"]


def load(names):
    """Every episode of these collections, LIBERO only, with the server it ran on (in the file's name)."""
    parts = [pd.DataFrame(json.loads((SRC / name).read_text())).assign(server="first" if "first" in name else "second")
             for name in names]
    d = pd.concat(parts, ignore_index=True)
    d = d[~d.run.str.contains("failed_cli") & d.subset.isin(LIBERO)]
    return d.drop_duplicates(["server", "run"] + KEY, keep="last")


def pick(d, *runs):
    """The episodes of these runs as one set; (server or None, run), a later run replaces an earlier one's episodes."""
    parts = [d[(d.run == run) & ((d.server == server) if server else True)] for server, run in runs]
    out = pd.concat(parts).drop_duplicates(KEY, keep="last").set_index(KEY).sort_index()
    assert len(out) == 400, (runs, len(out))
    return out


def kind(row):
    """How an episode ended. A CLI that exits without the finish command has also declared itself done."""
    exit_ = str(row.exit)
    if row.success:
        return "solved"
    if exit_ == "finished" or exit_.startswith("agent_exited"):
        return "wrong finish"
    return "robot time used up" if exit_ in ("ended", "time_limit", "turn_limit", "budget") else "other"


cost = load(["recost_first.json", "recost_second.json", "recost_first_k1.json", "recost2_first.json", "recost2_second.json"])
fin = load(["fin_first.json", "fin_second.json", "fin_k3_second.json"])
fin["success"] = fin.success.astype(bool)
fin["kind"] = fin.apply(kind, axis=1)

# The 400 paired LIBERO episodes of each model: initial states 1 to 10 for the two models of the larger
# test, 0 to 9 for the two newer ones (their state 1 is the earlier pilot; reruns replace failed calls).
NEW = lambda name: (("first", f"v36/k1/{name}"), ("second", f"v36/k1b/{name}"), ("second", f"v38/k2/{name}"), ("second", f"v61/n1/{name}"))
SETS = {
    "GPT-6 Astra": {"own": "Codex", "loop": [("second", "v61/a1/gpt-6-astra-loop")], "check": [(None, "v29/l1/gpt-6-astra")],
                    "released": [(None, "v32/x2/spec")], "agent": [(None, "v29/l1/codex")]},
    "GPT-6.2 Astra": {"own": "Codex", "loop": [("second", "v61/a1/gpt-6.2-astra-loop")], "check": [("second", "v61/a1/gpt-6.2-astra-check")],
                      "spec": [("second", "v61/a1/gpt-6.2-astra-spec")], "released": NEW("gpt-6.2-astra-spec"),
                      "agent": [("second", "v39/k3/codex-6.2"), ("second", "v61/n1/codex-6.2")]},
    "Opus 5.5": {"own": "Claude Code", "loop": [("second", "v61/a1/opus-5.5-loop")], "check": [(None, "v29/l1/opus-5.5")],
                 "released": [(None, "v32/x3/opus-spec")], "agent": [(None, "v29/l1/claude-code")]},
    "Opus 5.6": {"own": "Claude Code", "loop": [("second", "v61/a1/opus-5.6-loop")], "check": [("second", "v61/a1/opus-5.6-check")],
                 "spec": [("second", "v61/a1/opus-5.6-spec")], "released": NEW("opus-5.6-spec"),
                 "agent": [("second", "v38/k2/claude-code-5.6"), ("second", "v61/n1/claude-code-5.6")]},
}

# ---- 1. where the dollars go
rows = []
for model, s in SETS.items():
    p, claude = PRICE[model], model.startswith("Opus")
    for system, runs in (("mini-RUA", s["released"]), (s["own"], s["agent"])):
        f = pick(fin, *runs)
        if not claude:  # OpenAI on Bedrock: no charge for writing the cache; tokens from the per-call log or Codex's session totals
            fresh, written, read, out, total = (f.input - f.cached).mean(), 0.0, f.cached.mean(), f.output.mean(), f.cost.mean()
        elif system == "mini-RUA":
            c = pick(cost, *runs)
            fresh, written, read, out, total = c.fresh.mean(), c.written.mean(), c.cached.mean(), c.output.mean(), c.cost_exact.mean()
        else:  # Claude Code: the totals and the bill of its own closing summary
            c = pick(cost, *runs)
            fresh, written, read, out, total = c.cli_fresh.mean(), c.cli_written.mean(), c.cli_cached.mean(), c.cli_output.mean(), c.cli_total_cost.mean()
        dollars = [fresh * p[0] / 1e6, written * p[1] / 1e6, read * p[2] / 1e6, out * p[3] / 1e6]
        if system == "Claude Code":
            dollars[1] = total - dollars[0] - dollars[2] - dollars[3]  # what the CLI billed for cache writes
        assert abs(sum(dollars) - total) < 0.002, (model, system, sum(dollars), total)
        tokens = fresh + written + read
        rows.append({"model": model, "system": system, "episodes": 400, "model calls": round(f.calls.mean(), 1),
                     "fresh input tokens": round(fresh), "cache-write tokens": round(written), "cache-read tokens": round(read),
                     "output tokens": round(out), "$ fresh input": round(dollars[0], 3), "$ cache writes": round(dollars[1], 3),
                     "$ cache reads": round(dollars[2], 3), "$ output": round(dollars[3], 3), "$ per episode": round(total, 3),
                     "input tokens k": round(tokens / 1e3), "read from cache %": round(100 * read / tokens, 1),
                     "$ per M input tokens, all kinds": round(sum(dollars[:3]) / tokens * 1e6, 2),
                     "output share of cost %": round(100 * dollars[3] / total, 1), "output tokens per call": round(out / f.calls.mean()),
                     "note": "LIBERO, the model's 400 paired episodes; " + ("per-call token counts at list prices" if system == "mini-RUA" else
                             "tokens from Codex's own session totals at list prices" if system == "Codex" else "tokens and cost from Claude Code's closing summary")})
pd.DataFrame(rows).to_csv(OUT / "cost_breakdown.csv", index=False)

# ---- 2. the same episodes with and without one part
def interval(d):
    """Bootstrap 95% interval of a mean paired difference, in points."""
    idx = np.random.default_rng(0).integers(0, len(d), (4000, len(d)))
    return np.percentile(d[idx].mean(1) * 100, [2.5, 97.5]).round(2)


rows = []
for model, s in SETS.items():
    steps = [("loop alone -> + finish check", "loop", "check")]
    steps += ([("loop alone -> + goal step", "loop", "spec"), ("goal step -> + finish check (released)", "spec", "released")] if "spec" in s
              else [("finish check -> + goal step (released)", "check", "released")])
    for label, before, after in steps + [("loop alone -> released", "loop", "released")]:
        a, b = pick(fin, *s[before]), pick(fin, *s[after])
        assert a.index.equals(b.index)  # the same episodes, in the same order
        d = b.success.values.astype(float) - a.success.values.astype(float)
        lo, hi = interval(d)
        moved = pd.crosstab(a.kind, b.kind).reindex(index=KINDS, columns=KINDS, fill_value=0)
        count = lambda x, k: int((x.kind == k).sum())
        rows.append({"model": model, "comparison": label, "episodes": 400, "solved before": count(a, "solved"), "solved after": count(b, "solved"),
                     "points": round(100 * d.mean(), 2), "points lo": lo, "points hi": hi,
                     "wrong finishes before": count(a, "wrong finish"), "wrong finishes after": count(b, "wrong finish"),
                     "time used up before": count(a, "robot time used up"), "time used up after": count(b, "robot time used up"),
                     "wrong finish -> solved": int(moved.loc["wrong finish", "solved"]), "wrong finish -> wrong finish": int(moved.loc["wrong finish", "wrong finish"]),
                     "wrong finish -> time used up": int(moved.loc["wrong finish", "robot time used up"]),
                     "solved -> not solved": int(moved.loc["solved"].sum() - moved.loc["solved", "solved"]),
                     "median s before": round(a.wall.median(), 1), "median s after": round(b.wall.median(), 1)})
pd.DataFrame(rows).to_csv(OUT / "finish_check_paired.csv", index=False)

# ---- 3. what follows a refused finish
def refusals(model, setting, d):
    refused = d[d.doubts.fillna(0) > 0]
    first_ok = d[(d.exit.astype(str) == "finished") & (d.doubts.fillna(0) == 0)]
    after = refused.think_after_first_doubt.fillna(0) + refused.act_after_first_doubt.fillna(0)
    count = lambda k: int((refused.kind == k).sum())
    return {"model": model, "setting": setting, "episodes": len(d), "first finish accepted": len(first_ok), "of those right": int(first_ok.success.sum()),
            "episodes with a finish refused": len(refused), "of those solved": count("solved"), "of those wrong finish": count("wrong finish"),
            "of those time used up": count("robot time used up"), "mean s after first refusal": round(after.mean(), 1) if len(refused) else None,
            "mean check s": round(d.check_latency.mean(), 1), "checks per episode": round(d.checks.mean(), 2)}


rows = []
for model, s in SETS.items():
    rows += [refusals(model, "loop + check, 400", pick(fin, *s["check"])), refusals(model, "released, 400", pick(fin, *s["released"]))]
for model, pattern in (("GPT-6 Astra", r"v32/(x2|s3|s4|s5|c2)/spec"), ("Opus 5.5", r"(v32/x3|v34/ol\d)/opus-spec")):  # the larger test
    d = fin[fin.run.str.match(pattern)].drop_duplicates(KEY, keep="last")
    rows.append(refusals(model, f"released, all {len(d)}", d))
pd.DataFrame(rows).to_csv(OUT / "finish_check_refusals.csv", index=False)

# ---- 4. time by how the episode ended
rows = []
for model, s in SETS.items():
    r, o = pick(fin, *s["released"]), pick(fin, *s["agent"])
    assert r.index.equals(o.index)
    both = (r.success & o.success).values
    rows.append({"model": model, "episodes": 400, "median s, all: mini-RUA": round(r.wall.median()), "median s, all: own agent": round(o.wall.median()),
                 "both solved": int(both.sum()), "median s, both solved: mini-RUA": round(r[both].wall.median()), "median s, both solved: own agent": round(o[both].wall.median()),
                 "failed: mini-RUA n": int((~r.success).sum()), "failed: mini-RUA median s": round(r[~r.success].wall.median()),
                 "failed: mini-RUA robot time used up": int((r.kind == "robot time used up").sum()),
                 "failed: own agent n": int((~o.success).sum()), "failed: own agent median s": round(o[~o.success].wall.median()),
                 "failed: own agent robot time used up": int((o.kind == "robot time used up").sum())})
pd.DataFrame(rows).to_csv(OUT / "time_by_ending.csv", index=False)
print("wrote cost_breakdown.csv, finish_check_paired.csv, finish_check_refusals.csv, time_by_ending.csv to", OUT)
