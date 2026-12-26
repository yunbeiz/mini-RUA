"""Command line: minirua demo | run | serve.

    minirua demo                                   the built-in toy world with a scripted model, no key needed
    minirua demo --model openai/gpt-6-astra        the same world, driven by a real model from its images
    minirua run "pick up the cup" --model bedrock/opus-5.5 --robot my_robot:Arm
    minirua run "pick up the cup" --model anthropic/claude-opus-5-5 --serve "ssh arm-pc python -m minirua serve my_robot:Arm"
    minirua serve my_robot:Arm speed=0.1           answer JSON lines on stdin/stdout (see robot.py)
"""
import argparse
import importlib
import json
import os
import sys
from pathlib import Path

from .agent import run
from .check import checker
from .memory import learn, recall
from .robot import Remote, serve
from .spec import specifier


def load(spec):
    """"package.module:name" -> the object, looking in the current folder too."""
    sys.path.insert(0, os.getcwd())
    module, _, name = spec.partition(":")
    return getattr(importlib.import_module(module), name)


class Confirmed:
    """A robot whose every command a person at the keyboard must approve."""

    def __init__(self, robot):
        self.robot = robot

    def act(self, command):
        if input(f"run {json.dumps(command)} ? [y/N] ").strip().lower() in ("y", "yes"):
            return self.robot.act(command)
        return "rejected: the operator said no"

    def __getattr__(self, name):
        return getattr(self.robot, name)


def main(argv=None):
    p = argparse.ArgumentParser(prog="minirua", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    for name in ("run", "demo"):
        s = sub.add_parser(name)
        if name == "run":
            s.add_argument("task")
            s.add_argument("--robot", help="module:factory for a Robot in this Python environment")
            s.add_argument("--serve", help="command that starts `minirua serve ...` somewhere else")
            s.add_argument("--hints", default="", help="what you know in advance, as text or @file")
        s.add_argument("--model", required=name == "run", help="provider/model, e.g. bedrock/opus-5.5 (see models)")
        s.add_argument("--effort", help="reasoning effort, passed to the provider")
        s.add_argument("--turns", type=int, default=60)
        s.add_argument("--seconds", type=float)
        s.add_argument("--budget", type=float, help="stop once the model calls have cost this many USD")
        s.add_argument("--images", type=int, default=16, help="recent turns that keep their images (0: all)")
        s.add_argument("--drop", type=int, help="turns of old images dropped at a time (default: the same as --images)")
        s.add_argument("--jpeg", type=int, default=90, help="JPEG quality of the images sent to the model (0: as they come)")
        s.add_argument("--max-tokens", type=int, help="output tokens a reply may use, hidden thinking included")
        s.add_argument("--no-spec", dest="spec", action="store_false",
                       help="skip the goal step (one call that first writes down, from the first images, what done will look like)")
        s.add_argument("--check", action="store_true", help="take a fresh look at the images when the model says finish")
        s.add_argument("--check-moves", type=int, default=12,
                       help="turns of the robot's own commands given to that look as well, for tasks that ask for a motion (0: none)")
        s.add_argument("--confirm", action="store_true", help="ask before every command")
        s.add_argument("--memory", help="a file of lessons: read before the run, rewritten after it")
        s.add_argument("--trace", default="minirua-run", help="folder for the trajectory and images")
    s = sub.add_parser("serve")
    s.add_argument("factory", help="module:factory returning a Robot, or an episode for benchmark runners")
    s.add_argument("options", nargs="*", help="key=value arguments for the factory (values are JSON)")
    a = p.parse_args(argv)

    if a.do == "serve":
        options = {k: json.loads(v) for k, v in (o.split("=", 1) for o in a.options)}
        return serve(lambda **task: load(a.factory)(**{**options, **task}))
    if a.do == "demo":
        from .toy import Scripted, Toy
        robot = Toy()
        task, hints, scripted = robot.task, "", Scripted(robot)
    else:
        if bool(a.robot) == bool(a.serve):
            p.error("give exactly one of --robot and --serve")
        robot = load(a.robot)() if a.robot else Remote(a.serve)
        task, hints, scripted = a.task, a.hints, None
        hints = Path(hints[1:]).read_text() if hints.startswith("@") else hints
    if a.model:
        from .models import select
        model = select(a.model, jpeg=a.jpeg or None, **({"effort": a.effort} if a.effort else {}),
                       **({"max_tokens": a.max_tokens} if a.max_tokens else {}))
    else:
        model = scripted
    hints = "\n".join(h for h in (hints, recall(a.memory)) if h)
    status = run(task, model, Confirmed(robot) if a.confirm else robot, hints=hints, turns=a.turns,
                 seconds=a.seconds, budget=a.budget, images=a.images, drop=a.drop, trace=a.trace,
                 spec=specifier(model, hints) if a.spec and a.model else None,
                 check=checker(model, hints, moves=a.check_moves) if a.check and a.model else None)
    if a.memory and a.model:  # the model writes down what it learned; a person may say how it went
        said = input("Was the task done? [y/n, Enter to skip] ").strip().lower() if sys.stdin.isatty() else ""
        outcome = {"y": "the person watching said it was done", "n": "the person watching said it was NOT done"}.get(said[:1])
        learn(model, a.memory, [a.trace], [outcome] if outcome else None)
    for i, step in enumerate(json.loads((Path(a.trace) / "trajectory.json").read_text())["steps"], 1):
        print(f"[{i}] {step['reply'].strip()}\n    -> {'; '.join(step['results']) or 'finish'}")
    print(f"exit: {status}" + (f"   success: {robot.success()}" if a.do == "demo" else "")
          + (f"   cost: ${model.spent:.4f}" if getattr(model, "spent", 0) else "") + f"   trace: {a.trace}/")
    getattr(robot, "close", lambda: None)()


if __name__ == "__main__":
    main()
