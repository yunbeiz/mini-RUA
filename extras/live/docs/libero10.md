# MiniRUA Live on LIBERO-10

Run on 2026-12-20/21. 600 benchmark episodes and 30 redirect episodes, every number below produced by `bench/summarize.py` from [results/](../../../results/) and recomputed independently from the per-episode CSV.

## Setup

| | |
|---|---|
| Tasks | LIBERO-10 (`libero_10`), all 10 tasks × init states 0–4 = 50 episodes per configuration, one seed |
| Robot | Franka Panda, absolute gripper targets (`x, y, z, yaw, grip`), setpoint at 0.25 m/s, 20 Hz, paced in real time |
| Model input | Task, robot description, two 224 px cameras (front, wrist), simulator ground truth: object boxes and yaw, joint values, goal regions |
| Budgets | 1000 control steps (50 s of motion), 60 model calls, 300 s wall clock per episode |
| Models | Bedrock `us.anthropic.claude-opus-5-5` with `output_config.effort=low`; `us.openai.gpt-6.1-sol` with `reasoning.effort=low`; at most 4096 output tokens |
| Prices | List prices per million tokens: Opus 5.5 $4 in / $0.20 cached / $20 out; GPT-6.1 Sol $2 / $0.10 / $10 |
| Hardware | One AWS host, MuJoCo EGL rendering on one A100; 12–40 episodes in parallel, all harnesses of a run side by side |

Harnesses share the adapter, model client, robot description, action format, step budget and pacing.

- **sync** – [loop.py](../loop.py): ask, follow the returned path, ask again. The arm waits during every call.
- **live** – [live.py](../live.py): keep following the last valid path while the next call runs; a queued `next` path starts without a stop.
- **mini-swe-agent** – v3.1 `DefaultAgent`, unmodified ([bench/miniswe_robot.py](../bench/miniswe_robot.py)): its text-based prompts (THOUGHT plus one fenced action) and full linear history, earlier images included. Only the model class (Bedrock) and the environment (the same JSON paths and tracker) are swapped.

**Versions.** The harness was changed twice after looking at results on this same benchmark, so v2 and v3 are not held-out numbers.

- **v1**: sync and live saw only the current state, their note and the last outcome.
- **v2**: both also see their last 4 replies and what came of each (done, stalled, replaced). In v1, stateless prompts repeated the same failing grasp up to six times.
- **v3**: live only. It asks for the next path only once the path's last grasp or release is visible. In v2, models mostly answered early look-ahead requests with `keep` or a fresh `path`; GPT queued `next` in 31 of 569 replies.

The code in this repository is sync v2 and live v3. mini-swe-agent was run once (v1); nothing about it changed.

## Success, time and cost

| Model | Harness | Success | 95% CI | Time to success s | Calls | Input tokens | $ per episode | $ per success |
|---|---|---|---|---|---|---|---|---|
| GPT-6.1 Sol | mini-swe-agent | 66% | 52–78% | 39.3 | 7.8 | 31,727 | 0.027 | 0.040 |
| GPT-6.1 Sol | sync v1 | 42% | 29–56% | 36.7 | 9.0 | 10,368 | 0.037 | 0.089 |
| GPT-6.1 Sol | **sync v2** | **68%** | 54–79% | 35.0 | 6.8 | 10,313 | 0.032 | 0.047 |
| GPT-6.1 Sol | live v1 | 42% | 29–56% | 33.5 | 14.9 | 17,993 | 0.055 | 0.131 |
| GPT-6.1 Sol | live v2 | 48% | 35–61% | 33.1 | 13.4 | 22,708 | 0.063 | 0.132 |
| GPT-6.1 Sol | **live v3** | **60%** | 46–72% | 32.9 | 9.4 | 15,146 | 0.044 | 0.073 |
| Opus 5.5 | mini-swe-agent | 68% | 54–79% | 56.1 | 8.2 | 49,925 | 0.280 | 0.411 |
| Opus 5.5 | sync v1 | 56% | 42–69% | 42.3 | 7.5 | 11,233 | 0.121 | 0.217 |
| Opus 5.5 | **sync v2** | **66%** | 52–78% | 47.2 | 6.4 | 13,634 | 0.120 | 0.181 |
| Opus 5.5 | live v1 | 30% | 19–44% | 34.2 | 13.2 | 21,371 | 0.210 | 0.701 |
| Opus 5.5 | live v2 | 60% | 46–72% | 32.4 | 10.0 | 23,995 | 0.182 | 0.303 |
| Opus 5.5 | **live v3** | **62%** | 48–74% | 40.9 | 8.3 | 19,232 | 0.153 | 0.247 |

