"""Print what the harness would write as "what done will look like" for each episode of a set, from
the first camera images alone. One model call per episode, no motion. For reading by eye before a run.

    python -m bench.specs --set t40-libero10 --model bedrock/gpt-6-astra --out runs/specs/astra
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:] = [str(ROOT)] + [p for p in sys.path if p and Path(p).resolve() != ROOT / "bench"]


def main():
    from bench.libero import make
    from bench.run import option, pick_key, span
    from minirua.models import select
    from minirua.spec import specifier
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--set", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--effort", default="high")
    p.add_argument("--out", required=True, help="folder for the first images and the text, one file per episode")
    p.add_argument("options", nargs="*", help="key=value for the environment's make()")
    a = p.parse_args()
    chosen = json.loads((ROOT / "bench" / "sets" / "episodes.json").read_text())[a.set]
    out = Path(a.out) / a.set
    out.mkdir(parents=True, exist_ok=True)
    for task in span(chosen["tasks"]):
        ep = make(chosen["suite"], task, int(chosen["inits"]), steps=50, pace=False, **dict(option(o) for o in a.options))
        key = pick_key(f"spec{a.model}{task}")[0] if a.model.startswith("bedrock/") else None
        model = select(a.model, effort=a.effort, max_tokens=4096, timeout=120, **({"key": key} if key else {}))
        first = ep.robot.observe()
        text = specifier(model, ep.hints)(ep.instruction, first)
        for name, png in first["images"].items():
            (out / f"t{task}-{name}.png").write_bytes(png)
        entry = model.log[-1] if getattr(model, "log", None) else {}
        (out / f"t{task}.json").write_text(json.dumps({"task": task, "language": ep.words, "spec": text, "cost": entry.get("cost"),
                                                       "latency": entry.get("latency"), "output": entry.get("output")}, indent=1))
        print(f"{a.set} {task} | {ep.words}\n{text}\n", flush=True)
        ep.close()


if __name__ == "__main__":
    main()
