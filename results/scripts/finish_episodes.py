"""finish_episodes.py out.json <run dir globs...>  (run from runs/): per episode, how it ended and what the finish check did."""
import glob, json, os, sys
out = []
for g in sys.argv[2:]:
    for res in sorted(glob.glob(g + "/*/*/result.json")):
        d = os.path.dirname(res); parts = d.split("/")
        try: r = json.load(open(res))
        except Exception: continue
        row = {"run": "/".join(parts[:3]), "subset": parts[-2], "task": r.get("task"), "init": r.get("init")}
        for k in ("success", "exit", "checks", "doubts", "wall", "think_time", "act_time", "spec_time", "turns", "steps", "cost", "input", "cached", "output", "calls", "commands", "harness", "model", "at_end", "held_at"):
            row[k] = r.get(k)
        if isinstance(row["exit"], str): row["exit"] = row["exit"][:40]
        tj = d + "/trajectory.json"
        if os.path.exists(tj) and (r.get("checks") or r.get("doubts")):
            try:
                t = json.load(open(tj)); msgs = t.get("messages", []); steps = t.get("steps", [])
                seen, at, why = 0, [], []
                for m in msgs:
                    if m.get("role") == "assistant": seen += 1
                    elif m.get("role") == "user":
                        c = m.get("content"); first = c[0] if isinstance(c, list) and c else c
                        first = first if isinstance(first, str) else (first.get("text", "") if isinstance(first, dict) else "")
                        if "a fresh look at the images" in first: at.append(seen); why.append(first[:260])
                row["doubt_turns"] = at; row["doubt_why"] = why[:2]; row["n_assistant"] = seen
                if at:
                    later = steps[at[0]:] if len(steps) >= at[0] else []
                    row["moves_after_first_doubt"] = sum(len(s.get("results") or []) for s in later); row["turns_after_first_doubt"] = len(later)
                    row["act_after_first_doubt"] = sum((s.get("act") or 0) for s in later); row["think_after_first_doubt"] = sum((s.get("think") or 0) for s in later)
            except Exception as e: row["traj_error"] = str(e)[:80]
        cj = d + "/calls.jsonl"
        if os.path.exists(cj) and r.get("checks"):
            try:
                calls = [json.loads(l) for l in open(cj) if l.strip()]; ok = [c for c in calls if "error" not in c]; ch = ok[-int(r["checks"]):]
                row["check_latency"] = sum(c.get("latency") or 0 for c in ch); row["check_cost"] = sum(c.get("cost") or 0 for c in ch)
                row["check_done"] = sum(str(c.get("text", "")).strip().upper().startswith("DONE") for c in ch)
            except Exception as e: row["calls_error"] = str(e)[:80]
        out.append(row)
json.dump(out, open(sys.argv[1], "w")); print(len(out), "episodes")