Time to success averages successful episodes only, so it compares different episode sets. The paired comparison below does not.

## Speed on episodes both harnesses solved

Median of the per-episode ratio of time to success, same model, task and init state.

| Model | Pair | Episodes | Median ratio | Mean time A s | Mean time B s |
|---|---|---|---|---|---|
| GPT-6.1 Sol | live v3 / sync v2 | 28 | 0.97× | 31.4 | 32.0 |
| GPT-6.1 Sol | mini-swe-agent / sync v2 | 30 | 1.06× | 36.6 | 34.9 |
| GPT-6.1 Sol | mini-swe-agent / live v3 | 26 | 1.09× | 32.6 | 32.1 |
| Opus 5.5 | live v2 / sync v2 | 28 | 0.65× | 29.7 | 44.1 |
| Opus 5.5 | live v3 / sync v2 | 28 | 0.89× | 36.8 | 43.4 |
| Opus 5.5 | mini-swe-agent / sync v2 | 30 | 1.33× | 54.7 | 45.5 |
| Opus 5.5 | mini-swe-agent / live v3 | 27 | 1.55× | 55.9 | 37.1 |

All pairs, including v1, are in [results/summary.md](../../../results/summary.md).

## Changing the goal mid-motion

[bench/redirect.py](../bench/redirect.py). The scene and success check are LIBERO-10 task 1 ("put both the cream cheese box and the butter in the basket"). Each episode starts with task 0's instruction (alphabet soup and tomato sauce, same scene). Four seconds after the arm first moves, the instruction changes to task 1's. Init states 0–4, v1 harness code (no reply memory).

| Model | Harness | Old-goal steps after the change: mean (range) | Seconds to first new-goal step | New goal solved |
|---|---|---|---|---|
| GPT-6.1 Sol | **live** | **0 (0–0)** | **2.15** | 4/5 |
| GPT-6.1 Sol | sync | 45.8 (23–80) | 5.46 | 5/5 |
| GPT-6.1 Sol | mini-swe-agent | 38.4 (1–116) | 4.80 | 4/5 |
| Opus 5.5 | **live** | **0 (0–0)** | **6.13** | 3/5 |
| Opus 5.5 | sync | 61.2 (15–88) | 12.21 | 4/5 |
| Opus 5.5 | mini-swe-agent | 95.8 (32–125) | 16.91 | 4/5 |

The command arrives at the same instant for every harness. Live revokes the path before its next tick. A turn-based harness reads the new instruction only at its next turn, so the rest of the old path still runs: 20 steps is one second of motion.

## Per task

| Task | GPT mini-swe | GPT sync v2 | GPT live v3 | Opus mini-swe | Opus sync v2 | Opus live v3 |
|---|---|---|---|---|---|---|
| 0 soup + tomato sauce → basket | 3/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| 1 cream cheese + butter → basket | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 3/5 |
| 2 stove on, moka pot on it | 5/5 | 5/5 | 4/5 | 3/5 | 3/5 | 3/5 |
| 3 bowl into bottom drawer, close it | 1/5 | 0/5 | 0/5 | 0/5 | 0/5 | 1/5 |
| 4 two mugs onto left/right plates | 5/5 | 3/5 | 1/5 | 5/5 | 5/5 | 4/5 |
| 5 book into caddy's back compartment | 5/5 | 5/5 | 4/5 | 5/5 | 5/5 | 4/5 |
| 6 mug on plate, pudding right of it | 4/5 | 5/5 | 5/5 | 4/5 | 5/5 | 5/5 |
| 7 soup + cream cheese → basket | 5/5 | 5/5 | 5/5 | 4/5 | 5/5 | 5/5 |
| 8 both moka pots onto stove | 0/5 | 1/5 | 1/5 | 3/5 | 0/5 | 1/5 |
| 9 mug into microwave, close it | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 |

