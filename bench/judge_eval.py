"""How well does an independent check tell a real finish from a false one? Measured on past episodes.

    python -m bench.judge_eval runs/dev --model bedrock/gpt-6-astra --effort low

For every episode the agent ended with "finish", the checker gets the task and the last images the
agent saw, exactly what it would get inside the loop, and its verdict is compared with the
benchmark's verdict on that final state.
"""
import argparse
import collections
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:] = [str(ROOT)] + [p for p in sys.path if p and Path(p).resolve() != ROOT / "bench"]


def main():
    from bench.run import pick_key
    from minirua.check import checker
    from minirua.models import select
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+")
    p.add_argument("--model", required=True)
    p.add_argument("--effort", default="low")
    p.add_argument("--hints", default="", help="what counts as done, as the agent was told")
    a = p.parse_args()
    options = {"effort": a.effort, "timeout": 300}
    if a.model.startswith("bedrock/"):
        options["key"] = pick_key("judge" + a.model)[0]
    model = select(a.model, **options)
    check = checker(model, a.hints)
    cases = []
    for f in sorted(x for run in a.runs for x in Path(run).rglob("result.json")):
        result = json.loads(f.read_text())
        if result["exit"] != "finished" or not (f.parent / "trajectory.json").exists():
            continue
        data = json.loads((f.parent / "trajectory.json").read_text())
        last = [m for m in data["messages"] if m["role"] == "user"][-1]
        images = {part["image"].split("-", 1)[1][:-4]: (f.parent / part["image"]).read_bytes()
                  for part in last["content"] if isinstance(part, dict)}
        cases.append((str(f.parent), data["task"], images, result["success"]))
    with ThreadPoolExecutor(8) as pool:
        verdicts = list(pool.map(lambda c: check(c[1], {"images": c[2]}), cases))
    table = collections.Counter((truth, not why) for (_, _, _, truth), why in zip(cases, verdicts))
    print(f"{len(cases)} finishes: {sum(c[3] for c in cases)} real, {sum(not c[3] for c in cases)} false")
    print(f"real finish  -> checker says done {table[True, True]}, not done {table[True, False]}")
    print(f"false finish -> checker says done {table[False, True]}, not done {table[False, False]}")
    for (folder, _, _, truth), why in zip(cases, verdicts):
        if why:
            print(f"  {'real ' if truth else 'false'} {'/'.join(folder.split('/')[-3:])}: {why[:150]}")
    print(f"cost ${model.spent:.2f}")


if __name__ == "__main__":
    main()
