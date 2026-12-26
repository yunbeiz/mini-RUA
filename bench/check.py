"""A first check of an environment with no model and no cost: build one episode, look, move a little, score.

    python -m bench.check --suite libero_10 --task 0 --out check/
    python -m bench.check --env libero --python /path/to/venv/bin/python --out check/     through the bridge

Prints what the model would be told and every result, and saves the images. Options after the flags are
key=value for the environment's make(), as in bench/run.py.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.run import open_episode, option  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--env", default="libero")
    p.add_argument("--python")
    p.add_argument("--suite", default="libero_10")
    p.add_argument("--task", type=int, default=0)
    p.add_argument("--init", type=int, default=0)
    p.add_argument("--out", default="check")
    p.add_argument("--commands", help="a JSON array of commands to try instead of the default ones")
    p.add_argument("options", nargs="*")
    a = p.parse_args()
    options = dict(option(o) for o in a.options)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    ep = open_episode(a, {"suite": a.suite, "task": a.task, "init": a.init, **options})
    print(f"built in {time.monotonic() - t0:.1f} s\nTask: {ep.instruction}\n\n{ep.robot.describe()}\n")
    obs = ep.robot.observe()
    print("state:", json.dumps(obs["state"]), "\nimages:", {k: len(v) for k, v in obs["images"].items()})
    for name, png in obs["images"].items():
        (out / f"start-{name}.png").write_bytes(png)
    first = next(iter(obs["images"]))
    commands = json.loads(a.commands) if a.commands else [
        {"move_by": {"z": 0.05}}, {"move_by": {"z": -0.05}}, {"wait": 0.5}, {"look": first},
        {"look": {first: [100, 100]}}, {"move": {"nonsense": 1}}]
    for command in commands:
        t0 = time.monotonic()
        result = ep.robot.act(command)
        obs = ep.robot.observe()
        print(f"{json.dumps(command)} -> {result}   ({time.monotonic() - t0:.2f} s)   state: {json.dumps(obs['state'])}")
        for name, png in obs["images"].items():
            if name.endswith("_look"):  # what a look command added
                (out / f"{name}-{len(png)}.png").write_bytes(png)
    for name, png in obs["images"].items():
        (out / f"end-{name}.png").write_bytes(png)
    score = ep.score()
    print("\nscore (runner only):", json.dumps(score), f"\nimages saved in {out}/")
    ep.close()


if __name__ == "__main__":
    main()
