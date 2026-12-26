"""Run benchmark episodes with the mini-RUA loop. One folder per episode.

    python -m bench.run --model bedrock/gpt-6-astra --effort low --suite libero_goal --tasks 0-9 --inits 0 --out runs/dev1
    python -m bench.run --model bedrock/opus-5.5 --set t40-libero10 --out runs/l10 size=768 steps=3000

Trailing key=value pairs (JSON values) go to the environment's make(): size=768, steps=3000, pace=false,
shrink=wrist:448, stop_at_success=true. An environment is a module bench/<env>.py whose make(**task)
returns an episode with .robot, .instruction, .score() and .close(); --python runs it in another Python
environment through the bridge. The agent gets RGB images and proprioception, never simulator ground
truth. An episode ends when the agent says finish or a budget runs out, and success is judged then.

Each episode folder holds result.json, calls.jsonl (one line per model call) and the trajectory with its
images. The only thing taken from the simulator is its verdict on the final state.
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import time
import traceback
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from importlib import import_module
from multiprocessing import get_context
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
# bench/libero.py must not hide the libero package, so this folder stays off the import path.
sys.path[:] = [str(ROOT)] + [p for p in sys.path if p and Path(p).resolve() != ROOT / "bench"]


def span(text):
    """"0-3,7" -> [0, 1, 2, 3, 7]"""
    out = []
    for part in str(text).split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def option(text):
    """"key=value" -> (key, value); the value is JSON when it parses (448, true, {"a": 1}), else the text itself."""
    key, value = text.split("=", 1)
    try:
        return key, json.loads(value)
    except ValueError:
        return key, value


def pick_key(seed):
    """A Bedrock key from the file in MINIRUA_KEYS ("<id> <key>" per line), spread over keys by seed;
    else the one in the environment. Returns (key, account). The key itself is never written anywhere."""
    path = os.environ.get("MINIRUA_KEYS")
    if not path:
        return os.environ.get("AWS_BEARER_TOKEN_BEDROCK"), "default"
    rows = [line.split() for line in Path(path).read_text().splitlines() if line.strip()]
    ident, key = rows[zlib.crc32(seed.encode()) % len(rows)]
    return key, ident.rsplit("-at-", 1)[-1]


class Guarded:
    """A provider failure (after the adapter's retries) becomes a reply with no command, so the loop
    rejects it and asks again; five in a row end the episode."""

    def __init__(self, model):
        self.model, self.failures = model, 0

    def chat(self, messages, system):
        try:
            reply = self.model.chat(messages, system)
        except Exception as err:
            self.failures += 1
            if self.failures >= 5:
                raise
            return f"model error: {type(err).__name__}: {str(err)[:200]}"
        self.failures = 0
        return reply

    def __getattr__(self, name):
        return getattr(self.model, name)


class Watched:
    """The robot as the agent uses it, with the runner timing its first action. Nothing else is recorded
    here: what was sent and what came back is in the trajectory."""

    def __init__(self, robot, clock):
        self.robot, self.clock, self.first, self.count = robot, clock, None, 0

    def act(self, command):
        self.first = self.clock() if self.first is None else self.first
        self.count += 1
        return self.robot.act(command)

    def __getattr__(self, name):
        return getattr(self.robot, name)


def open_episode(a, task):
    if not a.python:
        return import_module(f"bench.{a.env}").make(**task)
    from minirua import Remote  # the simulator lives in another Python environment
    robot = Remote([a.python, "-m", "minirua", "serve", f"bench.{a.env}:make"], cwd=ROOT)
    first = robot.reset(**task)
    return SimpleNamespace(robot=robot, instruction=first["instruction"], hints=first.get("hints", ""),
                           condition=first.get("condition", ""), score=robot.score, close=robot.close)


def episode(a, task_id, init_id):
    from minirua import run
    from minirua.check import checker
    from minirua.models import Escalate, select
    from minirua.spec import specifier
    out = Path(a.out) / f"t{task_id}_i{init_id}"
    if (out / "result.json").exists():
        return json.loads((out / "result.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    options, account = {"effort": a.effort, "timeout": a.timeout, **({"max_tokens": a.max_tokens} if a.max_tokens else {})}, None
    options["jpeg"] = a.jpeg or None
    if a.model.startswith("bedrock/"):
        options["key"], account = pick_key(f"{a.label}{a.model}{task_id}{init_id}")
    model = select(a.model, **options)
    model = Guarded(Escalate(model, a.escalate) if a.escalate else model)
    judge = select(a.check, **{**options, "effort": a.check_effort}) if a.check else None
    writer = select(a.spec, **{**options, "effort": a.spec_effort}) if a.spec else None
    ep = open_episode(a, {"suite": a.suite, "task": task_id, "init": init_id, **a.options})
    t0 = time.monotonic()
    robot = Watched(ep.robot, lambda: time.monotonic() - t0)
    hints = "\n".join(h for h in (getattr(ep, "hints", ""), a.hints, a.notes) if h)
    check = checker(judge, hints, moves=a.check_moves) if judge else None
    try:
        status = run(ep.instruction, model, robot, hints="\n".join(h for h in (hints, a.rules) if h), turns=a.turns, seconds=a.seconds, budget=a.budget,
                     images=a.images, drop=a.drop, batch=a.batch, spec=specifier(writer, hints) if writer else None,
                     check=check, trace=out)
    except Exception as err:
        status = f"error: {type(err).__name__}: {str(err)[:200]}"
        (out / "error.txt").write_text(traceback.format_exc())
    wall = time.monotonic() - t0
    final = ep.score()
    ep.close()
    log = list(model.log) + [e for m in (writer, judge) if m for e in m.log]
    ok = [e for e in log if "error" not in e]
    lat = [e["latency"] for e in ok]
    saved = json.loads((out / "trajectory.json").read_text()) if (out / "trajectory.json").exists() else {}
    steps, history = saved.get("steps", []), saved.get("messages", [])
    total = lambda key: sum(e.get(key) or 0 for e in ok)
    result = {
        "harness": a.label, "condition": getattr(ep, "condition", "") or a.env, "model": a.model.split("/", 1)[1],
        "env": a.env, "suite": a.suite, "task": task_id, "init": init_id, "language": getattr(ep, "words", ep.instruction), "goal": getattr(ep, "goal", None), "spec": saved.get("spec"),
        "success": bool(final["success"]), "at_end": final.get("at_end"), "held_at": final.get("held_at"), "exit": status, "wall": round(wall, 2),
        "ttfa": robot.first and round(robot.first, 2), "steps": final.get("steps"),
        "turns": len(steps), "commands": robot.count, "checks": len(judge.log) if judge else None,
        "spec_time": round(writer.log[0]["latency"], 2) if writer and writer.log and "latency" in writer.log[0] else None,
        "doubts": sum("a fresh look at the images" in m["content"][0] for m in history if m["role"] == "user"),
        "memory": a.memory and f"{a.memory} ({max(0, len(a.notes.splitlines()) - 1)} rules)",
        "calls": len(log), "call_errors": len(log) - len(ok), "retries": sum(e.get("retries", 0) for e in log),
        "input": total("input"), "cached": total("cached"), "output": total("output"), "reasoning": total("reasoning"),
        "cost": round(total("cost"), 5), "latency_mean": round(statistics.mean(lat), 2) if lat else None,
        "latency_p50": round(statistics.median(lat), 2) if lat else None,
        "think_time": round(sum(s["think"] for s in steps), 2), "act_time": round(sum(s["act"] for s in steps), 2),
        "effort": a.effort, "account": account}
    for key in ("case", "changes"):  # LIBERO-MAX
        if key in final:
            result[key] = final[key]
    (out / "calls.jsonl").write_text("".join(json.dumps(e) + "\n" for e in log))
    (out / "result.json").write_text(json.dumps(result, indent=1))
    return result


def main():
    from minirua.memory import recall
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True, help="provider/model, e.g. bedrock/gpt-6-astra (see minirua/models)")
    p.add_argument("--effort", default="low", help="reasoning effort")
    p.add_argument("--escalate", help="effort for the call right after a stalled or rejected command, e.g. high")
    p.add_argument("--env", default="libero", help="bench/<env>.py")
    p.add_argument("--python", help="interpreter of the environment's own venv; default: this process")
    p.add_argument("--set", help="a named episode list from bench/sets/episodes.json (gives suite, tasks, inits)")
    p.add_argument("--suite", default="libero_10")
    p.add_argument("--tasks", default="0-9")
    p.add_argument("--inits", default="0")
    p.add_argument("--index", type=int, help="run only this episode of the list, counted from 0 (for streams)")
    p.add_argument("--out", required=True)
    p.add_argument("--label", default="minirua", help="harness name in the tables, to tell versions apart")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--turns", type=int, default=60, help="model calls per episode")
    p.add_argument("--seconds", type=float, default=600, help="wall-clock limit per episode")
    p.add_argument("--budget", type=float, default=3.0, help="USD limit per episode")
    p.add_argument("--images", type=int, default=16, help="recent turns that keep their images (0: all); the tables before 2026-12-25 used 4")
    p.add_argument("--drop", type=int, help="turns of old images dropped at a time (default: the same as --images)")
    p.add_argument("--jpeg", type=int, default=90, help="JPEG quality of the images sent to the model (0: as they come, which the tables before 2026-12-25 used)")
    p.add_argument("--batch", type=int, default=8, help="commands allowed in one reply")
    p.add_argument("--check", help="model for an independent look when the agent says finish, e.g. bedrock/gpt-6-astra")
    p.add_argument("--check-effort", default="high")
    p.add_argument("--check-moves", type=int, default=12, help="also tell that look the commands of this many last turns, for tasks that ask for a motion (0: none, which the tables before 2026-12-25 used)")
    p.add_argument("--spec", help="model that first writes, from the first images, what done will look like (off by default)")
    p.add_argument("--spec-effort", default="high")
    p.add_argument("--hints", default="", help="text added to the prompt, or @file")
    p.add_argument("--rules", default="", help="text added to the agent's prompt only, not to the finish check, or @file")
    p.add_argument("--memory", help="the model's own notes from earlier episodes (bench.reflect writes them); read, not changed")
    p.add_argument("--max-tokens", type=int, help="output tokens a reply may use, hidden thinking included (default: the adapter's own, 16384)")
    p.add_argument("--timeout", type=float, default=120, help="seconds one model call may take")
    p.add_argument("options", nargs="*", help="key=value for the environment's make(); values are JSON")
    a = p.parse_args()
    if a.set:
        chosen = json.loads((ROOT / "bench/sets/episodes.json").read_text())[a.set]
        a.suite, a.tasks, a.inits = chosen["suite"], chosen["tasks"], chosen["inits"]
    a.hints = Path(a.hints[1:]).read_text() if a.hints.startswith("@") else a.hints
    a.rules = Path(a.rules[1:]).read_text().strip() if a.rules.startswith("@") else a.rules
    a.notes = recall(a.memory)
    a.options = dict(option(o) for o in a.options)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (Path(a.out) / "config.json").write_text(json.dumps({**vars(a), "commit": commit or None}, indent=1))
    jobs = [(t, i) for i in span(a.inits) for t in span(a.tasks)]
    jobs = jobs if a.index is None else jobs[a.index:a.index + 1]
    spent = 0.
    with ProcessPoolExecutor(a.workers, mp_context=get_context("spawn"), max_tasks_per_child=1) as pool:
        futures = {pool.submit(episode, a, t, i): (t, i) for t, i in jobs}
        for f in as_completed(futures):
            t, i = futures[f]
            try:
                r = f.result()
                spent += r["cost"]
                print(f"t{t} i{i} success={r['success']} exit={r['exit']} wall={r['wall']}s turns={r['turns']} "
                      f"cost=${r['cost']} total=${spent:.2f}", flush=True)
            except Exception as err:
                print(f"t{t} i{i} crashed: {err!r}", flush=True)


if __name__ == "__main__":
    main()
