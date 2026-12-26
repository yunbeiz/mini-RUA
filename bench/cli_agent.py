"""Baseline: a coding-agent CLI (Claude Code, Codex, Qwen Code, Kimi Code CLI or Grok Build) driving the same robot
through a `./robot` command.

The CLI agent gets the robot's own description, and `./robot observe` and `./robot act` reach the same
Robot object the mini-RUA loop uses, so any environment that works with bench/run.py has this baseline
too. The agent works headless in an empty folder with a fresh config; `./robot` talks to this process
through request files, so it also works inside the CLI's sandbox. The robot moves only while a
`./robot act` call runs.

    python -m bench.cli_agent --agent claude --model us.anthropic.claude-opus-5-5 --effort xhigh --set t40-libero10 --out runs/cc
    python -m bench.cli_agent --agent qwen --model qwen.qwen3-vl-235b-a22b --suite libero_object --out runs/qwen-code

Qwen Code, Kimi Code CLI and Grok Build are not on the PATH: they are looked for in $MINIRUA_CLIS (default: clis/
beside the code folder), as qwen|kimi/node_modules/.bin/<name> with node/bin next to them, and grok/home/.grok/bin/grok
(installed with HOME=clis/grok/home and run once, so that its runtime is unpacked there). They talk Chat Completions
to Bedrock through bench/relay.py and run inside bubblewrap, where they see only /usr, /etc, their own install folder
(all read-only), the work folder and their config folder: not the home folder, the key file, the benchmark's files
or older runs.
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.run import ROOT, Watched, open_episode, option, pick_key, span  # noqa: E402

CLIENT = r'''#!/usr/bin/python3
"""./robot observe | ./robot act '<json>'"""
import json, os, sys, time, uuid
box = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".robot")
if len(sys.argv) < 2 or sys.argv[1] not in ("observe", "act") or (sys.argv[1] == "act") != (len(sys.argv) == 3):
    sys.exit("usage: ./robot observe | ./robot act '<json>'")
rid = uuid.uuid4().hex
tmp = os.path.join(box, "in", rid + ".tmp")
with open(tmp, "w") as f:
    json.dump({"op": sys.argv[1], "arg": sys.argv[2] if len(sys.argv) == 3 else None}, f)
os.rename(tmp, os.path.join(box, "in", rid + ".json"))
out = os.path.join(box, "out", rid + ".json")
for _ in range(36000):
    if os.path.exists(out):
        print(json.load(open(out))["text"])
        sys.exit(0)
    time.sleep(0.05)
sys.exit("robot did not answer")
'''

SHORT = {"us.anthropic.claude-opus-5-5": "opus-5.5", "us.anthropic.claude-opus-5-6": "opus-5.6",
         "openai.gpt-6-astra": "gpt-6-astra", "openai.gpt-6.2-astra": "gpt-6.2-astra", "openai.gpt-6.1-sol": "gpt-6.1-sol",
         "qwen.qwen3-vl-235b-a22b": "qwen3-vl-235b", "moonshotai.kimi-k2.5": "kimi-k2.5", "us.xai.grok-4.7": "grok-4.7"}
HARNESS = {"claude": "claude-code", "codex": "codex", "qwen": "qwen-code", "kimi": "kimi-code", "grok": "grok-build"}
# USD per million tokens (input, cached input, output), as in minirua/models.
PRICES = {"opus-5.5": (4.0, 0.2, 20.0), "opus-5.6": (4.0, 0.2, 20.0), "gpt-6-astra": (10.0, 1.0, 50.0), "gpt-6.2-astra": (8.0, 0.4, 40.0),
          "gpt-6.1-sol": (2.0, 0.1, 10.0), "qwen3-vl-235b": (0.53, 0.53, 2.66), "kimi-k2.5": (0.6, 0.6, 3.0),
          "grok-4.7": (2.2, 0.55, 6.6)}

PROMPT = """You control a robot through the ./robot command in this folder.

Task: {task}

{robot}
{hints}
Run these with your shell tool, from this folder:
  ./robot observe          prints the robot's state as JSON and saves its camera images as PNG files in this folder;
                           open the images to look at them
  ./robot act '<JSON>'     runs one JSON command, or a JSON array of up to {batch} commands in order (if one does not end
                           in "done" the rest are skipped), then prints every result and the new state; the images are refreshed

