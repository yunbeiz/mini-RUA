"""Run LIBERO episodes with one harness and one Bedrock model. Writes one folder per episode.

    python bench/run.py --harness live --model opus-5.5 --tasks 0-9 --inits 0-4 --out runs/opus-live

Harnesses share the robot adapter, model client, prompt text, action format and 20 Hz pacing:
  sync     loop.run   think, then move; the arm waits during every call
  live     live.Live  keep following the last valid path while the next call runs
  chat     chat.run   one conversation, one action per turn, cached history, newest images only
  miniswe  mini-swe-agent's DefaultAgent with the same actions (bench/miniswe_robot.py)
"""
import argparse
import json
import os
import statistics
import sys
import time
import traceback
import zlib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def span(text):
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def load_key():
    """Use AWS_BEARER_TOKEN_BEDROCK, else the server's ~/.claude/settings.json. Never printed."""
    if not os.environ.get("AWS_BEARER_TOKEN_BEDROCK"):
        env = json.loads((Path.home() / ".claude/settings.json").read_text())["env"]
        os.environ["AWS_BEARER_TOKEN_BEDROCK"] = env["AWS_BEARER_TOKEN_BEDROCK"]
        os.environ.setdefault("AWS_REGION", env.get("AWS_REGION", "us-west-2"))


def pick_key(seed):
    """A key from the file in MINIRUA_KEYS ("<id> <key>" per line), spread over keys by seed; else
    the default key. Returns (key, AWS account); the key itself is never written anywhere."""
    path = os.environ.get("MINIRUA_KEYS")
    if not path:
        load_key()
        return os.environ["AWS_BEARER_TOKEN_BEDROCK"], "default"
    rows = [line.split() for line in Path(path).read_text().splitlines() if line.strip()]
    ident, key = rows[zlib.crc32(seed.encode()) % len(rows)]
    return key, ident.rsplit("-at-", 1)[-1]


def guarded(model):
    """A provider failure (after retries) becomes an unparsable reply, so every harness rejects it the same way."""
    def call(prompt, images):
        try:
            return model(prompt, images)
        except Exception as err:
            return f"model error: {type(err).__name__}: {str(err)[:200]}"
    return call


def live(goal, model, arm, a):
    from live import Live
    agent = Live(arm, guarded(model), lease=a.lease, max_age=a.max_age, budget=a.calls, ticks=a.ticks)
    counts, exit_status = Counter(), None
    start = due = time.monotonic()
    agent.steer(goal)
    try:
        while exit_status is None:
            try:
                status = agent.tick()
            except ValueError:  # malformed reply: Live already revoked motion; ask again
                status = "rejected"
                agent.steer(goal)
            except Exception:  # provider failure after retries
                status = "model_error"
                agent.steer(goal)
            counts[status] += 1
            if counts["model_error"] > 5:
                exit_status = "model_errors"
            elif status == "ended":
                exit_status = "environment_ended"
            elif status == "finished":
                exit_status = "model_finished"
            elif status in ("budget", "expired"):
                exit_status = status
            elif time.monotonic() - start >= a.seconds:
                exit_status = "time_limit"
            else:
                now = time.monotonic()
                due = max(due + a.period, now)
                time.sleep(due - now)
    finally:
        running = list(agent.pending)
        agent.close()
        for job in running:  # wait so that every billed call is in the log
            try:
                job.result(timeout=180)
            except Exception:
                pass
    return exit_status, {"ticks": dict(counts), "dropped": agent.dropped}


