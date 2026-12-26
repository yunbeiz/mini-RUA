"""Baseline: a coding-agent CLI (Claude Code or Codex) driving the robot through a `./robot` command.

The agent sees the same state, images and action format as the other harnesses, and its actions run
through the same tracker. It works headless in an empty folder with a fresh config; `./robot` talks to
this process through request files, so it also works inside the CLI's sandbox. The robot only moves
while a `./robot do` call runs, as in the sync loop.

    python bench/cli_agent.py --agent claude --model us.anthropic.claude-opus-5-5 --effort xhigh \
        --tasks 0-9 --inits 0 --out runs/cc-opus
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run import pick_key, span  # noqa: E402

CLIENT = r'''#!/usr/bin/python3
"""./robot look | ./robot do '<json>'"""
import json, os, sys, time, uuid
box = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".robot")
if len(sys.argv) < 2 or sys.argv[1] not in ("look", "do") or (sys.argv[1] == "do") != (len(sys.argv) == 3):
    sys.exit("usage: ./robot look | ./robot do '<json>'")
rid = uuid.uuid4().hex
tmp = os.path.join(box, "in", rid + ".tmp")
with open(tmp, "w") as f:
    json.dump({"cmd": sys.argv[1], "arg": sys.argv[2] if len(sys.argv) == 3 else None}, f)
os.rename(tmp, os.path.join(box, "in", rid + ".json"))
out = os.path.join(box, "out", rid + ".json")
for _ in range(36000):
    if os.path.exists(out):
        print(json.load(open(out))["text"])
        sys.exit(0)
    time.sleep(0.05)
sys.exit("robot did not answer")
'''

SHORT = {"us.anthropic.claude-opus-5-5": "opus-5.5", "openai.gpt-6-astra": "gpt-6-astra", "openai.gpt-6.1-sol": "gpt-6.1-sol"}

PROMPT = """You control a simulated robot arm through the ./robot command in this folder.

Task: {task}

Robot: {robot}

Commands (run them with your shell tool, from this folder):
  ./robot look          prints the current state as JSON and saves the camera images to front.png and wrist.png
                        in this folder; open the images to look at them
  ./robot do '<JSON>'   executes one JSON action, then prints the result and the new state (images are refreshed)

