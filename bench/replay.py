"""E0: replay old chat trajectories through the new LIBERO adapter. No model is called.

    python -m bench.replay runs/merged/lib10/gpt-6-astra-chat runs/merged/lib10/opus-5.5-chat --limit 20

Each folder holds t<task>_i<init>/ episodes from the 2026-12 chat runs: result.json, and turns.json or
(the earliest runs) calls.jsonl. Every old reply is checked with the old decoder, rewritten as new
commands and executed in a fresh episode. A replay matches when each turn's outcome, the final
success and the simulator step count equal the old record. Run it inside the same LIBERO fork
(plain, PRO, Plus or MAX environment) that produced the old run.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:] = [str(ROOT), str(ROOT / "extras/live")] + [p for p in sys.path if p and Path(p).resolve() != ROOT / "bench"]

AXES = ("x", "y", "z", "yaw", "grip")
LIMITS = {"x": (-1, 1), "y": (-1, 1), "z": (0, 2), "yaw": (-1.6, 1.6), "grip": (-1, 1)}  # as in the old runs


def convert(reply):
    """An old reply as new commands, or None if the old loop rejected it. [] means the old "keep"."""
    from loop import decode  # the decoder the old runs used
    try:
        kind, plan, _ = decode(reply, AXES, LIMITS)
    except ValueError:
        return None
    return [{"finish": True}] if kind == "finish" else [{"move": dict(zip(AXES, target))} for target in plan]


def outcome(results, n):
    """New results in the old loop's words."""
    if results and results[-1].startswith("ended"):
        return "environment_ended"
    if results and results[-1].startswith("stalled"):
        return f"stalled at target {len(results)} of {n}"
    return f"done ({n} targets)" if n else "kept"


def replay(folder, suite):
    from bench.libero import make
    old = json.loads((folder / "result.json").read_text())
    if (folder / "turns.json").exists():
        turns = json.loads((folder / "turns.json").read_text())
    else:  # the earliest runs logged replies only with the model calls
        calls = [json.loads(line) for line in (folder / "calls.jsonl").read_text().splitlines()]
        turns = [{"reply": c["text"], "result": None} for c in calls if "text" in c]
    ep = make(suite, old["task"], old["init"], size=64, pace=False, stop_at_success=True, patience=None, fingers=None, lean=None)  # as then
    same = total = 0
    try:
        for turn in turns:
            plan = convert(turn["reply"])
            if plan is None or plan == [{"finish": True}]:
                if plan:
                    break
                continue  # rejected then, nothing moved
            results = []
            for command in plan:
                results.append(ep.robot.act(command))
                if not results[-1].startswith("done"):
                    break
            new = outcome(results, len(plan))
            if turn["result"] is not None:
                total += 1
                same += new == turn["result"]
            if new == "environment_ended":
                break
        score = ep.score()
    finally:
        ep.close()
    ok = score["success"] == old["success"] and score["steps"] == old["steps"] and same == total
    return {"episode": f"{folder.parent.name}/{folder.name}", "turns": f"{same}/{total}" if total else "-",
            "success": f"{old['success']} -> {score['success']}", "steps": f"{old['steps']} -> {score['steps']}",
            "match": ok}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+", help="old run folders")
    p.add_argument("--suite", default="libero_10")
    p.add_argument("--limit", type=int, default=20, help="episodes in total")
    a = p.parse_args()
    folders = sorted(f.parent for run in a.runs for f in Path(run).glob("t*_i*/result.json"))[:a.limit]
    rows = []
    for folder in folders:
        try:
            rows.append(replay(folder, a.suite))
        except Exception as err:
            rows.append({"episode": f"{folder.parent.name}/{folder.name}", "turns": "-", "success": "-", "steps": "-",
                         "match": False, "error": f"{type(err).__name__}: {err}"})
        print(json.dumps(rows[-1]), flush=True)
    print(f"\n{sum(r['match'] for r in rows)}/{len(rows)} replays match the old records")
    sys.exit(0 if rows and all(r["match"] for r in rows) else 1)


if __name__ == "__main__":
    main()
