"""Try red -> blue -> stop on a numeric simulator. The offline model sleeps on purpose."""
import argparse
import json
import sys
import time
from queue import SimpleQueue
from threading import Thread
from live import Live
from models import select


class Rail:
    axes = ("x",)
    description = "A rail. Track the specified color using its coordinates from state."
    marks = {"red": {"x": .9}, "blue": {"x": -.8}}

    def __init__(self):
        self.position = dict.fromkeys(self.axes, 0.)
        self.frames = 0
        self.marks = self.marks.copy()

    def observe(self):
        self.frames += 1
        return {"at": self.position.copy(), **self.marks}, {}

    def step(self, target):
        for axis, value in zip(self.axes, target):
            distance = value - self.position[axis]
            self.position[axis] = round(self.position[axis] + max(-.025, min(.025, distance)), 4)
        return False

    def hold(self):
        pass  # No inertia or queued motion. Only step() can change the position.

    def reached(self, target):
        return self.same(target, [self.position[a] for a in self.axes])

    def same(self, a, b):
        return all(abs(x - y) < 1e-9 for x, y in zip(a, b))


class Table(Rail):
    axes = ("x", "y")
    description = "An XY table. Track the specified color using its coordinates from state."
    marks = {"red": {"x": .9, "y": .6}, "blue": {"x": -.8, "y": -.5}}


def scripted(prompt, images, delay_red=True):
    goal = prompt.splitlines()[0].removeprefix("Task: ")
    state = json.loads(prompt.split("\nState: ")[1].splitlines()[0])
    # Force one red answer to arrive AFTER the new blue answer in the automatic demo.
    delayed = delay_red and goal == "red" and state["at"]["x"] > 0
    time.sleep(1.1 if delayed else .32)
    return json.dumps({"move": state[goal]})


def read_commands(inbox):
    for line in sys.stdin:
        inbox.put(line.strip())
        if line.strip() in ("quit", "退出"):
            return
    inbox.put("quit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot", choices=["rail", "table"], default="table")
    parser.add_argument("--interactive", action="store_true")
    parser.add_argument("--model", default="scripted", help="openai/ID or anthropic/ID (paid)")
    args = parser.parse_args()
    offline = args.model == "scripted"
    if not offline and not args.interactive:
        parser.error("Use --interactive for paid requests. Type a goal to begin.")
    robot = (Table if args.robot == "table" else Rail)()

    def local_model(prompt, images):
        return scripted(prompt, images, delay_red=not args.interactive)

    agent = Live(robot, local_model if offline else select(args.model),
                 lease=.6, max_age=2 if offline else 15, budget=100 if offline else 8)
    inbox = SimpleQueue()
    if args.interactive:
        print("Enter red / blue / swap / stop / quit. 红 / 蓝 / 交换 / 停 / 退出", flush=True)
        Thread(target=read_commands, args=(inbox,), daemon=True).start()
    script = {0: "red", 18: "blue", 51: "stop", 64: "quit"}
    aliases = {"交换": "swap", "红": "red", "蓝": "blue", "停": "stop", "退出": "quit"}
    start = time.monotonic()
    frame = moved = overlap = 0
    previous = None
    try:
        while True:
            if not args.interactive and frame in script:
                inbox.put(script[frame])
            while not inbox.empty():
                line = inbox.get()
                cmd = aliases.get(line, line)
                if cmd == "quit":
                    return
                if cmd == "stop":
                    agent.steer()
                elif cmd == "swap":
                    m = robot.marks
                    m["red"], m["blue"] = m["blue"], m["red"]
                    print("Markers swapped. Same goal, new observation.")
                elif cmd and (not offline or cmd in ("red", "blue")):
                    agent.steer(cmd)
                else:
                    print("Try red / blue / swap / stop / quit")
            before = robot.position.copy()
            status = agent.tick()
            changed = before != robot.position
            moved += changed
            overlap += changed and agent.thinking
            row = (agent.goal, status, agent.calls, agent.dropped)
            if row != previous or (changed and frame % 5 == 0):
                print(f"{time.monotonic()-start:5.2f}s  {agent.goal or '-':5} {status:8} "
                      f"{str(robot.position):28} calls={agent.calls} dropped={agent.dropped}", flush=True)
                previous = row
            if status == "budget":
                return
            frame += 1
            time.sleep(.05)
    finally:
        agent.close()
        print(f"samples={robot.frames} requests={agent.calls} moved={moved} "
              f"moved_while_pending={overlap} discarded={agent.dropped}")


if __name__ == "__main__":
    main()
