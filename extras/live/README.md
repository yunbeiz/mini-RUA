# MiniRUA Live

A minimal, interruptible robot-use agent. One model. One loop. Change your mind anytime.

[中文设计说明](minirua-live.md) · [PRO, Plus and MAX results](docs/robustness.md) · [LIBERO-10 results](docs/libero10.md) · [Sample terminal run](example.txt) · [Offline browser demo](minirua-live.html) (download and open locally)

A small Python harness for letting a general-purpose model drive a simulated robot. The model sends short paths of bounded absolute targets as JSON; a local loop owns the robot and follows them one control step at a time. Two loops share the same robot adapter, model client and action format:

- **[chat.py](chat.py)**, under 50 lines, is the simple default. One conversation, one action per turn, the whole history kept. The history only grows, so each request repeats the last one as its prefix and the provider serves it from its prompt cache. This is mini-swe-agent's design applied to a robot.
- **[live.py](live.py)** is the interruptible loop. It keeps following the last valid path while the next call runs. A new instruction revokes the path at once, and replies made for an earlier goal lose the right to move the robot.

[loop.py](loop.py) is a stateless turn-based loop (think, then move, with a short memory), kept for debugging and comparison.

## Results

40 LIBERO-10 episodes per row at `xhigh` reasoning effort through Amazon Bedrock: the standard suite and three harder sets of 10 each. LIBERO-PRO swaps object positions. LIBERO-Plus perturbs layout, robot start, wording, camera, light, texture or sensor noise. LIBERO-MAX moves the target or receptacle, or drops an obstacle or distractors, while the arm approaches. Claude Code and Codex drive the same robot through a two-command CLI. Details and per-task tables: [docs/robustness.md](docs/robustness.md).

| Model | Harness | LIBERO-10 | PRO | Plus | MAX | All 40 | $ per episode | $ per success | Time to success s |
|---|---|---|---|---|---|---|---|---|---|
| Opus 5.5 | Claude Code | 9/10 | 8/10 | 6/10 | 7/10 | 30/40 | 0.75 | 0.99 | 175 |
| Opus 5.5 | **chat** | 8/10 | 6/10 | 6/10 | 9/10 | 29/40 | 0.63 | 0.87 | 196 |
| Opus 5.5 | sync | 7/10 | 6/10 | 4/10 | 9/10 | 26/40 | 0.63 | 0.97 | 140 |
| Opus 5.5 | live | 8/10 | 7/10 | 5/10 | 7/10 | 27/40 | 0.66 | 0.97 | 159 |
| GPT-6 Astra | Codex | 8/10 | 6/10 | 7/10 | 8/10 | 29/40 | 0.71 | 0.97 | 68 |
| GPT-6 Astra | **chat** | 8/10 | 7/10 | 6/10 | 8/10 | 29/40 | 0.28 | 0.39 | 67 |
| GPT-6 Astra | sync | 7/10 | 8/10 | 5/10 | 7/10 | 27/40 | 0.42 | 0.62 | 74 |
| GPT-6 Astra | live | 6/10 | 6/10 | 5/10 | 8/10 | 25/40 | 0.51 | 0.82 | 78 |

In short:

- **GPT-6 Astra:** chat solved as many episodes as Codex (29 of 40) at 40% of the cost and the same speed.
- **Opus 5.5:** chat came within one episode of Claude Code (29 against 30 of 40) at 84% of the cost. It was not faster: at `xhigh`, Opus sometimes thinks for minutes over a single step.
- **Other loops:** the stateless sync loop and live trailed chat by 2–4 episodes per model. Asking for a written THOUGHT before each action, as mini-swe-agent does, lifted Astra to 33 of 40 at $0.51 per episode, and did not help Opus ([details](docs/robustness.md#a-variant-a-short-thought-before-each-action)).
- **Spread:** ten episodes per set leave ±25-point intervals, and every harness failed mostly on the same drawer, microwave and two-moka-pot tasks. The cost differences are large and consistent; the success differences are not.

Why the stateless loops cost more: each call has to plan the whole task again from a snapshot. With full history the model makes one small, incremental decision per turn. On LIBERO-10 the median call wrote 380 output tokens with chat against 760 with sync (Astra), and 1,070 against 1,690 (Opus). Codex, also with full history, wrote 200.

### Changing the goal mid-motion

Live is the only harness that stops the old motion the moment the instruction changes. Goal changed four seconds into the motion, LIBERO-10, low effort, 5 episodes per row:

| Model | Harness | Old-goal steps after the change | Seconds to first new-goal step |
|---|---|---|---|
| Opus 5.5 | live | 0 | 6.1 |
| Opus 5.5 | sync / mini-swe-agent | 61 / 96 | 12.2 / 16.9 |
| GPT-6.1 Sol | live | 0 | 2.2 |
| GPT-6.1 Sol | sync / mini-swe-agent | 46 / 38 | 5.5 / 4.8 |

On a task that does not change, live only pays off when a model call takes about as long as a path does. At low effort (Opus calls of 5–6 s), live finished jointly solved LIBERO-10 episodes 11–35% faster than sync. At `xhigh`, calls take 7–45 s while a path takes 2–5 s. The arm then waits for the model either way, and the extra look-ahead calls only add cost. A live loop that beats turn-taking on static tasks needs a model that answers within a path's duration, such as a small fine-tuned policy model. Low-effort results on 600 episodes, the redirect protocol and the live design history: [docs/libero10.md](docs/libero10.md).

## Start offline

Run from this directory with Python 3.10 or newer. No installation, credentials or network needed.

```sh
python3 live_demo.py
python3 live_demo.py --interactive --robot rail
python3 -m unittest -v
```

In interactive mode, enter one line at a time. Try `red`, then `blue` before the carriage arrives. Try `swap` while moving. Finish with `stop` and `quit`. The default two-axis table and the one-axis rail are small numeric fixtures. Their offline model reads the target from state and sleeps. Automatic mode deliberately makes a red reply arrive late. The HTML sketch uses its own JavaScript simulation and timing.

| Input | What changes |
|---|---|
| `red`, `blue`, `红`, `蓝` | Replace the current goal, call the local hold hook and plan again. |
| `swap`, `交换` | Swap marker positions without changing the instruction. A later snapshot carries the change. |
| `stop`, `停` | Revoke motion locally without asking a model. |
| `quit`, `退出` | Close the controller. An in-flight SDK call may delay process exit. |

## Read the loops

[chat.run](chat.py) needs a model with a `chat(messages, system) -> str` method, where a message holds text and `(label, png_bytes)` images. [models.Bedrock](models.py) is one; set `cache=True` on Claude models so the history is marked for prompt caching (OpenAI models cache it automatically).

```python
from chat import run
from libero_live import make
from models import Bedrock, BEDROCK

env, task, robot = make("libero_10", 4, 0)
model = Bedrock(BEDROCK["opus-5.5"], effort="xhigh", max_tokens=32000, timeout=600, cache=True)
print(run(task.language, model, robot, seconds=900))  # model_finished, environment_ended, turn_limit or time_limit
```

Each turn sends the newest state and camera images after the earlier turns, unchanged. The model answers with one action (below); the robot follows it to the end, and the next message reports the result: done, stalled at a target, or rejected with the reason.

[Live](live.py) owns the robot on one thread. Model calls run in a two-worker pool. The caller delivers pending commands **before** each tick. Only complete, validated JSON can set a path.

```python
from time import sleep
from live import Live
from live_demo import Rail, scripted

agent = Live(Rail(), scripted)
try:
    for frame in range(64):
        if frame == 0:
            agent.steer("red")
        if frame == 18:
            agent.steer("blue")
        if frame == 51:
            agent.steer()
        agent.tick()
        sleep(0.05)
finally:
    agent.close()
```

A model is any callable `model(prompt, [(label, png_bytes), ...]) -> str`. It answers with one JSON object:

| Reply | Meaning |
|---|---|
| `{"path":[T, ...]}` | Replace the current path with 1–5 absolute targets visited in order. `{"move":T}` is a one-target path. |
| `{"next":[T, ...]}` | Keep the current path and run these right after it. With nothing moving they start at once. |
| `{"keep":true}` | Change nothing (renews the lease). |
| `{"finish":true}` | Declare the task done. Whether it succeeded is the simulator's call. |
| `"note":"..."` | Optional, with any of the above: a short memory shown on the next request. |

In chat, `next` and `keep` act as `path` and as a pass. The sync and live loops send a fresh prompt each time and show the model its last few replies and what came of each (done, stalled, replaced). Live asks again when the robot is idle, when a path stalls, and once per path when the time left is about one model latency, so that a queued `next` can start without a stop.

| Robot adapter | Contract |
|---|---|
| `axes`, `description` | Unique, ordered names and a plain-language description of each target, coordinate frame, units and sign. |
| `observe()` | Return JSON-compatible state and a mapping of camera labels to immutable PNG bytes. Keep each tick short. |
| `step(target)` | Advance one bounded simulator tick toward an absolute target. Return a Python bool for episode termination. |
| `hold()` | Revoke outstanding motion. |
| optional `limits` | Per-axis `(low, high)`; the default is [−1, 1]. |
| optional `reached(target)` | True once a target is done, so a path can move on. Without it a target is followed until replaced. |
| optional `eta(targets)`, `same(a, b)` | Seconds left, for timing the look-ahead request; and whether two targets mean the same motion, so a reply planned from an older snapshot does not repeat targets reached since. |

The lease (how long a path stays valid without a fresh reply), the observation age limit and the request budget are constructor arguments. At most one request for the current goal is outstanding; a second slot lets a redirect bypass a slow request. Delayed replies are discarded by generation. Calls already running can still cost money. A blocked adapter also blocks steering.

## LIBERO

[libero_live.py](libero_live.py) adapts a LIBERO Franka Panda to this contract. A target is an absolute gripper pose `x, y, z, yaw, grip` in metres and radians, gripper pointing down. A setpoint slides toward the target at 0.25 m/s and the stock OSC controller chases it, so `hold()` simply pulls the setpoint back to the gripper. The model sees two 224 px cameras (`front`, `wrist`) and simulator ground truth: each object's world bounding box and yaw, articulated joints with their ranges, and the named goal regions. There is no perception model; replacing that ground truth with detection is the obvious next step.

Two details matter for vision models. MuJoCo returns image rows bottom-up, and the common `img[::-1, ::-1]` fix also mirrors left and right; this adapter flips rows only, so "left plate" in a LIBERO instruction is on the left of the front image. And LIBERO's init-state files need `torch.load(..., weights_only=False)` on PyTorch ≥ 2.6.

```sh
python libero_live.py --task 4          # print what the model would see; no model call
```

## Try a provider

[models.py](models.py) calls the OpenAI Responses API or the Anthropic Messages API directly, or Amazon Bedrock with a bearer key (Converse for Claude, the Responses route for OpenAI models). The Bedrock client logs latency, tokens and list-price cost for every call. Install the chosen SDK, set its API key, and pick a model ID available to your account.

```sh
python3 live_demo.py --interactive --model "openai/$GPT_MODEL"
python3 live_demo.py --interactive --model "anthropic/$CLAUDE_MODEL"
AWS_BEARER_TOKEN_BEDROCK=... python3 live_demo.py --interactive --model bedrock/opus-5.5
```

Requests can transmit instructions, state and camera images to the selected provider.

## Run the benchmark

[bench/run.py](bench/run.py) runs LIBERO episodes with one harness and one Bedrock model and writes a folder per episode (`result.json`, every call in `calls.jsonl`, and the turns or trajectory). All harnesses share the adapter, model client, robot description, action format, step budget and 20 Hz real-time pacing.

```sh
python bench/run.py --harness chat    --model gpt-6-astra --effort xhigh --max-tokens 32000 --timeout 600 \
                    --seconds 900 --tasks 0-9 --inits 0 --out runs/astra-chat
python bench/run.py --harness live    --model opus-5.5    --tasks 0-9 --inits 0-4 --out runs/opus-live
python bench/run.py --harness sync    --model gpt-6.1-sol --tasks 0-9 --inits 0-4 --out runs/gpt-sync
python bench/run.py --harness miniswe --model gpt-6.1-sol --tasks 0-9 --inits 0-4 --out runs/gpt-miniswe
python bench/redirect.py --harness live --model gpt-6.1-sol --inits 0-4 --out runs/redirect
python bench/summarize.py runs/*
```

[bench/cli_agent.py](bench/cli_agent.py) runs Claude Code or Codex as the harness: the agent drives the arm through `./robot look` and `./robot do '<json>'` in an empty folder, with the same state, images, action format and tracker.

```sh
python bench/cli_agent.py --agent claude --model us.anthropic.claude-opus-5-5 --effort xhigh --tasks 0-9 --inits 0 --out runs/cc
python bench/cli_agent.py --agent codex  --model openai.gpt-6-astra          --effort xhigh --tasks 0-9 --inits 0 --out runs/codex
```

Set `MINIRUA_KEYS` to a file of `<id> <key>` lines to spread episodes over several Bedrock keys.

Both runners take LIBERO forks through the environment. `LIBERO_SOURCE_ROOT` puts a fork with LIBERO's API first on the import path (pair it with the fork's `LIBERO_CONFIG_PATH`), and the instruction is then read from the task's BDDL. For LIBERO-MAX, set `LIBERO_MAX_CASES` to a JSON list of cases and put LIBERO-MAX's `src` on `PYTHONPATH`: the case whose `task_index` matches `--tasks` adds its change, applied by LIBERO-MAX's own runtime. The exact sets used for [docs/robustness.md](docs/robustness.md) are listed there.

```sh
LIBERO_SOURCE_ROOT=~/LIBERO-PRO LIBERO_CONFIG_PATH=~/.libero_pro \
  python bench/run.py --harness chat --model opus-5.5 --suite libero_10_swap --tasks 0-9 --inits 0 --out runs/pro
```

`miniswe` is [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) 3.1's `DefaultAgent`, unmodified ([bench/miniswe_robot.py](bench/miniswe_robot.py)): only its model class (Bedrock) and environment (the same JSON paths, followed by the same tracker) are swapped, with its text-based prompts and full linear history, earlier images included.

## Keep the synchronous baseline

[loop.py](loop.py) runs one decision per turn, follows the returned path, and saves the input, reply and outcome. Use a new output directory each time.

```sh
python3 demo.py --out run-1
python3 demo.py --rethink run-1/twin/001
```

The second command re-queries one saved turn without controlling a robot. Review traces before sharing or sending them to a provider.

## Project status

Research prototype. Tests cover the chat loop (history, images, rejected replies, limits), the scheduler (late replies, redirects, leases, paths, queued look-ahead, stale restatements, stalls, finishing only after the running path), the decoder, the Bedrock payloads, the prompt-cache markers and the LIBERO tracker math. The LIBERO numbers come from one seed per init state in simulation with ground-truth object state. The loop gives no hardware safety guarantees and no hard real-time deadlines; `hold()` is a software interface, not an emergency stop. License pending.
