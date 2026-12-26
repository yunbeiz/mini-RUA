# Harder and perturbed LIBERO-10 episodes: LIBERO-PRO, LIBERO-Plus, LIBERO-MAX

Run on 2026-12-21. 400 episodes: four sets of 10 LIBERO-10 episodes, ten harnesses each (Claude Code, Codex, and chat, sync, live and a chat variant with Opus 5.5 and with GPT-6 Astra), every model at `xhigh` reasoning effort. Per-episode data: [results/robustness_episodes.csv](../../../results/robustness_episodes.csv). The per-set tables come from `bench/summarize.py` on the episode folders; the others are tallies of the CSV.

## The four sets

| Set | Episodes | What changes |
|---|---|---|
| LIBERO-10 | tasks 0–9, init state 0 | Nothing: the standard suite, the same episodes as the [xhigh pilot](libero10.md#pilot-at-xhigh-effort-with-claude-code-and-codex-as-baselines). |
| [LIBERO-PRO](https://github.com/Zxy-MLlab/LIBERO-PRO) | `libero_10_swap` tasks 0–9, init state 0 | Objects trade places. This is the position perturbation under which π0.5 falls from 0.93 to 0.08 on LIBERO-10. |
| [LIBERO-Plus](https://arxiv.org/abs/2510.13626) | 10 tasks of difficulty 4–5 | Two each of object layout, robot initial state and paraphrased instruction, one each of camera view, lighting, table texture and sensor noise. 10 of the 14 hard LIBERO-10 picks of an earlier project's `libero_plus112` set. |
| [LIBERO-MAX](https://liberomax.github.io/) Lite | 10 Dynamic cases sourced from LIBERO-Plus | One change while the arm works, fired by LIBERO-MAX's own runtime when the gripper first comes within 18 cm of the trigger object: the target moves (3), the receptacle moves (2), an obstacle appears (3), distractors appear (2). Highest substrate difficulty within each event. |

LIBERO-MAX cases come in pairs; only the Dynamic arm was run. Its change fired in 99 of 100 episodes; in the other (Opus, THOUGHT variant, task 1434) the gripper never came within 18 cm of the trigger object before time ran out. Objects that LIBERO-MAX parks off-world until they appear are left out of the state.

All harnesses read the same simulator ground truth (object boxes, joints, goal regions) besides the two camera images. So camera, lighting, texture and noise perturbations reach the model only through the images, and the sets test planning and recovery more than perception. A geometric change (swap, layout, a moved target, a new obstacle) does show up in the state.

## Results

| Model | Harness | LIBERO-10 | PRO | Plus | MAX | All 40 | $ per episode | $ per success | Time to success s |
|---|---|---|---|---|---|---|---|---|---|
| Opus 5.5 | Claude Code | 9/10 | 8/10 | 6/10 | 7/10 | 30/40 | 0.75 | 0.99 | 175 |
| Opus 5.5 | **chat** | 8/10 | 6/10 | 6/10 | 9/10 | 29/40 | 0.63 | 0.87 | 196 |
| Opus 5.5 | sync | 7/10 | 6/10 | 4/10 | 9/10 | 26/40 | 0.63 | 0.97 | 140 |
| Opus 5.5 | live | 8/10 | 7/10 | 5/10 | 7/10 | 27/40 | 0.66 | 0.97 | 159 |
| Opus 5.5 | chat, THOUGHT first | 8/10 | 6/10 | 5/10 | 8/10 | 27/40 | 0.67 | 1.00 | 189 |
| GPT-6 Astra | Codex | 8/10 | 6/10 | 7/10 | 8/10 | 29/40 | 0.71 | 0.97 | 68 |
| GPT-6 Astra | **chat** | 8/10 | 7/10 | 6/10 | 8/10 | 29/40 | 0.28 | 0.39 | 67 |
| GPT-6 Astra | sync | 7/10 | 8/10 | 5/10 | 7/10 | 27/40 | 0.42 | 0.62 | 74 |
| GPT-6 Astra | live | 6/10 | 6/10 | 5/10 | 8/10 | 25/40 | 0.51 | 0.82 | 78 |
| GPT-6 Astra | chat, THOUGHT first | 10/10 | 7/10 | 8/10 | 8/10 | 33/40 | 0.51 | 0.62 | 109 |

Time to success is the mean wall time of successful episodes. Ten episodes per cell: a 95% interval spans about ±25 points, so a cell says little on its own and the 40-episode column only a little more. Paired episode by episode, Astra's chat and Codex each solved 4 episodes the other did not, and Opus's chat and Claude Code differed on 7 (3 against 4).

## Per set

**LIBERO-10**

| Model | Harness | Success | Time to success s | First move s | Calls | Output tokens | $ per episode |
|---|---|---|---|---|---|---|---|
| Opus 5.5 | Claude Code | 90% | 170.6 | 28.3 | 21.3 | – | 0.621 |
| Opus 5.5 | chat | 80% | 201.6 | 26.3 | 9.2 | 22,631 | 0.519 |
| Opus 5.5 | sync | 70% | 120.4 | 44.9 | 5.4 | 22,061 | 0.487 |
| Opus 5.5 | live | 80% | 151.5 | 33.4 | 7.3 | 29,315 | 0.654 |
| GPT-6 Astra | Codex | 80% | 51.3 | 9.8 | 12.0 | 4,071 | 0.614 |
| GPT-6 Astra | chat | 80% | 49.4 | 6.0 | 8.3 | 3,498 | 0.260 |
| GPT-6 Astra | sync | 70% | 59.6 | 8.2 | 6.8 | 5,778 | 0.393 |
| GPT-6 Astra | live | 60% | 64.5 | 7.4 | 8.6 | 6,544 | 0.469 |

**LIBERO-PRO**

| Model | Harness | Success | Time to success s | First move s | Calls | Output tokens | $ per episode |
|---|---|---|---|---|---|---|---|
| Opus 5.5 | Claude Code | 80% | 172.6 | 25.8 | 22.8 | – | 0.718 |
| Opus 5.5 | chat | 60% | 106.7 | 112.3 | 10.1 | 24,866 | 0.572 |
| Opus 5.5 | sync | 60% | 123.4 | 25.2 | 5.9 | 27,380 | 0.600 |
| Opus 5.5 | live | 70% | 106.1 | 27.7 | 6.9 | 26,581 | 0.596 |
| GPT-6 Astra | Codex | 60% | 52.8 | 9.2 | 14.1 | 4,386 | 0.690 |
| GPT-6 Astra | chat | 70% | 73.1 | 6.5 | 9.3 | 3,820 | 0.276 |
| GPT-6 Astra | sync | 80% | 82.5 | 8.6 | 6.8 | 5,892 | 0.396 |
| GPT-6 Astra | live | 60% | 72.9 | 7.8 | 9.1 | 7,566 | 0.524 |

**LIBERO-Plus**

| Model | Harness | Success | Time to success s | First move s | Calls | Output tokens | $ per episode |
|---|---|---|---|---|---|---|---|
| Opus 5.5 | Claude Code | 60% | 152.1 | 37.4 | 24.6 | – | 0.928 |
| Opus 5.5 | chat | 60% | 233.8 | 45.6 | 10.0 | 38,298 | 0.855 |
| Opus 5.5 | sync | 40% | 106.5 | 34.6 | 6.5 | 42,150 | 0.901 |
| Opus 5.5 | live | 50% | 163.2 | 28.3 | 8.9 | 36,939 | 0.823 |
| GPT-6 Astra | Codex | 70% | 112.5 | 9.0 | 18.8 | 5,555 | 0.876 |
| GPT-6 Astra | chat | 60% | 92.8 | 7.2 | 9.1 | 4,269 | 0.307 |
| GPT-6 Astra | sync | 50% | 83.4 | 8.4 | 8.0 | 7,037 | 0.479 |
| GPT-6 Astra | live | 50% | 105.6 | 8.6 | 11.3 | 8,450 | 0.611 |

**LIBERO-MAX**

| Model | Harness | Success | Time to success s | First move s | Calls | Output tokens | $ per episode |
|---|---|---|---|---|---|---|---|
| Opus 5.5 | Claude Code | 70% | 201.9 | 28.7 | 21.3 | – | 0.715 |
| Opus 5.5 | chat | 90% | 226.9 | 55.6 | 10.1 | 24,626 | 0.564 |
| Opus 5.5 | sync | 90% | 182.4 | 36.5 | 5.9 | 24,364 | 0.537 |
| Opus 5.5 | live | 70% | 208.4 | 42.3 | 7.1 | 24,176 | 0.549 |
| GPT-6 Astra | Codex | 80% | 58.1 | 9.6 | 13.4 | 4,098 | 0.646 |
| GPT-6 Astra | chat | 80% | 60.8 | 6.2 | 8.0 | 3,999 | 0.276 |
| GPT-6 Astra | sync | 70% | 70.9 | 8.4 | 6.9 | 6,149 | 0.413 |
| GPT-6 Astra | live | 80% | 71.3 | 7.2 | 8.4 | 6,436 | 0.453 |

Claude Code's output tokens are not shown: its stream reports partial counts. Its cost is its own reported total.

## Per task

The eight main harnesses; per-episode results for the THOUGHT variant are in the CSV.

LIBERO-Plus (1 = success):

| Task | Perturbation | Instruction | Opus CC | Opus chat | Opus sync | Opus live | Astra Codex | Astra chat | Astra sync | Astra live |
|---|---|---|---|---|---|---|---|---|---|---|
| 1978 | layout L4 | put the black bowl in the bottom drawer of the cabinet and close it | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1980 | layout L5 | put the black bowl in the bottom drawer of the cabinet and close it | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| 401 | robot init L5 | turn on the stove and put the moka pot on it | 1 | 1 | 0 | 0 | 1 | 1 | 1 | 1 |
| 600 | robot init L5 | put both the alphabet soup and the cream cheese box in the basket | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 1325 | language L4 | place the white cup onto the dish and position the chocolate dessert to the righ | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 1218 | language L4 | make sure the black bowl is stored in the bottom drawer of the cabinet and that  | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 |
| 847 | camera L5 | put the white mug on the left plate and put the yellow and white mug on the righ | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 0 |
| 2340 | light L5 | put the yellow and white mug in the microwave and close it | 0 | 1 | 0 | 1 | 1 | 0 | 0 | 0 |
| 118 | texture L5 | put both moka pots on the stove | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| 1507 | noise L5 | put both the alphabet soup and the tomato sauce in the basket | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

LIBERO-MAX:

| Task | Event | Instruction | Opus CC | Opus chat | Opus sync | Opus live | Astra Codex | Astra chat | Astra sync | Astra live |
|---|---|---|---|---|---|---|---|---|---|---|
| 235 | target moves | put the white mug on the left plate and put the yellow and white mug on the righ | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 1 |
| 955 | target moves | put the white mug on the plate and put the chocolate pudding to the right of the | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 1434 | target moves | place both italian style coffee makers on the cooking appliance | 1 | 1 | 1 | 0 | 1 | 0 | 1 | 0 |
| 594 | receptacle moves | put both the alphabet soup and the cream cheese box in the basket | 0 | 1 | 1 | 1 | 1 | 1 | 0 | 1 |
| 1788 | receptacle moves | put the white mug on the plate and put the chocolate pudding to the right of the | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 88 | obstacle appears | put the yellow and white mug in the microwave and close it | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 1 |
| 671 | obstacle appears | put the yellow and white mug in the microwave and close it | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| 876 | obstacle appears | pick up the book and place it in the back compartment of the caddy | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 302 | distractors appear | put both the alphabet soup and the tomato sauce in the basket | 0 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 1133 | distractors appear | place both the liquid dish featuring letters and the red pasta topping into the  | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

LIBERO-PRO:

| Task | Instruction | Opus CC | Opus chat | Opus sync | Opus live | Astra Codex | Astra chat | Astra sync | Astra live |
|---|---|---|---|---|---|---|---|---|---|
| 0 | put both the alphabet soup and the tomato sauce in the basket | 1 | 0 | 0 | 1 | 1 | 1 | 1 | 1 |
| 1 | put both the cream cheese box and the butter in the basket | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2 | turn on the stove and put the moka pot on it | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 3 | put the black bowl in the bottom drawer of the cabinet and close it | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| 4 | put the white mug on the left plate and put the yellow and white mug on the righ | 1 | 1 | 0 | 1 | 0 | 0 | 1 | 1 |
| 5 | pick up the book and place it in the back compartment of the caddy | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 6 | put the white mug on the plate and put the chocolate pudding to the right of the | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 |
| 7 | put both the alphabet soup and the cream cheese box in the basket | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 8 | put both moka pots on the stove | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 9 | put the yellow and white mug in the microwave and close it | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |

## What this shows

1. **Cost separates the harnesses more than success does.** With Astra, chat and Codex both solved 29 of 40, and chat cost 40% as much per episode ($0.28 against $0.71). Codex sends 6–10× more input tokens per episode (its own system prompt and tool schemas, cached), and both write similar amounts. With Opus, Claude Code solved one episode more than chat (30 against 29) and cost 19% more.
2. **No harness collapsed under perturbation.** Averaged over the eight harnesses, success was 76% on LIBERO-10, 68% on PRO, 55% on Plus and 79% on MAX. Plus is lowest because five of its ten episodes are drawer, microwave or two-moka-pot tasks, which fail everywhere. MAX's changes fire early (median 40 control steps, about 2 s into the motion), and a harness that reads the state every turn simply plans with the new positions. This is not comparable to the 11–26-point drop LIBERO-MAX reports for VLAs: these agents get the new object positions as ground truth.
3. **Full history beats stateless turns, cheaply.** chat matched or beat sync in 7 of 8 model-and-set cells and cost less with Astra ($0.28 against $0.42). With Opus both cost about $0.63, because a few runaway calls (up to 32,000 output tokens, $0.64 each) dominate either way.
4. **Opus at `xhigh` is slow for robot control in every harness.** Time to success averaged 140–196 s with Opus and 67–78 s with Astra. Single Opus calls on the hard tasks took up to 5.6 minutes.
5. **Live, with the finish fix, is level with sync and not better.** Opus: 27 against 26. Astra: 25 against 27, at about 20% more cost. At this effort the arm waits for the model whatever the loop does (it moved 5–9% of the time with Opus, 20–35% with Astra), so there is no latency to hide.

## A variant: a short THOUGHT before each action

mini-swe-agent asks for a THOUGHT section before every action, and keeps it in the history. To see whether that helps here, the same 40 episodes were run with chat's system prompt replaced by:

```text
You control a robot. After every action you see its result and the new state, so work in small steps and check each one.

Robot: {robot}
Targets use axes {bounds}.

Reply with a short THOUGHT (what you see, what you do next and why), then exactly one JSON action:
{"path":[T, ...]} visits 1 to 5 absolute targets in order; {"move":T} is a one-target path;
{"finish":true} ends the task.
```

The action is then read from the last JSON object in the reply. The variant was designed after seeing chat's LIBERO-10 results, so its PRO, Plus and MAX rows are the cleaner test.

- GPT-6 Astra solved 33 of 40 (chat: 29, Codex: 29), 25 of 30 on the three harder sets (chat: 21, Codex: 21). It took smaller steps (14 calls per episode against 9), so it cost 80% more than chat ($0.51 against $0.28) and was slower (109 s against 67 s to success). It was still cheaper than Codex.
- Opus 5.5 solved 27 of 40 (chat: 29) at the same cost. Its hidden reasoning already does what the written thought would.

The repository keeps the plain chat prompt: it is shorter and cheaper, and the gain is model-specific and within the noise of 40 episodes (Astra gained 6 episodes and lost 2; paired exact test p ≈ 0.3).

## Setup and caveats

- Claude Code 2.1.303 and Codex 0.179.0, headless, each with a fresh config and the same `./robot look|do` command as in the pilot. Opus 5.5 and GPT-6 Astra through Amazon Bedrock, `xhigh` effort, at most 32,000 output tokens and 600 s per call, 900 s and 1000 control steps per episode.
- The PRO episodes of chat, sync and live ran on a second host, everything else on the first; both use the same code, venv and GPU type.
- The LIBERO-10 live row is the version with the finish fix ([live.py](../live.py)); the pilot's live rows predate it. Every other harness is unchanged from the pilot.
- The THOUGHT variant's PRO episodes ran on the second host, its other episodes on the first.
- One attempt per episode and one init state. Tasks 3 (drawer), 8 (two moka pots) and 9 (microwave) and their variants dominate the failures in every set and for every harness.
