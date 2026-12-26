"""recost_episodes.py out.json <run dir globs...>   (run from runs/): per episode, exact list-price cost from the saved per-call
token counts (mini-RUA: calls.jsonl) and the CLI's own final usage (Claude Code: events.jsonl)."""
import glob, json, os, sys
# USD per million tokens: input, cached input, output; and the price of a cache write relative to input
P = {"opus-5.6": (4, .2, 20, 1.25), "opus-5.5": (4, .2, 20, 1.25), "sonnet-5.6": (2, .1, 10, 1.25), "sonnet-5.5": (2, .1, 10, 1.25), "fable-5.2": (8, .2, 40, 1.25),
     "haiku-5.5": (.1, .01, .5, 1.25), "gpt-6.2-sol": (2, .1, 10, 1), "gpt-6.1-terra": (1, .05, 5, 1), "gpt-6.1-sol": (2, .1, 10, 1), "gpt-6.2-astra": (8, .4, 40, 1), "gpt-6-astra": (10, 1, 50, 1),
     "gemma-3-27b": (.23, .23, .38, 1), "kimi-k2.5": (.6, .6, 3, 1), "grok-4.7": (2.2, .55, 6.6, 1), "qwen3-vl": (.53, .53, 2.66, 1)}
def price(model):
    m = model.replace("claude-", "").replace("-5-", "-5.").replace("-6-", "-6.")
    for k in sorted(P, key=len, reverse=True):
        if k in m: return k, P[k]
    return None, None
out = []
for g in sys.argv[2:]:
    for res in sorted(glob.glob(g + "/*/*/result.json")):
        d = os.path.dirname(res); r = json.load(open(res)); parts = d.split("/")
        row = {"run": "/".join(parts[:3]), "subset": parts[-2], "task": r.get("task"), "init": r.get("init"), "model": r.get("model"), "harness": r.get("harness"), "recorded": r.get("cost"), "cli_cost": r.get("cli_cost"), "reported_cost": r.get("reported_cost")}
        if os.path.exists(d + "/calls.jsonl"):
            calls = [json.loads(l) for l in open(d + "/calls.jsonl") if l.strip()]; ok = [c for c in calls if "error" not in c]
            key, p = price(str(r.get("model")))
            nj = r.get("checks") or 0; nw = 1 if r.get("spec_time") is not None else 0
            role = ["loop"] * max(0, len(ok) - nj - nw) + ["spec"] * min(nw, max(0, len(ok) - nj)) + ["check"] * min(nj, len(ok))
            tot = {k: 0 for k in ("fresh", "written", "cached", "output", "out_loop", "out_spec", "out_check", "in_spec", "in_check", "cost_exact", "cost_loop", "big")}
            for c, ro in zip(ok, role):
                cached, written, inp, o = c.get("cached", 0) or 0, c.get("written", 0) or 0, c.get("input", 0) or 0, c.get("output", 0) or 0
                fresh = inp - cached - written; tot["fresh"] += fresh; tot["written"] += written; tot["cached"] += cached; tot["output"] += o; tot["out_" + ro] += o
                if ro != "loop": tot["in_" + ro] += inp
                if p:
                    q = p
                    if key == "haiku-5.5" and inp > 100000: q = (.5, .05, 2.5, 1.25); tot["big"] += 1
                    cst = (fresh * q[0] + written * q[0] * q[3] + cached * q[1] + o * q[2]) / 1e6; tot["cost_exact"] += cst
                    if ro == "loop": tot["cost_loop"] += cst
            row.update(tot); row["priced_as"] = key; row["n_calls"] = len(ok)
            if not p: row["cost_exact"] = None
        elif os.path.exists(d + "/events.jsonl") and "claude" in str(r.get("harness")):
            fin = None
            for l in open(d + "/events.jsonl", errors="ignore"):
                if '"type":"result"' in l or '"type": "result"' in l:
                    try: fin = json.loads(l)
                    except Exception: pass
            if fin:
                u = fin.get("usage") or {}; row.update(cli_output=u.get("output_tokens"), cli_written=u.get("cache_creation_input_tokens"), cli_cached=u.get("cache_read_input_tokens"), cli_fresh=u.get("input_tokens"), cli_total_cost=fin.get("total_cost_usd"),
                                                       cli_model_cost=sum((v.get("costUSD") or 0) for v in (fin.get("modelUsage") or {}).values()), cli_models=len(fin.get("modelUsage") or {}))
            row.update(tally_output=r.get("output"), tally_input=r.get("input"), tally_cached=r.get("cached"))
        out.append(row)
json.dump(out, open(sys.argv[1], "w")); print(len(out), "episodes")