def episode(a, task_id, init_id):
    from libero_live import make
    from models import BEDROCK, Bedrock
    out = Path(a.out) / f"t{task_id}_i{init_id}"
    if (out / "result.json").exists():
        return json.loads((out / "result.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    key, account = pick_key(f"{a.harness}{a.model}{task_id}{init_id}")
    os.environ["AWS_BEARER_TOKEN_BEDROCK"], os.environ["MSWEA_SILENT_STARTUP"] = key, "1"
    os.environ.setdefault("AWS_REGION", "us-west-2")
    env, task, arm = make(a.suite, task_id, init_id, size=a.size, steps=a.steps)
    model = Bedrock(BEDROCK[a.model], max_tokens=a.max_tokens, effort=a.effort, timeout=a.timeout)
    t0, marks, step = time.monotonic(), {}, arm.step

    def timed(target):
        marks.setdefault("ttfa", time.monotonic() - t0)
        ended = step(target)
        if arm.success:
            marks.setdefault("t_success", time.monotonic() - t0)
        return ended

    arm.step, extra = timed, {}
    try:
        if a.harness == "sync":
            from loop import run
            exit_status = run(task.language, guarded(model), arm, out / "turns", turns=a.calls,
                              ticks=a.ticks, period=a.period, seconds=a.seconds)
        elif a.harness == "live":
            exit_status, extra = live(task.language, model, arm, a)
        elif a.harness == "chat":
            from chat import run as chat_run
            model.cache, turns = True, []

            class Guarded:  # a provider failure becomes an unparsable reply, as in the other harnesses
                def chat(self, messages, system):
                    try:
                        return model.chat(messages, system)
                    except Exception as err:
                        return f"model error: {type(err).__name__}: {str(err)[:200]}"
            exit_status = chat_run(task.language, Guarded(), arm, turns=a.calls, ticks=a.ticks, period=a.period,
                                   seconds=a.seconds, log=turns)
            (out / "turns.json").write_text(json.dumps(turns, indent=1))
        else:
            from miniswe_robot import run as mini
            exit_status = mini(task.language, model, arm, out / "trajectory.json", calls=a.calls,
                               seconds=a.seconds, ticks=a.ticks, period=a.period)
    except Exception as err:
        exit_status = f"error: {type(err).__name__}: {str(err)[:200]}"
        (out / "error.txt").write_text(traceback.format_exc())
    wall = time.monotonic() - t0
    success = bool(arm.success or env.env._check_success())
    env.close()
    log = list(model.log)
    ok = [e for e in log if "error" not in e]
    lat = [e["latency"] for e in ok]
    result = {
        "harness": a.harness, "model": a.model, "task": task_id, "init": init_id, "language": task.language,
        "success": success, "exit": exit_status, "wall": round(wall, 2),
        "t_success": round(marks["t_success"], 2) if "t_success" in marks else None,
        "ttfa": round(marks["ttfa"], 2) if "ttfa" in marks else None, "steps": arm.steps,
        "calls": len(log), "call_errors": len(log) - len(ok), "retries": sum(e.get("retries", 0) for e in log),
        "input": sum(e.get("input", 0) for e in ok), "cached": sum(e.get("cached", 0) for e in ok),
        "output": sum(e.get("output", 0) for e in ok), "reasoning": sum(e.get("reasoning", 0) for e in ok),
        "cost": round(sum(e.get("cost") or 0 for e in ok), 5),
        "latency_mean": round(statistics.mean(lat), 2) if lat else None,
        "latency_p50": round(statistics.median(lat), 2) if lat else None,
        "think_time": round(sum(lat), 2), "effort": a.effort, "account": account, **extra}
    (out / "calls.jsonl").write_text("".join(json.dumps(e) + "\n" for e in log))
    if isinstance(getattr(env, "log", None), list):  # LIBERO-MAX: when the change happened
        result["changes"] = env.log
    (out / "result.json").write_text(json.dumps(result, indent=1))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--harness", choices=["sync", "live", "chat", "miniswe"], required=True)
    p.add_argument("--model", required=True, help="opus-5.5, gpt-6.1-sol, ... (see models.BEDROCK)")
    p.add_argument("--suite", default="libero_10")
    p.add_argument("--tasks", default="0-9")
    p.add_argument("--inits", default="0-4")
    p.add_argument("--out", required=True)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--calls", type=int, default=60, help="model calls per episode")
    p.add_argument("--seconds", type=float, default=300, help="wall-clock limit per episode")
    p.add_argument("--steps", type=int, default=1000, help="simulator steps per episode (50 s at 20 Hz)")
    p.add_argument("--ticks", type=int, default=80, help="steps before a target counts as stalled")
    p.add_argument("--period", type=float, default=.05, help="seconds per control step (real time)")
    p.add_argument("--lease", type=float, default=20., help="live: seconds a path stays valid without a reply")
    p.add_argument("--max-age", type=float, default=90., help="live: oldest observation a reply may act on")
    p.add_argument("--max-tokens", type=int, default=4096)
    p.add_argument("--effort", default="low", help="reasoning effort (output_config.effort for Claude)")
    p.add_argument("--timeout", type=float, default=120, help="seconds one model call may take")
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
                      f"calls={r['calls']} cost=${r['cost']}", flush=True)
            except Exception as err:
                print(f"t{t} i{i} crashed: {err!r}", flush=True)


if __name__ == "__main__":
    main()