Nothing moves between your commands. When you can see in the images that the task is done, run
./robot act '{{"finish": true}}'. Work only through ./robot and the images. Do not read or write other files or look
for simulator or benchmark files. Start with ./robot observe."""


class Relay:
    """Serves ./robot requests on the thread that owns the robot."""

    def __init__(self, robot, ws, batch):
        self.robot, self.ws, self.batch = robot, ws, batch
        self.over, self.finished, self.requests = None, False, []
        for d in ("in", "out"):
            (ws / ".robot" / d).mkdir(parents=True, exist_ok=True)

    def report(self):
        obs = self.robot.observe()
        for name, data in obs["images"].items():
            (self.ws / f"{name}.png").write_bytes(data)
        return f"State: {json.dumps(obs['state'])}\nImages refreshed: " + ", ".join(f"{k}.png" for k in obs["images"])

    def handle(self, req):
        from minirua.agent import commands
        if self.over:
            return f"The episode is over ({self.over}). Stop now."
        if req["op"] == "observe":
            return self.report()
        results = []
        try:
            for command in commands(req["arg"] or "", self.batch):
                if "finish" in command:
                    self.over, self.finished = "you finished", True
                    return "Finished. Stop now."
                results.append(self.robot.act(command))
                if not results[-1].startswith("done"):
                    break
        except ValueError as err:
            results.append(f"rejected: {err}")
        if results[-1].startswith("ended"):
            self.over = "no more commands are accepted"
            return f"Result: {'; '.join(results)}\nThe episode is over. Stop now."
        return f"Result: {'; '.join(results)}\n{self.report()}"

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
            self.requests.append({"op": req["op"], "arg": (req.get("arg") or "")[:400], "t": t0,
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


def boxed(agent, model, out, ws, key, region, prompt):
    """Qwen Code, Kimi Code CLI or Grok Build: its config, a relay to Bedrock that holds the key, and a bubblewrap sandbox.
    Returns the command, its environment and what to write to its stdin."""
    from bench.relay import Relay
    clis = Path(os.environ.get("MINIRUA_CLIS") or ROOT.parent / "clis").resolve()
    home = (out / "cli_home").resolve()
    home.mkdir(exist_ok=True)
    ws = ws.resolve()
    relay = Relay(f"https://bedrock-runtime.{region}.amazonaws.com", key, out / "usage.jsonl",
                  limit=None if agent == "grok" else 3_600_000)  # Bedrock refuses Kimi and Qwen requests above about 4 MB
    base = f"http://127.0.0.1:{relay.port}/openai/v1"
    if agent == "qwen":
        (home / ".qwen").mkdir(exist_ok=True)
        entry = {"id": model, "name": model, "baseUrl": base, "envKey": "RELAY_KEY", "generationConfig": {"modalities": {"image": True}}}
        (home / ".qwen/settings.json").write_text(json.dumps({
            "security": {"auth": {"selectedType": "openai"}}, "model": {"name": model}, "modelProviders": {"openai": [entry]},
            "privacy": {"usageStatisticsEnabled": False}, "general": {"enableAutoUpdate": False},
            "permissions": {"deny": ["Edit", "Write", "WebFetch", "WebSearch"]}}, indent=1))
        run, stdin = [str(clis / "qwen/node_modules/.bin/qwen"), "--auth-type", "openai", "--output-format", "stream-json",
                      "--approval-mode", "yolo"], prompt
    elif agent == "kimi":
        (home / "config.toml").write_text(
            f'default_model = "robot"\ntelemetry = false\n\n[providers.relay]\ntype = "openai"\nbase_url = "{base}"\n'
            f'api_key = "local"\n\n[models.robot]\nprovider = "relay"\nmodel = "{model}"\nmax_context_size = 262144\n'
            'capabilities = ["tool_use", "image_in"]\n')
        run, stdin = [str(clis / "kimi/node_modules/.bin/kimi"), "-p", prompt, "--output-format", "stream-json"], ""
    else:  # Grok Build takes another model as a custom one; its unpacked runtime stays in its install folder, read-only
        (home / "config.toml").write_text(
            f'[cli]\nauto_update = false\n\n[models]\ndefault = "robot"\n\n[model.robot]\nmodel = "{model}"\nname = "{model}"\n'
            f'base_url = "{base}"\nenv_key = "RELAY_KEY"\napi_backend = "chat_completions"\ncontext_window = 500000\n\n'
            '[ui]\npermission_mode = "always-approve"\n')
        run, stdin = [str(clis / "grok/home/.grok/bin/grok"), "-p", prompt, "-m", "robot", "--always-approve",
                      "--output-format", "streaming-json", "--no-auto-update"], ""
    box = ["bwrap", "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp"]
    for path in ("/bin", "/sbin", "/lib", "/lib32", "/lib64"):  # links into /usr on most systems
        if os.path.islink(path):
            box += ["--symlink", os.readlink(path), path]
        elif os.path.isdir(path):
            box += ["--ro-bind", path, path]
    box += ["--ro-bind-try", "/run/systemd/resolve", "/run/systemd/resolve", "--ro-bind", str(clis), str(clis),
            "--bind", str(ws), str(ws), "--bind", str(home), str(home), "--chdir", str(ws), "--die-with-parent", "--new-session"]
    envs = {"PATH": f"{clis}/node/bin:/usr/bin:/bin", "HOME": str(clis / "grok/home" if agent == "grok" else home),
            "KIMI_CODE_HOME": str(home), "GROK_HOME": str(home), "RELAY_KEY": "local", "KIMI_TOKEN_COUNTING_STRATEGY": "estimated",
            "QWEN_CODE_SUPPRESS_YOLO_WARNING": "1", "GROK_DISABLE_AUTOUPDATER": "1", "LANG": "C.UTF-8", "TERM": "dumb"}
    return box + run, envs, stdin


def usage(agent, model, out):
    """Tokens, model calls and list-price cost from the CLI's own records, even if it was stopped
    before its final summary: Claude Code's per-message usage (its closing summary for output tokens
    and cost when there is one), Codex's session token counts."""
    u = {"input": 0, "cached": 0, "output": 0, "reasoning": 0, "cost": 0., "calls": 0, "tool_calls": 0}
    if agent in ("qwen", "kimi", "grok"):  # counted by the relay, one line per model call
        calls = [json.loads(line) for line in (out / "usage.jsonl").read_text().splitlines()] if (out / "usage.jsonl").exists() else []
        u.update(input=sum(c["input"] for c in calls), cached=sum(c["cached"] for c in calls), output=sum(c["output"] for c in calls),
                 calls=len(calls), call_errors=sum((c.get("status") or 500) >= 400 for c in calls))
        p = PRICES[SHORT.get(model, model)] if SHORT.get(model, model) in PRICES else None
        u["cost"] = None if p is None else ((u["input"] - u["cached"]) * p[0] + u["cached"] * p[1] + u["output"] * p[2]) / 1e6
        return u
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
        final = [ev for ev in events if ev.get("type") == "result"]
        # A message's usage is written when the message starts, so its output count holds only the first few
        # tokens. The CLI's closing summary has the whole count (thinking included); without one, the run was
        # stopped and the sum above is a floor.
        whole = ((final[-1].get("usage") or {}).get("output_tokens") if final else None)
        u["output"], u["output_from"] = (whole, "summary") if whole else (u["output"], "messages")
        p = PRICES.get(SHORT.get(model, model))  # Claude: a cache write costs 1.25 times the input price
        u["cost"] = p and ((u["input"] - u["cached"] - written) * p[0] + written * p[0] * 1.25 + u["cached"] * p[1] + u["output"] * p[2]) / 1e6
        if final and final[-1].get("total_cost_usd"):  # the CLI's own bill, at the model's list prices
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
    p = PRICES.get(SHORT.get(model, model))
    if p:
        u["cost"] = ((u["input"] - u["cached"]) * p[0] + u["cached"] * p[1] + u["output"] * p[2]) / 1e6
    return u


