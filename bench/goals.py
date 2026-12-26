"""Print what each episode of a set is told: the benchmark's instruction and the "done means" text
read from its task file. No model, no motion.

    python -m bench.goals --set t40-libero10
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:] = [str(ROOT)] + [p for p in sys.path if p and Path(p).resolve() != ROOT / "bench"]


def main():
    from bench.libero import make
    from bench.run import span
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--set", required=True)
    a = p.parse_args()
    chosen = json.loads((ROOT / "bench" / "sets" / "episodes.json").read_text())[a.set]
    for task in span(chosen["tasks"]):
        ep = make(chosen["suite"], task, int(chosen["inits"]), size=128, steps=50, pace=False)
        print(f"{a.set} {task} | {ep.words}\n    {ep.goal or '(nothing read; general rule: ' + ep.hints[:60] + '...)'}", flush=True)
        ep.close()


if __name__ == "__main__":
    main()