## Pilot at xhigh effort, with Claude Code and Codex as baselines

Run on 2026-12-21: LIBERO-10, all 10 tasks at init state 0, every model at `xhigh` reasoning effort, 900 s and 1000 steps per episode. [bench/cli_agent.py](../bench/cli_agent.py) runs Claude Code 2.1.303 and Codex 0.179.0 headless, each with a fresh config. They drive the arm through a `./robot look` / `./robot do '<json>'` command: the same state, images, action format and tracker as the other harnesses. Their costs come from the CLIs' own records: Claude Code's reported total, Codex's session token counts at list price. Opus sync and live were re-run with a 600 s call timeout, a 300 s lease and a 600 s observation age, after the first try showed that xhigh calls run past the low-effort limits (the median call took 18–25 s, the longest 5.6 min). Full table: [results/xhigh_pilot_summary.md](../../../results/xhigh_pilot_summary.md).

| Model | Harness | Success (of 10) | Time to success s | First move s | $ per episode |
|---|---|---|---|---|---|
| Opus 5.5 | Claude Code | 9 | 170.6 | 28.3 | 0.62 |
| Opus 5.5 | chat | 8 | 201.6 | 26.3 | 0.52 |
| Opus 5.5 | sync | 7 | 120.4 | 44.9 | 0.49 |
| Opus 5.5 | live (before the finish fix) | 6 | 124.3 | 33.3 | 0.74 |
| Opus 5.5 | live (after) | 8 | 151.5 | 33.4 | 0.65 |
| GPT-6 Astra | Codex | 8 | 51.3 | 9.8 | 0.61 |
| GPT-6 Astra | chat | 8 | 49.4 | 6.0 | 0.26 |
| GPT-6 Astra | sync | 7 | 59.6 | 8.2 | 0.39 |
| GPT-6 Astra | live (before the finish fix) | 5 | 71.7 | 8.5 | 0.56 |
| GPT-6 Astra | live (after) | 6 | 64.5 | 7.4 | 0.47 |

Ten episodes per row: the confidence intervals span about 50 points, so this pilot ranks nothing. The same harnesses on 30 harder episodes are in [robustness.md](robustness.md). What the pilot showed:

- On these same 10 episodes, Opus with our stateless loops scored the same at low effort (sync v2 7/10, live v3 6/10) as at xhigh (7/10, 6/10), at about a quarter of the cost and less than half the time to success. mini-swe-agent with Opus at low effort got 8/10.
- The agent CLIs are strong baselines at xhigh: Claude Code solved the microwave and two-moka-pot tasks that no harness solved at low effort.

### Why the stateless loops lost to the CLIs

Each sync or live call sends a fresh prompt: task, newest state, the last four replies with their outcomes. The model has to plan the rest of the task again on every call, and at xhigh it does so at length. The median call wrote 761 output tokens (Astra) and 1,693 (Opus); the longest Opus calls hit the 32,000-token cap after 4–5 minutes. Claude Code and Codex keep the whole conversation, so each call only decides the next small step: Codex's median call wrote 196 output tokens.

[chat.py](../chat.py) does the same in under 50 lines: one conversation, one action per turn, the history kept and prompt-cached (over all 40 episodes, 83% of Astra's and 75% of Opus's input tokens came from the cache). Its median call wrote 377 tokens (Astra) and 1,068 (Opus), and it matched Codex's success at 43% of the cost. Opus still had runaway calls on the microwave and drawer tasks (one call of 24,117 tokens), so it saved less against Claude Code.

### Why live trailed sync, and the fix

Two causes, one a bug:

1. **Finishing too early.** Live asks for the next step while the arm is still moving. When the reply was `{"finish":true}`, live revoked the running path at once. On task 4 both models queued "release the mug and lift", then answered `finish` from a snapshot taken before the release; live cut the release short and the episode ended unsolved. Sync never has this problem, because it asks only after a path ends. Live now lets the running path and its queue end before it finishes. If the path stalls instead, the finish is dropped and the model is asked again ([live.py](../live.py), two new tests). On the same 10 episodes this took Opus from 6 to 8 and Astra from 5 to 6.
2. **No latency to hide at xhigh.** Live's advantage is that the arm keeps moving while the model thinks. At xhigh a call takes 7–45 s and a path 2–5 s, so the path is long finished when the reply arrives either way. The arm moved 7–9% of the time with Opus under both loops. The look-ahead calls then only add cost. At low effort (Opus calls of 5–6 s), live was 11–35% faster than sync on jointly solved episodes.

So live pays off for redirection, where it is categorical, and for static tasks only with a model that answers within a path's duration. Systems built that way, such as PyRUA-Duplex, pair streaming execution with a fine-tuned model whose first action arrives in under a second; a harness alone cannot provide that.

## What this shows

1. **A short memory matters more than a long one.** Four recent replies with their outcomes lifted sync from 42% to 68% (GPT) and from 56% to 66% (Opus), level with mini-swe-agent's full history, at a constant prompt size. For Opus, whose Bedrock calls were not prompt-cached, that is 2.3× cheaper per episode ($0.120 against $0.280). OpenAI caches the growing prefix automatically, which makes mini-swe-agent slightly cheaper with GPT ($0.027 against $0.032).
2. **Live pays off when calls are slow.** With Opus (about 5–6 s per call), live finished jointly solved episodes 11–35% faster than sync and 1.5–1.9× faster than mini-swe-agent. With GPT (about 2 s per call), all three were within 10%: there is little latency to hide.
3. **Thinking ahead needs evidence.** Models rarely queue a next path before they can see whether a grasp worked. Asking right after the grasp (v3) raised live's success, but hid less latency than asking early (v2) did with Opus. The look-ahead timing is a real trade-off, not a solved problem.
4. **Redirection is where live is categorical.** It never executed a single step for the old goal after the change (10 of 10 episodes), and reacted within one model latency. The turn-based harnesses executed 38–96 old-goal steps on average (2–5 s of motion, up to 6 s) and reacted 2–3× later.
5. **Some LIBERO-10 tasks are out of reach for this action space.** Drawers, the microwave door and the second moka pot (tasks 3, 8, 9) need pulling, pushing at an angle or orientation control beyond yaw. No harness does well there.

## Caveats

- Ground-truth object state, no perception model. Results say how well each harness uses a model, not how well a full robot-use agent sees.
- v2 and v3 were designed after looking at v1 and v2 on the same 50 episodes. A held-out suite (LIBERO-90 or LIBERO-Goal) would make the comparison clean.
- One seed per init state; confidence intervals are about ±14 points, so success differences below about 15 points are not significant.
- The simulator pauses while no step is commanded. Thinking time is wall clock, as on a real robot, but physics does not run during it.
- Bedrock latency varied with load. All harnesses of a run ran side by side, so they saw the same conditions.
- Four episodes crashed before starting (EGL framebuffer allocation with about 40 concurrent renderers) and were re-run with the same code.

## Reproduce

```sh
python bench/run.py --harness sync --model gpt-6.1-sol --tasks 0-9 --inits 0-4 --workers 4 --out runs/v2/gpt-6.1-sol-sync
python bench/run.py --harness live --model opus-5.5    --tasks 0-9 --inits 0-4 --workers 4 --out runs/v3/opus-5.5-live
python bench/redirect.py --harness live --model opus-5.5 --inits 0-4 --out runs/redirect
python bench/summarize.py v2=runs/v2 v3=runs/v3
```

Needs a LIBERO install (robosuite 1.4.0, MuJoCo 3.3.0 were used), `requests`, SciPy, Pillow, `mini-swe-agent==3.1.0` for the baseline, and `AWS_BEARER_TOKEN_BEDROCK` (or `~/.claude/settings.json` with that key). Full traces (every prompt, reply, image and trajectory) are kept outside the repository.