def episode(a, task_id, init_id):
    out = (Path(a.out) / f"t{task_id}_i{init_id}").resolve()  # the CLI runs inside the work folder
    if (out / "result.json").exists():
        return json.loads((out / "result.json").read_text())
    ws = out / "workspace"
    shutil.rmtree(ws, ignore_errors=True)
    ws.mkdir(parents=True)
    key, account = pick_key(f"{a.agent}{a.model}{task_id}{init_id}")
    ep = open_episode(a, {"suite": a.suite, "task": task_id, "init": init_id, **a.options})
    t0 = time.monotonic()
    robot = Watched(ep.robot, lambda: time.monotonic() - t0)
    relay = Relay(robot, ws, a.batch)
    (ws / "robot").write_text(CLIENT)
    (ws / "robot").chmod(0o755)
    hints = "\n".join(h for h in (getattr(ep, "hints", ""), a.hints) if h)
    prompt = PROMPT.format(task=ep.instruction, robot=robot.describe(), hints=hints, batch=a.batch)
    envs = dict(os.environ, AWS_BEARER_TOKEN_BEDROCK=key or "", AWS_REGION=a.region,
                PATH=os.environ.get("MINIRUA_CLI_PATH", f"{Path.home()}/.local/bin") + ":" + os.environ["PATH"])  # where claude and codex are
    run, stdin = command(a.agent, a.model, a.effort), prompt
    if a.agent == "claude":
        envs.update(CLAUDE_CONFIG_DIR=str(out / "claude_home"), CLAUDE_CODE_USE_BEDROCK="1", DISABLE_AUTOUPDATER="1")
    elif a.agent == "codex":
        envs["CODEX_HOME"] = str(out / "codex_home")
        (out / "codex_home").mkdir(exist_ok=True)
    else:
        run, envs, stdin = boxed(a.agent, a.model, out, ws, key, a.region, prompt)
    log = open(out / "events.jsonl", "w")
    proc = subprocess.Popen(run, cwd=ws, env=envs, stdin=subprocess.PIPE, stdout=log, stderr=open(out / "stderr.txt", "w"), text=True)
    proc.stdin.write(stdin)
    proc.stdin.close()
    exit_status, ended = None, None
    try:
        while exit_status is None:
            served = relay.serve_once()
            if relay.over:
                exit_status = "finished" if relay.finished else "ended"
                ended = time.monotonic()
            elif proc.poll() is not None:
                relay.serve_once()
                exit_status = "ended" if relay.over else f"agent_exited_{proc.returncode}"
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
            relay.serve_once()
            time.sleep(.1)
        if proc.poll() is None:  # still going: stop it so it bills nothing more
            proc.terminate()
            try:
                proc.wait(30)
            except subprocess.TimeoutExpired:
                proc.kill()
        log.close()
    wall = ended - t0
    final = ep.score()
    ep.close()
    u = usage(a.agent, a.model, out)
    result = {"harness": HARNESS[a.agent], "condition": getattr(ep, "condition", "") or a.env,
              "model": SHORT.get(a.model, a.model), "effort": a.effort, "env": a.env, "suite": a.suite,
              "task": task_id, "init": init_id, "language": getattr(ep, "words", ep.instruction), "goal": getattr(ep, "goal", None), "success": bool(final["success"]),
              "at_end": final.get("at_end"), "held_at": final.get("held_at"), "exit": exit_status, "wall": round(wall, 2),
              "ttfa": robot.first and round(robot.first, 2), "steps": final.get("steps"),
              "turns": u["calls"], "commands": robot.count, "calls": u["calls"], "tool_calls": u["tool_calls"],
              "input": u["input"], "cached": u["cached"], "output": u["output"], "reasoning": u["reasoning"],
              "cost": None if u["cost"] is None else round(u["cost"], 5), "cli_cost": u.get("cli_cost"), "account": account, "think_time": None, "act_time": None,
              "reported_cost": u.get("reported_cost", False), "call_errors": u.get("call_errors")}
    for key in ("case", "changes"):  # LIBERO-MAX
        if key in final:
            result[key] = final[key]
    (out / "requests.json").write_text(json.dumps(relay.requests, indent=1))
    (out / "result.json").write_text(json.dumps(result, indent=1))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--agent", choices=list(HARNESS), required=True)
    p.add_argument("--model", required=True, help="the Bedrock model ID, e.g. us.anthropic.claude-opus-5-5 or openai.gpt-6-astra")
    p.add_argument("--effort", default="xhigh")
    p.add_argument("--region", default="us-west-2", help="the AWS region the CLI calls Bedrock in; a model can be offered in one and not another")
    p.add_argument("--env", default="libero", help="bench/<env>.py")
    p.add_argument("--python", help="interpreter of the environment's own venv; default: this process")
    p.add_argument("--set", help="a named episode list from bench/sets/episodes.json")
    p.add_argument("--suite", default="libero_10")
    p.add_argument("--tasks", default="0-9")
    p.add_argument("--inits", default="0")
    p.add_argument("--out", required=True)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--seconds", type=float, default=900)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--hints", default="")
    p.add_argument("options", nargs="*", help="key=value for the environment's make(); values are JSON")
    a = p.parse_args()
    if a.set:
        chosen = json.loads((ROOT / "bench/sets/episodes.json").read_text())[a.set]
        a.suite, a.tasks, a.inits = chosen["suite"], chosen["tasks"], chosen["inits"]
    a.hints = Path(a.hints[1:]).read_text() if a.hints.startswith("@") else a.hints
    a.options = dict(option(o) for o in a.options)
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
