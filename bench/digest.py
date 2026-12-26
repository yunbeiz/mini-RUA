"""Read one episode, or a whole run, the way a person debugging it would: from what the agent saw and did.

    python -m bench.digest runs/dev1                a line per episode
    python -m bench.digest runs/dev1/t3_i0          every turn: what the model said and what came back
"""
import json
import sys
from pathlib import Path


def line(folder):
    r = json.loads((folder / "result.json").read_text())
    steps = json.loads((folder / "trajectory.json").read_text())["steps"] if (folder / "trajectory.json").exists() else []
    results = [x.split(":")[0] for s in steps for x in s["results"]]
    count = {k: results.count(k) for k in ("done", "stalled", "rejected")}
    return (f"{folder.name:9} {'OK  ' if r['success'] else 'FAIL'} exit={r['exit'][:10]:10} turns={r.get('turns', r.get('calls')):3} "
            f"d/s/r={count['done']}/{count['stalled']}/{count['rejected']} steps={r.get('steps')} wall={r['wall']:4.0f}s "
            f"${r['cost']:.2f} | {r['language'][:60]}")


def episode(folder, width=260):
    print(line(folder), "\n")
    for i, s in enumerate(json.loads((folder / "trajectory.json").read_text())["steps"], 1):
        print(f"[{i}] think {s['think']:.0f}s act {s['act']:.0f}s | {' '.join(s['reply'].split())[:width]}")
        for result in s["results"]:
            print(f"      -> {result}")


def main():
    target = Path(sys.argv[1])
    if (target / "result.json").exists():
        return episode(target)
    folders = sorted(f.parent for f in target.rglob("result.json"))
    for folder in folders:
        print(line(folder))
    rows = [json.loads((f / "result.json").read_text()) for f in folders]
    if rows:
        print(f"\n{sum(r['success'] for r in rows)}/{len(rows)} succeeded, ${sum(r['cost'] for r in rows):.2f} in total, "
              f"median wall {sorted(r['wall'] for r in rows)[len(rows) // 2]:.0f}s")


if __name__ == "__main__":
    main()
