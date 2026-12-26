"""The Robot interface, and a bridge that lets a robot live in another process.

A robot is any object with these four methods. The loop knows nothing else about it:

    describe() -> str            the robot card: body, frame, units, cameras, commands and their ranges
    observe()  -> dict           {"images": {camera: png bytes}, "state": {...}}  what a real robot has
    act(command: dict) -> str    runs one command to its end: "done", "stalled: why" (stopped short),
                                 "rejected: why" (invalid, nothing moved), "ended: why" (no more commands)
    stop()                       halt now

Simulators rarely share a Python environment, and a real robot's adapter runs on its control PC. So
`serve` answers one JSON line per request on stdin/stdout, and `Remote` is the Robot on the other end:

    {"op": "describe"}                 -> {"text": "..."}
    {"op": "observe"}                  -> {"images": {"front": "<base64 png>"}, "state": {...}}
    {"op": "act", "command": {...}}    -> {"result": "done"}
    {"op": "stop"}                     -> {"ok": true}

Benchmark runners use two more, which never pass through the agent:

    {"op": "reset", "task": {...}}     -> {"instruction": "...", "hints": "...", "condition": "..."}
    {"op": "score"}                    -> {"success": false, ...}
"""
import json
import os
import subprocess
import sys
import threading
from base64 import b64decode, b64encode


def serve(make, lines=None, out=None):
    """Answer requests until the input closes. make() returns a Robot; for benchmarks make(**task)
    returns an episode with .robot, .instruction, .score() and .close(), built on each "reset"."""
    if out is None:  # replies own the real stdout; anything the simulator prints goes to stderr
        out = os.fdopen(os.dup(1), "w")
        os.dup2(2, 1)
    made = None

    def build(task=None):
        nonlocal made
        getattr(made, "close", lambda: None)()
        made = make(**(task or {}))
        return made

    for line in lines or sys.stdin:
        try:
            msg = json.loads(line)
            op = msg["op"]
            if op == "reset":
                made = build(msg.get("task"))
                reply = {"instruction": made.instruction, "hints": getattr(made, "hints", ""),
                         "condition": getattr(made, "condition", "")}
            elif op == "score":
                reply = made.score()
            else:
                source = made or build()
                robot = getattr(source, "robot", source)
                if op == "describe":
                    reply = {"text": robot.describe()}
                elif op == "observe":
                    obs = robot.observe()
                    reply = {"state": obs["state"],
                             "images": {k: b64encode(v).decode("ascii") for k, v in obs["images"].items()}}
                elif op == "act":
                    reply = {"result": robot.act(msg["command"])}
                elif op == "stop":
                    robot.stop()
                    reply = {"ok": True}
                else:
                    reply = {"error": f"unknown op {op!r}"}
        except Exception as err:  # the caller decides what a failed request means
            reply = {"error": f"{type(err).__name__}: {err}"}
        out.write(json.dumps(reply) + "\n")
        out.flush()
    getattr(made, "close", lambda: None)()


class Remote:
    """A Robot served by `command`, for example ["/envs/libero/bin/python", "-m", "minirua", "serve",
    "bench.libero:make"] or "ssh arm-pc python -m minirua serve my_robot:Arm"."""

    def __init__(self, command, patience=900, **popen):
        """patience: seconds one request may take. A robot process that has not answered by then is ended, so a
        hung simulator fails its episode instead of holding the caller for ever."""
        self.patience = patience
        self.process = subprocess.Popen(command, shell=isinstance(command, str), text=True,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, **popen)

    def call(self, op, **fields):
        timer = threading.Timer(self.patience, self.process.kill)
        timer.start()
        try:
            self.process.stdin.write(json.dumps({"op": op, **fields}) + "\n")
            self.process.stdin.flush()
            line = self.process.stdout.readline()
        except (BrokenPipeError, ValueError):
            line = ""
        finally:
            timer.cancel()
        if not line:
            raise RuntimeError(f"the robot process has exited, or did not answer within {self.patience} s and was ended")
        reply = json.loads(line)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply

    def describe(self):
        return self.call("describe")["text"]

    def observe(self):
        obs = self.call("observe")
        return {"images": {k: b64decode(v) for k, v in obs["images"].items()}, "state": obs["state"]}

    def act(self, command):
        return self.call("act", command=command)["result"]

    def stop(self):
        if self.process.poll() is None:
            self.call("stop")

    def reset(self, **task):  # benchmark runners only: {"instruction", "hints", "condition"}
        return self.call("reset", task=task)

    def score(self):  # benchmark runners only
        return self.call("score")

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.close()
            self.process.wait(30)