{actions} Nothing moves between your commands, so "keep" and "next" act like "path" here.
The episode ends as soon as the task is achieved. If you believe the task is done, run ./robot do '{{"finish":true}}'.
Work only through ./robot and the two images. Do not read or write other files or look for simulator or benchmark files.
Start with ./robot look."""


class Robot:
    """Serves ./robot requests on the thread that owns the simulator."""

    def __init__(self, arm, ws, *, ticks, period):
        from loop import decode, follow
        self.arm, self.ws, self.ticks, self.period = arm, ws, ticks, period
        self.decode, self.follow = decode, follow
        self.over, self.finished, self.commands = None, False, []
        for d in ("in", "out"):
            (ws / ".robot" / d).mkdir(parents=True, exist_ok=True)

    def report(self):
        state, cameras = self.arm.observe()
        for label, data in cameras.items():
            (self.ws / f"{label}.png").write_bytes(data)
        return f"State: {json.dumps(state)}\nImages refreshed: " + ", ".join(f"{k}.png" for k in cameras)

    def handle(self, req):
        if self.over:
            return f"The episode is over ({self.over}). Stop now."
        if req["cmd"] == "look":
            return self.report()
        try:
            kind, plan, _ = self.decode(req["arg"] or "", self.arm.axes, self.arm.limits)
        except ValueError as err:
            return f"rejected: {err}\n{self.report()}"
        if kind == "finish":
            self.over, self.finished = "you finished", True
            return "Finished. Stop now."
        result = self.follow(self.arm, plan, ticks=self.ticks, period=self.period) if plan else "kept"
        if result == "environment_ended":
            self.over = "task achieved" if self.arm.success else "step budget used up"
            return f"The episode is over ({self.over}). Stop now."
        return f"{result}\n{self.report()}"

    def serve_once(self):
        served = 0
        for f in sorted((self.ws / ".robot" / "in").glob("*.json")):
            try:
                req = json.loads(f.read_text())
            except json.JSONDecodeError:
                continue
            f.unlink()
            t0 = time.monotonic()
            text = self.handle(req)
            self.commands.append({"cmd": req["cmd"], "arg": (req.get("arg") or "")[:400], "t": t0,
                                  "seconds": round(time.monotonic() - t0, 2), "reply": text[:200]})
            out = self.ws / ".robot" / "out" / f.name
            out.with_suffix(".tmp").write_text(json.dumps({"text": text}))
            out.with_suffix(".tmp").rename(out)
            served += 1
        return served


def command(agent, model, effort):
    if agent == "claude":
        return ["claude", "-p", "--output-format", "stream-json", "--verbose", "--model", model,
                "--effort", effort, "--permission-mode", "acceptEdits", "--permission-prompts", "none",
                "--allowedTools", "Bash(./robot:*),Bash(./robot *),Read"]
    return ["codex", "exec", "--json", "--skip-git-repo-check", "--color", "never", "--ignore-user-config",
            "-s", "workspace-write", "-c", 'model_provider="amazon-bedrock"', "-m", model,
            "-c", f'model_reasoning_effort="{effort}"', "-"]


def usage(agent, model, out):
    """Tokens, model calls and list-price cost from the CLI's own records, even if it was stopped
    before its final summary: Claude Code's per-message usage, Codex's session token counts."""
    from models import PRICES
    u = {"input": 0, "cached": 0, "output": 0, "reasoning": 0, "cost": 0., "calls": 0, "tool_calls": 0}
    events = []
    for line in (out / "events.jsonl").read_text().splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    if agent == "claude":
        messages, written = {}, 0
        for ev in events:
            msg = ev.get("message") or {}
            if ev.get("type") == "assistant" and msg.get("id"):
                messages[msg["id"]] = msg.get("usage") or {}
                u["tool_calls"] += sum(b.get("type") == "tool_use" for b in msg.get("content") or [])
        for m in messages.values():
            u["cached"] += m.get("cache_read_input_tokens", 0)
            written += m.get("cache_creation_input_tokens", 0)
            u["input"] += m.get("input_tokens", 0) + m.get("cache_read_input_tokens", 0) + m.get("cache_creation_input_tokens", 0)
            u["output"] += m.get("output_tokens", 0)
        u["calls"] = len(messages)
        # Opus 5.5 list prices: $4 input, $5 cache write, $0.20 cache read, $20 output per million.
        u["cost"] = ((u["input"] - u["cached"] - written) * 4 + written * 5 + u["cached"] * .2 + u["output"] * 20) / 1e6
        final = [ev for ev in events if ev.get("type") == "result"]
        if final and final[-1].get("total_cost_usd"):
            u["cost"], u["reported_cost"] = final[-1]["total_cost_usd"], True
        return u
    totals = None
    for f in sorted((out / "codex_home" / "sessions").rglob("*.jsonl")):
        for line in f.read_text(errors="ignore").splitlines():
            if '"token_count"' in line:
                info = (json.loads(line).get("payload") or {}).get("info") or {}
                if info.get("total_token_usage"):
                    totals = info["total_token_usage"]
                    u["calls"] += 1
    u["tool_calls"] = sum(ev.get("type") == "item.completed" and (ev.get("item") or {}).get("type") == "command_execution"
                          for ev in events)
    if totals:
        u.update(input=totals["input_tokens"], cached=totals["cached_input_tokens"], output=totals["output_tokens"],
                 reasoning=totals.get("reasoning_output_tokens", 0))
    p = next((p for n, p in PRICES.items() if n.replace(".", "-") in model.replace(".", "-")), None)
    if p:
        u["cost"] = ((u["input"] - u["cached"]) * p[0] + u["cached"] * p[1] + u["output"] * p[2]) / 1e6
    return u


def episode(a, task_id, init_id):
    from libero_live import make
    out = (Path(a.out) / f"t{task_id}_i{init_id}").resolve()  # the CLI runs inside the work folder
    if (out / "result.json").exists():
        return json.loads((out / "result.json").read_text())
    ws = out / "workspace"
    shutil.rmtree(ws, ignore_errors=True)
    ws.mkdir(parents=True)
    key, account = pick_key(f"{a.agent}{a.model}{task_id}{init_id}")
    env, task, arm = make(a.suite, task_id, init_id, size=a.size, steps=a.steps)
    t0, marks, step = time.monotonic(), {}, arm.step

    def timed(target):
        marks.setdefault("ttfa", time.monotonic() - t0)
        ended = step(target)
        if arm.success:
            marks.setdefault("t_success", time.monotonic() - t0)
        return ended

    arm.step = timed
    robot = Robot(arm, ws, ticks=a.ticks, period=a.period)
    (ws / "robot").write_text(CLIENT)
    (ws / "robot").chmod(0o755)
    from loop import FORMAT
    target = "{" + ",".join(f'"{k}":0.0' for k in arm.axes) + "}"
    prompt = PROMPT.format(task=task.language, robot=arm.description, actions=FORMAT.format(t=target))
    envs = dict(os.environ, AWS_BEARER_TOKEN_BEDROCK=key, AWS_REGION="us-west-2",
                PATH=f"{Path.home()}/.local/bin:" + os.environ["PATH"])
    if a.agent == "claude":
        envs.update(CLAUDE_CONFIG_DIR=str(out / "claude_home"), CLAUDE_CODE_USE_BEDROCK="1", DISABLE_AUTOUPDATER="1")
    else:
        envs["CODEX_HOME"] = str(out / "codex_home")
        (out / "codex_home").mkdir(exist_ok=True)
    log = open(out / "events.jsonl", "w")
    proc = subprocess.Popen(command(a.agent, a.model, a.effort), cwd=ws, env=envs, stdin=subprocess.PIPE,
                            stdout=log, stderr=open(out / "stderr.txt", "w"), text=True)
    proc.stdin.write(prompt)
    proc.stdin.close()
    exit_status, ended = None, None
    try:
        while exit_status is None:
            served = robot.serve_once()
            if robot.over:
                exit_status = "environment_ended" if not robot.finished else "model_finished"
                ended = time.monotonic()
            elif proc.poll() is not None:
                robot.serve_once()
                exit_status = robot.over and "environment_ended" or f"agent_exited_{proc.returncode}"
            elif time.monotonic() - t0 >= a.seconds:
                exit_status = "time_limit"
            elif not served:
                time.sleep(.02)
    except Exception as err:
        exit_status = f"error: {type(err).__name__}: {err}"
        (out / "error.txt").write_text(traceback.format_exc())
    finally:
        ended = ended or time.monotonic()
        while proc.poll() is None and time.monotonic() - ended < 60:  # let it write its final usage
            robot.serve_once()
            time.sleep(.1)
        if proc.poll() is None:  # still going: stop it so it bills nothing more
            proc.terminate()
            try:
                proc.wait(30)
            except subprocess.TimeoutExpired:
                proc.kill()
        log.close()
    wall = ended - t0
    success = bool(arm.success or env.env._check_success())
    env.close()
    u = usage(a.agent, a.model, out)
    result = {"harness": f"{a.agent}-code" if a.agent == "claude" else "codex", "model": SHORT.get(a.model, a.model),
              "effort": a.effort, "task": task_id, "init": init_id, "language": task.language, "success": success,
              "exit": exit_status, "wall": round(wall, 2),
              "t_success": round(marks["t_success"], 2) if "t_success" in marks else None,
              "ttfa": round(marks["ttfa"], 2) if "ttfa" in marks else None, "steps": arm.steps,
              "calls": u["calls"], "tool_calls": u["tool_calls"], "robot_commands": len(robot.commands),
              "input": u["input"], "cached": u["cached"], "output": u["output"], "reasoning": u["reasoning"],
              "cost": round(u["cost"], 5), "account": account, "think_time": None,
              "reported_cost": u.get("reported_cost", False)}
    (out / "commands.json").write_text(json.dumps(robot.commands, indent=1))
    if isinstance(getattr(env, "log", None), list):  # LIBERO-MAX: when the change happened
        result["changes"] = env.log
    (out / "result.json").write_text(json.dumps(result, indent=1))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--agent", choices=["claude", "codex"], required=True)
    p.add_argument("--model", required=True, help="us.anthropic.claude-opus-5-5 or openai.gpt-6-astra")
    p.add_argument("--effort", default="xhigh")
    p.add_argument("--suite", default="libero_10")
    p.add_argument("--tasks", default="0-9")
    p.add_argument("--inits", default="0-4")
    p.add_argument("--out", required=True)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--seconds", type=float, default=900)
    p.add_argument("--steps", type=int, default=1000)
    p.add_argument("--ticks", type=int, default=80)
    p.add_argument("--period", type=float, default=.05)
    p.add_argument("--size", type=int, default=224)
    a = p.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "config.json").write_text(json.dumps(vars(a), indent=1))
    jobs = [(t, i) for i in span(a.inits) for t in span(a.tasks)]
    with ProcessPoolExecutor(a.workers, mp_context=get_context("spawn"), max_tasks_per_child=1) as pool:
        futures = {pool.submit(episode, a, t, i): (t, i) for t, i in jobs}
        for f in as_completed(futures):
            t, i = futures[f]
            try:
                r = f.result()
                print(f"t{t} i{i} success={r['success']} exit={r['exit']} wall={r['wall']}s "
                      f"turns={r['calls']} cost=${r['cost']}", flush=True)
            except Exception as err:
                print(f"t{t} i{i} crashed: {err!r}", flush=True)


if __name__ == "__main__":
    main()
