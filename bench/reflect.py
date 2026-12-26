"""One round of memory on a benchmark: the model reviews a run's episodes and rewrites its memory file.

    python -m bench.reflect runs/dev/round0 --model bedrock/gpt-6-astra --memory memory/astra.md
    python -m bench.run ... --hints @memory/astra.md             the next round starts with it

The reviewing is minirua.memory's: the model reads its own episodes as it saw them. The one thing
added from outside is whether the benchmark counted each episode a success, which is what a person
watching a real robot could say. Use it on development episodes only; a memory read during a test
stays as it is.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:] = [str(ROOT)] + [p for p in sys.path if p and Path(p).resolve() != ROOT / "bench"]


def main():
    from bench.run import pick_key
    from minirua.memory import learn
    from minirua.models import select
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+", help="run folders with t<task>_i<init>/ episodes")
    p.add_argument("--model", required=True)
    p.add_argument("--effort", default="medium")
    p.add_argument("--memory", required=True, help="the memory file to read and rewrite")
    p.add_argument("--most", type=int, default=8, help="rules to keep")
    p.add_argument("--blind", action="store_true", help="do not tell the reviewer how the benchmark judged the episodes")
    a = p.parse_args()
    options = {"effort": a.effort, "max_tokens": 4096, "timeout": 300}
    if a.model.startswith("bedrock/"):
        options["key"] = pick_key("reflect" + a.memory)[0]
    model = select(a.model, **options)
    folders = sorted(f.parent for run in a.runs for f in Path(run).rglob("trajectory.json") if (f.parent / "result.json").exists())
    verdicts = [json.loads((f / "result.json").read_text())["success"] for f in folders]
    outcomes = [f"the benchmark's check of the final scene: {'SUCCESS' if ok else 'FAILURE'}" for ok in verdicts]
    rules, blocks = learn(model, a.memory, folders, None if a.blind else outcomes, a.most)
    Path(a.memory).with_suffix(".notes.md").write_text(blocks + "\n")
    print(rules, f"\n\n{len(folders)} episodes reviewed ({sum(verdicts)} successes), ${model.spent:.2f}; wrote {a.memory}", sep="")


if __name__ == "__main__":
    main()
