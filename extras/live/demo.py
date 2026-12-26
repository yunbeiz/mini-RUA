"""Two deterministic numeric test fixtures. No simulator, network or hardware needed."""
import argparse
import json
import tempfile
from pathlib import Path
from loop import run, rethink
from models import select


class Stage:
    axes = ("x", "y")
    description = "XY stage. Add x and y to their respective positions. Target both at 0."
    start = (2, -3)

    def __init__(self):
        self.position = list(self.start)

    def observe(self):
        return dict(zip(self.axes, self.position)), {}

    def step(self, action):
        self.position = [x + dx for x, dx in zip(self.position, action)]
        return all(abs(x) < 1e-6 for x in self.position)


class TwinRails(Stage):
    axes = ("left", "right", "lift")
    description = ("Opposed slides on a lift. Add left and lift. The right encoder is reversed, "
                   "so its measured position changes by minus the right command. Target all at 0.")
    start = (-2, 1, 3)

    def step(self, action):
        left, right, lift = action
        return super().step([left, -right, lift])


def scripted(prompt, images):
    """Reference feedback controller for the two numeric fixtures only."""
    state = json.loads(prompt.split("\nState: ")[1].splitlines()[0])
    delta = {k: max(-1, min(1, x if k == "right" else -x)) for k, x in state.items()}
    return json.dumps({"move": delta})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="scripted")
    parser.add_argument("--robot", choices=["stage", "twin", "both"], default="both")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--rethink", type=Path)
    args = parser.parse_args()
    model = scripted if args.model == "scripted" else select(args.model)
    if args.rethink:
        print("Proposal only, no step:", rethink(args.rethink, model))
        return
    root = args.out or Path(tempfile.mkdtemp(prefix="robot-loop-"))
    for key, cls in [("stage", Stage), ("twin", TwinRails)]:
        if args.robot in ("both", key):
            robot = cls()
            result = run("Return every axis to zero.", model, robot, root / key, turns=6)
            print(key, result, robot.position)
    print("Saved turns:", root.resolve())


if __name__ == "__main__":
    main()
