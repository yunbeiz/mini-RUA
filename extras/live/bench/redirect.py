"""Change the goal mid-motion on LIBERO and measure how each harness reacts.

The episode uses the LIBERO env of the NEW task (its own success check) but starts with another
instruction from the same scene. A fixed time after the arm first moves, the instruction changes.

    python bench/redirect.py --harness live --model gpt-6.1-sol --old 0 --new 1 --inits 0-4 --out runs/redirect

Per episode: old_steps (simulator steps still executed for the old goal after the change), react
(seconds from the change to the first step planned for the new goal) and success on the new goal.
"""
import argparse
import json
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run import guarded, load_key, span  # noqa: E402


def episode(a, init):
    import os
    from libero.libero import benchmark
    from libero_live import make
    from models import BEDROCK, Bedrock
    out = Path(a.out) / f"{a.harness}-{a.model}" / f"i{init}"
    if (out / "result.json").exists():
        return json.loads((out / "result.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    load_key()
    os.environ["MSWEA_SILENT_STARTUP"] = "1"
    first = benchmark.get_benchmark_dict()[a.suite]().get_task(a.old).language
    env, task, arm = make(a.suite, a.new, init, size=a.size, steps=a.steps)
    second = task.language
    model = Bedrock(BEDROCK[a.model], max_tokens=a.max_tokens, effort=a.effort)
    rec = {"moved": None, "old_steps": 0, "react": None}
    planned = [0]  # which goal the plan now executing was made for

    def changed():
        return rec["moved"] is not None and time.monotonic() >= rec["moved"] + a.delay

    step = arm.step

    def timed(target):
        now = time.monotonic()
        rec["moved"] = rec["moved"] or now
        if now >= rec["moved"] + a.delay:
            if planned[0] == 0:
                rec["old_steps"] += 1
            elif rec["react"] is None:
                rec["react"] = now - rec["moved"] - a.delay
        return step(target)

    arm.step, t0 = timed, time.monotonic()
    try:
        if a.harness == "sync":
            from loop import run

            def goal():
                planned[0] = int(changed())
                return [first, second][planned[0]]
            exit_status = run(goal, guarded(model), arm, out / "turns", turns=a.calls, ticks=a.ticks,
                              period=a.period, seconds=a.seconds)
        elif a.harness == "live":
            from live import Live
            agent = Live(arm, guarded(model), lease=a.lease, max_age=a.max_age, budget=a.calls, ticks=a.ticks)
            agent.steer(first)
            exit_status, due = None, time.monotonic()
            try:
                while exit_status is None:
                    if planned[0] == 0 and changed():  # commands are delivered before each tick
                        agent.steer(second)  # revoke at once; replies for the old goal can no longer move
                        planned[0] = 1
                    try:
                        status = agent.tick()
                    except ValueError:
                        status = "rejected"
                        agent.steer([first, second][planned[0]])
                    if status == "ended":
                        exit_status = "environment_ended"
                    elif status in ("finished", "budget", "expired"):
                        exit_status = status
                    elif time.monotonic() - t0 >= a.seconds:
                        exit_status = "time_limit"
                    else:
                        now = time.monotonic()
                        due = max(due + a.period, now)
                        time.sleep(due - now)
            finally:
                running = list(agent.pending)
                agent.close()
                for job in running:
                    try:
                        job.result(timeout=180)
                    except Exception:
                        pass
        else:
            from miniswe_robot import RobotEnvironment
            from miniswe_robot import run as mini

            class Interrupted(RobotEnvironment):
                """The user's new instruction arrives with the next observation, as a chat message would."""
                told = False

                def execute(self, action, cwd="", **kwargs):
                    planned[0] = int(self.told)
                    result = super().execute(action, cwd, **kwargs)
                    if changed() and not self.told:
                        result["output"] += (f"\nNew instruction from the user, replacing the task above: "
                                             f"{second}\n")
                        self.told = True
                    return result
            exit_status = mini(first, model, arm, out / "trajectory.json", calls=a.calls, seconds=a.seconds,
                               ticks=a.ticks, period=a.period, env=Interrupted(arm, ticks=a.ticks, period=a.period))
    except Exception as err:
        exit_status = f"error: {type(err).__name__}: {str(err)[:200]}"
        (out / "error.txt").write_text(traceback.format_exc())
    wall = time.monotonic() - t0
    success = bool(arm.success or env.env._check_success())
    env.close()
    log = [e for e in model.log if "error" not in e]
    result = {"harness": a.harness, "model": a.model, "init": init, "first": first, "second": second,
              "delay": a.delay, "success": success, "exit": exit_status, "wall": round(wall, 2),
              "changed_at": round(rec["moved"] - t0 + a.delay, 2) if rec["moved"] else None,
              "old_steps": rec["old_steps"], "react": None if rec["react"] is None else round(rec["react"], 2),
              "steps": arm.steps, "calls": len(model.log), "cost": round(sum(e.get("cost") or 0 for e in log), 5)}
    (out / "calls.jsonl").write_text("".join(json.dumps(e) + "\n" for e in model.log))
    (out / "result.json").write_text(json.dumps(result, indent=1))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--harness", choices=["sync", "live", "miniswe"], required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--suite", default="libero_10")
    p.add_argument("--old", type=int, default=0, help="task whose instruction is given first")
    p.add_argument("--new", type=int, default=1, help="task the instruction changes to (same scene)")
    p.add_argument("--inits", default="0-4")
    p.add_argument("--delay", type=float, default=4., help="seconds after the first motion")
    p.add_argument("--out", required=True)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--calls", type=int, default=40)
    p.add_argument("--seconds", type=float, default=180)
    p.add_argument("--steps", type=int, default=1000)
    p.add_argument("--ticks", type=int, default=80)
    p.add_argument("--period", type=float, default=.05)
    p.add_argument("--lease", type=float, default=20.)
    p.add_argument("--max-age", type=float, default=90.)
    p.add_argument("--max-tokens", type=int, default=4096)
    p.add_argument("--effort", default="low")
    p.add_argument("--size", type=int, default=224)
    a = p.parse_args()
    with ProcessPoolExecutor(a.workers, mp_context=get_context("spawn"), max_tasks_per_child=1) as pool:
        futures = {pool.submit(episode, a, i): i for i in span(a.inits)}
        for f in as_completed(futures):
            try:
                r = f.result()
                print(f"i{r['init']} success={r['success']} old_steps={r['old_steps']} react={r['react']} "
                      f"wall={r['wall']} exit={r['exit']}", flush=True)
            except Exception as err:
                print(f"i{futures[f]} crashed: {err!r}", flush=True)


if __name__ == "__main__":
    main()
