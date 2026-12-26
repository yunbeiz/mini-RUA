# Results measured before the release defaults

Everything on this page was run before 2026-12-25 with the settings of that time: the images of the last 4 to 8 turns
as PNG, replies capped at 4,096 output tokens (which cost Opus 5.6 one task: see "Which parts does it take?"), and,
unless a table says otherwise, goal step and second look both on. The numbers for the release setting are in
[release-results.md](release-results.md) and the [README](../README.md#results). Nothing here was changed when it moved out of the README except the paths of links.

Everything below is LIBERO and its harder relatives as a real robot would have them: the model gets two 768 px RGB cameras (front and wrist) and the robot's own state, nothing about the objects, and nothing tells it when it has succeeded. It has to say "finish" itself, and the benchmark then checks the state it left behind. Low reasoning effort, through Amazon Bedrock. Codex and Claude Code drive the same robot adapter through `bench.cli_agent`, with the same description, images and instruction.

<p align="center"><img src="results.png" width="760" alt="Episodes solved, and cost, input tokens and time as a share of the agent CLI's on the same model"></p>

*mini-RUA beside the agent CLI on the same model, paired episode by episode. Left: the share of episodes solved, with Wilson 95% intervals; the number above each pair is the paired difference in points. Right: mean cost, mean input tokens and median time per episode as a share of the agent CLI's on the same episodes, with 95% intervals from a paired bootstrap. The numbers are in [results/larger_test_summary.csv](../results/larger_test_summary.csv) and [results/larger_test_ratios.csv](../results/larger_test_ratios.csv), and both figures are drawn by [docs/figures.py](figures.py). GPT-6 Astra is compared with Codex, Opus 5.5 with Claude Code.*

**The larger test** (2026-12-22). LIBERO's four suites with all 50 initial states of every task (2,000 episodes) and LIBERO-MAX Lite (800 cases, the arm with the change in mid-episode), every agent given only the benchmark's own instruction, 150 s of robot motion per episode. mini-RUA is the loop with the goal step and the second look both on (`--spec --check`).

| GPT-6 Astra | Episodes | mini-RUA | Codex | Difference | $ per episode | Input tokens per episode | Median time |
|---|---|---|---|---|---|---|---|
| LIBERO, all four suites | 2,000 | 69.3% | 63.6% | +5.7 ± 2.2 | 1.08 vs 1.41 | 0.25 M vs 0.89 M | 131 s vs 111 s |
| LIBERO-Spatial | 500 | 70.2% | 52.6% | +17.6 ± 5.6 | 0.93 vs 1.20 | | |
| LIBERO-Object | 500 | 96.6% | 91.2% | +5.4 ± 2.9 | 0.50 vs 0.90 | | |
| LIBERO-Goal | 500 | 62.2% | 61.8% | +0.4 ± 4.8 | 1.32 vs 1.57 | | |
| LIBERO-10 | 500 | 48.2% | 48.8% | −0.6 ± 3.9 | 1.56 vs 1.99 | | |
| LIBERO-MAX Lite | 800 | 64.4% | 55.6% | +8.8 ± 3.6 | 1.18 vs 1.45 | 0.28 M vs 0.93 M | 203 s vs 162 s |
| LIBERO-Plus, 100 sampled episodes | 100 | 71% | 68% | +3.0 ± 9.8 | 1.04 vs 1.39 | 0.24 M vs 0.88 M | 135 s vs 111 s |
| LIBERO-PRO, 100 sampled episodes | 100 | 71% | 57% | +14.0 ± 11.1 | 1.06 vs 1.45 | 0.25 M vs 0.91 M | 132 s vs 126 s |

- What the goal step adds: with the second look alone mini-RUA was 5.4 ± 2.9 points *behind* Codex on LIBERO (57.3% vs 62.6%, 1,100 episodes) and level on LIBERO-MAX; the goal step adds 7.2 ± 3.1 points on LIBERO and 10.6 ± 5.0 on LIBERO-MAX for about 20% more money and 40% more time. On the easier suites the usual failure is a thing put down not quite right and called done; the goal step gives the second look something exact to refuse.
- How the switch was chosen: the first 400 LIBERO episodes (initial states 1 to 10) were used to look for the gap and to try five changes; four did nothing or hurt (never grasp where you have not looked, say what you see first, lower and centre before letting go, a looser wording of the goal step). The goal step was then confirmed on episodes it had not been tried on. On those alone: LIBERO +6.6 ± 2.5 over Codex (1,600 episodes; +2.0 ± 5.0 on the 400 it was chosen on), LIBERO-MAX as in the table.
- Cost and time: 19 to 27% cheaper than Codex (LIBERO 23%, LIBERO-MAX 19%, Plus 25%, PRO 27%) on a quarter to a third of the input tokens. Not faster: the mean time per episode is the same on LIBERO (184 s vs 181 s), the median is 18% longer, and a solved episode takes 101 s against 95 s. It also moves the robot more, 63 s of motion per LIBERO episode against Codex's 41 s: where mini-RUA fails it has usually kept trying until the robot's 150 s ran out (439 of its 614 failures), where Codex has usually stopped early and called it done (574 of its 728).
- Where it is not ahead: the long tasks. LIBERO-Goal and LIBERO-10 are level, and on the Plus sample's LIBERO-10 tasks it is behind (12 vs 16 of 25). The time runs out on the drawer, microwave, book and two-mug tasks, and the goal step overshoots on a few ("open the top drawer and put the bowl inside", the wine bottle on the cabinet, both moka pots).
- LIBERO-MAX by kind of change (100 cases each): ahead on all eight, most on sensor noise (64% vs 36%) and a shifted camera (55% vs 43%), least on a relocated target (58% vs 57%).
- 51 of the 800 LIBERO-MAX cases were run twice. They sit on LIBERO-Plus tasks with motion, zoom or glass blur, and Plus corrupts the front image inside every simulator step, in Python: at 768 px that takes 1.5 to 20 s a step, so in the first run the simulator was 30 to 400 times slower than the robot and the 25-minute wall limit ended those episodes for both agents (solved: 10 and 13 of 51). The adapter now applies the corruption only to the images that are read, with Plus's own code (`late` in [bench/libero.py](../bench/libero.py)); the simulator then runs at its usual 0.08 s a step and the same 51 cases give 31 and 27. The table uses the rerun for those 51; with the first run instead, LIBERO-MAX is 61.8% vs 53.9% (+7.9 ± 3.5).
- The Plus and PRO rows are samples drawn once with a fixed seed (`python -m bench.sample`, lists in [bench/sets](../bench/sets)): Plus, 25 tasks per suite spread evenly over its seven kinds of perturbation; PRO, the four kinds this installation has files for (object, swap, lan, task) on each of the four suites. With 100 episodes only the PRO difference is outside the noise. By suite both look like plain LIBERO: far ahead on Spatial (Plus 92% vs 56%, PRO 84% vs 44%), level on Object, and level or behind on Goal and LIBERO-10. PRO by kind: changed objects 72% vs 40%, changed task 60% vs 44%, swapped positions 84% vs 80%, reworded instruction 68% vs 64%.

| Opus 5.5 | Episodes | mini-RUA | Claude Code | Difference | $ per episode | Input tokens per episode | Median time |
|---|---|---|---|---|---|---|---|
| LIBERO, all four suites | 2,000 | 47.2% | 42.5% | +4.8 ± 2.5 | 1.14 vs 0.95 | 0.43 M vs 2.16 M | 333 s vs 249 s |
| LIBERO-Spatial | 500 | 37.4% | 27.4% | +10.0 ± 5.4 | | | |
| LIBERO-Object | 500 | 73.6% | 68.2% | +5.4 ± 5.6 | | | |
| LIBERO-Goal | 500 | 47.6% | 45.0% | +2.6 ± 4.8 | | | |
| LIBERO-10 | 500 | 30.4% | 29.2% | +1.2 ± 3.8 | | | |
| LIBERO-MAX Lite | 800 | 44.9% | 41.5% | +3.4 ± 4.1 | 1.24 vs 0.98 | 0.48 M vs 2.22 M | 512 s vs 356 s |
| LIBERO-Plus, 100 sampled episodes | 100 | 52% | 41% | +11.0 ± 10.3 | 1.19 vs 0.90 | 0.46 M vs 2.02 M | 384 s vs 268 s |
| LIBERO-PRO, 100 sampled episodes | 100 | 48% | 45% | +3.0 ± 11.6 | 1.14 vs 0.99 | 0.44 M vs 2.27 M | 340 s vs 246 s |

- Opus 5.5 (finished 2026-12-23): ahead of Claude Code on LIBERO and on the Plus sample, level on LIBERO-MAX and on the
  PRO sample, with the same pattern by suite as GPT-6 Astra (most on Spatial, little on the long tasks; on the two
  samples Spatial is 13 vs 7 and 13 vs 9 of 25). The saving is tokens only: a fifth of the input tokens, but 16 to 32%
  more money (nearly all of the CLI's tokens are cache reads, and mini-RUA's goal step and second look write more) and
  a median time a third to nearly a half longer; the mean time is close (368 s vs 360 s on LIBERO, 515 s vs 470 s on
  LIBERO-MAX, 387 s vs 359 s and 368 s vs 373 s on the samples). On the samples mini-RUA said "finish" 131 times and
  was right 96 times; Claude Code 147 and 86. mini-RUA said "finish" 1,294 times on LIBERO and was right 931 times; Claude Code 1,489 and 844.
  On the first 400 LIBERO episodes with the second look only, mini-RUA was level with Claude Code (44.8% vs 43.8%).

**Other models in the same loop (small pilots, 2026-12-22).** One run each on the same episodes, same configuration
as the larger test; the numbers are in [results/model_pilots.csv](../results/model_pilots.csv). On 20 episodes
(LIBERO-Object and LIBERO-Spatial, tasks 0 to 9, initial state 1):

| Model (on Bedrock) | Solved of 20 | $ per episode | Input tokens | Median time | Turns |
|---|---|---|---|---|---|
| GPT-6.2 Astra | 19 | 0.25 | 58 k | 53 s | 7.9 |
| Opus 5.6 | 20 | 0.29 | 89 k | 72 s | 9.7 |
| Fable 5.2 | 13 | 1.73 | 269 k | 329 s | 23.2 |
| Grok 4.7 | 1 | 2.36 | 1,088 k | 676 s | 87.0 |
| Qwen3-VL 235B | 1 | 0.49 | 903 k | 372 s | 67.8 |
| Kimi K2.5 | 0 | 1.31 | 2,088 k | 584 s | 92.7 |
| GPT-6 Astra (the larger test's model) | 14 | 0.80 | 182 k | 82 s | 18.9 |
| Opus 5.5 (the larger test's model) | 11 | 0.76 | 276 k | 228 s | 22.2 |

The three weaker models were also run in their makers' own terminal agents on the same 20 episodes
(`python -m bench.cli_agent --agent grok|qwen|kimi`; per-episode rows in
[results/model_pilots_episodes_cli.csv](../results/model_pilots_episodes_cli.csv)):

| Model | Harness | Solved of 20 | Said "finish" / was right | $ per episode | Input tokens | Median time |
|---|---|---|---|---|---|---|
| Grok 4.7 | Grok Build | 0 | 10 / 0 | 3.29 | 5,343 k | 357 s |
| Grok 4.7 | mini-RUA | 1 | 1 / 1 | 2.36 | 1,088 k | 676 s |
| Qwen3-VL 235B | Qwen Code | 0 | 17 / 0 | 0.65 | 1,199 k | 52 s |
| Qwen3-VL 235B | mini-RUA | 1 | 1 / 1 | 0.49 | 903 k | 372 s |
| Kimi K2.5 | Kimi Code CLI | 0 | 13 / 0 | 3.75 | 6,204 k | 1,206 s |
| Kimi K2.5 | mini-RUA | 0 | 0 / 0 | 1.31 | 2,088 k | 584 s |

No harness gets these three models to do the tasks: 0 of 60 in their own agents, 2 of 60 in mini-RUA. The agents
said "finish" 40 times and were never right (Grok Build closed the gripper on nothing, read the images as "the can
is in the gripper", carried the empty gripper to the basket and reported the task done; Qwen Code never had more
than four images in its context and reports done after a median of 9 commands). In mini-RUA the finish check let two finishes through, both right;
otherwise the models kept trying until a limit. The CLIs run inside a bubblewrap sandbox that shows them only their
own install folder and the episode's work folder, and they reach Bedrock through `bench/relay.py`, which holds the
key and counts tokens. Kimi Code CLI and Qwen Code are not untouched: the relay restores the tool-call ids that Kimi
Code CLI rewrites (Kimi on Bedrock stops calling tools otherwise), and it keeps requests under the roughly 4 MB that
Bedrock accepts for these two models by sending images as JPEG and, in 8 of Kimi Code's 20 episodes, replacing the
older half of the images in a request with a note. Grok Build runs unmodified. The $ column is a mean: Qwen Code's is
pulled up by two long episodes, and its median is $0.09 an episode against mini-RUA's $0.35, because it usually stops
after a few commands.

The two newer models then got all four suites (40 episodes), with the agent CLI on the same model and with the loop
alone (no goal step, no finish check):

| | Solved of 40 | Input tokens | Median time |
|---|---|---|---|
| mini-RUA, GPT-6.2 Astra | 34 ($0.55 per episode) | 154 k | 67 s |
| Codex, GPT-6.2 Astra | 34 ($0.35) | 289 k | 47 s |
| mini-RUA loop alone, GPT-6.2 Astra | 27 ($0.40) | 115 k | 48 s |
| mini-RUA, Opus 5.6 | 36 ($0.60) | 172 k | 106 s |
| Claude Code, Opus 5.6 | 38 ($0.41) | 512 k | 71 s |
| mini-RUA loop alone, Opus 5.6 | 33 ($0.49) | 143 k | 63 s |
| mini-RUA, GPT-6 Astra | 25 ($1.19) | 279 k | 142 s |
| Codex, GPT-6 Astra | 28 ($1.28) | 770 k | 97 s |
| mini-RUA, Opus 5.5 | 19 ($1.04) | 389 k | 262 s |
| Claude Code, Opus 5.5 | 12 ($1.07) | 2,419 k | 255 s |

- The loop takes a newer model as it is: with GPT-6.2 Astra and Opus 5.6 it needs about half the turns and solves
  more, at half the cost for GPT-6.2 Astra. Grok 4.7, Qwen3-VL 235B and Kimi K2.5 mostly run out of turns or robot time.
- With the two newer models the agent CLI is as good, and faster. Opus 5.6: Claude Code solves 38 of 40 and mini-RUA
  36 (-5 points, 95% interval -15 to +5), on a third of the input tokens but at one and a half times the median
  time. GPT-6.2 Astra: Codex and mini-RUA both solve 34 (0 points, -15 to +15); mini-RUA uses 53% of the input
  tokens, but costs more ($0.55 against $0.35, because nearly all of Codex's tokens are cache reads) and takes 1.45
  times the median time.
- The loop alone is behind both CLIs: 27 of 40 with GPT-6.2 Astra (-17.5 points against Codex, 95% interval -32.5
  to -5.0) and 33 with Opus 5.6 (-12.5 against Claude Code, -22.5 to -2.5). The goal step and the finish check
  add 17.5 points with GPT-6.2 Astra (+2.5 to +32.5) and 7.5 with Opus 5.6 (-5.0 to +20.0).
- Why the three weaker models fail, read from their own images, replies and gripper readings on the 20 episodes
  ([results/model_pilots_how_far.csv](../results/model_pilots_how_far.csv)): they send one command per reply and close
  the gripper 11 to 13 times an episode (the two strongest: 1.2 to 1.4 times). Kimi K2.5 describes the scene
  correctly but cannot turn what it sees into coordinates, closes on empty space, and leaves the scene untouched
  after 100 turns. Qwen3-VL 235B closes before it has looked, 56% of its commands stall against the table or the
  edge of reach, and it knocks things over. Grok 4.7 does reach and lift things (in 4 or 5 of 20 episodes) by many
  small corrections, and then runs out of the 150 s of robot time or the 100 turns.
- These are 20 or 40 episodes, one run, and they include the initial state the goal step was chosen on: a first
  look, not a result. Codex reaches GPT-6.2 Astra only in us-east-1 (`--region us-east-1`). Opus 5.6 is
  billed at Opus 5.5's list price ($4 input, $20 output per million tokens).

**Every benchmark in one figure.** Each model inside its maker's own agent (grey, hatched) and inside mini-RUA (blue), on the same
episodes: episodes solved, input tokens, cost and median time per episode. Drawn from
[results/benchmarks_pairs.csv](../results/benchmarks_pairs.csv) by `python docs/benchmarks_bars.py results/benchmarks_pairs.csv docs/benchmarks.png`.

<p align="center"><img src="benchmarks.png" width="760" alt="Seven benchmarks (RoboTwin in two settings), four models: episodes solved, input tokens, cost and median time per episode for the model's own agent and for mini-RUA"></p>

Over the 30 pairs mini-RUA solves at least as many episodes in 21, reads fewer input tokens in all 30 (19 to 65% in 29 of them),
costs less in 6 (all six with GPT-6 Astra; 116 to 301% of the own agent's cost in the other 24) and has the longer median
time in 29 (105 to 288%; RoboCasa with GPT-6 Astra is the one at 93%). Opus costs are as run, before the cache mark of
the Claude adapters was moved (see "Why fewer tokens is not less money"). RoboCasa's row is on the adapter's earlier
rule for following the arm's target, its default again since 2026-12-24; that choice was made after seeing the
results under both rules, and both are in the RoboCasa section below.

**Which parts does it take? (2026-12-24, last runs finished 2026-12-25 01:30 UTC)** The same 400 LIBERO episodes per
model in each setting of mini-RUA and in the model's own agent; one run each; points and shares are against the own
agent on the same episodes ([results/settings_libero400.csv](../results/settings_libero400.csv) has the intervals for
every cell; drawn by `python docs/settings_bars.py results/settings_libero400.csv docs/settings.png`):

<p align="center"><img src="settings.png" width="700" alt="Per model: the own agent and five settings of mini-RUA on episodes solved, cost per episode and median time, 400 LIBERO episodes each"></p>

| Model | Setting | Solved of 400 | Points against the own agent (95% interval) | Cost per episode, as run | Median time | Mean time |
|---|---|---|---|---|---|---|
| GPT-6 Astra | loop alone | 218 | -10.2 (-15.2 to -5.5) | $0.84 (63%) | 80 s (76%) | 136 s (81%) |
| GPT-6 Astra | loop + finish check | 241 | -4.5 (-9.5 to +0.5) | $0.90 (67%) | 92 s (87%) | 155 s (92%) |
| GPT-6 Astra | **loop + goal step, images kept** | 229 | -7.5 (-12.5 to -2.5) | $0.76 (57%) | 89 s (85%) | 142 s (84%) |
| GPT-6 Astra | loop + goal step + finish check | 267 | +2.0 (-3.0 to +7.0) | $1.09 (81%) | 135 s (128%) | 185 s (109%) |
| GPT-6 Astra | own agent (Codex) | 259 |  | $1.34 | 105 s | 169 s |
| GPT-6.2 Astra | loop alone | 280 | -7.8 (-12.8 to -3.0) | $0.34 (87%) | 45 s (96%) | 75 s (89%) |
| GPT-6.2 Astra | loop + finish check | 257 | -13.5 (-18.5 to -8.2) | $0.45 (117%) | 50 s (105%) | 98 s (117%) |
| GPT-6.2 Astra | loop + goal step | 315 | +1.0 (-3.5 to +5.8) | $0.41 (108%) | 49 s (104%) | 90 s (107%) |
| GPT-6.2 Astra | **loop + goal step, images kept** | 305 | -1.5 (-6.0 to +3.0) | $0.39 (103%) | 48 s (102%) | 104 s (123%) |
| GPT-6.2 Astra | loop + goal step + finish check | 323 | +3.0 (-1.2 to +7.0) | $0.56 (147%) | 74 s (156%) | 127 s (151%) |
| GPT-6.2 Astra | own agent (Codex) | 311 |  | $0.38 | 47 s | 84 s |
| Opus 5.5 | loop alone | 164 | -2.8 (-8.2 to +2.5) | $1.03 (108%; 93% with the cache mark fixed) | 290 s (113%) | 334 s (92%) |
| Opus 5.5 | loop + finish check | 179 | +1.0 (-4.2 to +6.0) | $1.03 (108%; 93% with the cache mark fixed) | 311 s (121%) | 335 s (92%) |
| Opus 5.5 | **loop + goal step, images kept** | 207 | +8.0 (+2.8 to +13.2) | $0.77 (80%) | 226 s (88%) | 284 s (78%) |
| Opus 5.5 | loop + goal step + finish check | 193 | +4.5 (-1.0 to +9.8) | $1.09 (114%; 99% with the cache mark fixed) | 305 s (119%) | 357 s (98%) |
| Opus 5.5 | own agent (Claude Code) | 175 |  | $0.96 | 256 s | 365 s |
| Opus 5.6 | loop alone | 346 | -7.8 (-10.8 to -4.8) | $0.46 (113%; 98% with the cache mark fixed) | 64 s (96%) | 145 s (141%) |
| Opus 5.6 | loop + finish check | 348 | -7.2 (-10.2 to -4.5) | $0.45 (110%; 96% with the cache mark fixed) | 66 s (98%) | 142 s (138%) |
| Opus 5.6 | loop + goal step | 366 | -2.8 (-5.5 to -0.2) | $0.55 (136%; 120% with the cache mark fixed) | 92 s (137%) | 173 s (168%) |
| Opus 5.6 | **loop + goal step, images kept** | 367 | -2.5 (-5.2 to +0.2) | $0.47 (115%) | 82 s (123%) | 172 s (168%) |
| Opus 5.6 | loop + goal step + finish check | 368 | -2.2 (-5.0 to +0.5) | $0.57 (140%; 124% with the cache mark fixed) | 100 s (149%) | 178 s (173%) |
| Opus 5.6 | own agent (Claude Code) | 377 |  | $0.41 | 67 s | 103 s |

"Images kept" is `--images 16 --drop 16 --jpeg 90` (the images of 16 to 32 turns stay in the conversation, so an
episode shorter than 32 turns is never rewritten and every request is a cache hit on the one before) on the code
with the cache mark of the Claude adapters where it is now; every other row dropped the images of turns older than
4 to 8.

- **The loop alone is the cheap and fast end, and it is not level on success.** 63 to 113% of the own agent's cost
  (63 to 98% with the cache mark where it is now) and 76 to 113% of its median time, but 7.8 to 10.2 points behind
  with three of the four models (Opus 5.5: -2.8, inside the noise).
- **The goal step with images kept, and no finish check, is the setting closest to "level, not dearer, not
  slower"**, and it gets there with two of the four models:
  - GPT-6.2 Astra: level on all three. -1.5 points (-6.0 to +3.0), 103% of Codex's cost (93 to 113), 102% of its
    median time (95 to 112); the mean time is 123% (110 to 138).
  - Opus 5.5: ahead on all three. +8.0 points (+2.8 to +13.2), 80% of Claude Code's cost (74 to 87), 88% of its
    median time (71 to 104) and 78% of its mean time (72 to 84). It is also the best of the Opus 5.5 rows: +3.5
    points over goal step + finish check with images dropped (-1.8 to +8.8) at 71% of that run's cost.
  - Opus 5.6: level on success (-2.5, -5.2 to +0.2), dearer (115%, 102 to 129) and slower (median 123%, mean
    168%). One task carries this, see the next point.
  - GPT-6 Astra: cheaper and faster (57% of Codex's cost, 85% of its median time) and 7.5 points behind (-12.5 to
    -2.5). Without the finish check it says finish wrongly 138 times in 400 episodes (45 with the check). This
    model needs the finish check: goal step + finish check is +2.0 points at 81% of the cost and 128% of the
    median time (109% of the mean).
- **One task and one cap explain Opus 5.6's gap.** "Open the middle drawer of the cabinet" (LIBERO-Goal task 0): 0
  of 10 solved against Claude Code's 9, and in every mini-RUA setting 9 or 10 of its 10 episodes run to the 1,500 s
  limit (the loop alone solves 1). Those 10 episodes are 18% of the run's cost and 22% of its time; without them the other 390 give -0.3 points (-2.6 to
  +2.1), 101% of the cost (91 to 113), 125% of the median time and 142% of the mean
  ([results/settings_images_kept_without_worst_task.csv](../results/settings_images_kept_without_worst_task.csv); a
  look after the fact, not a result). The logs show why: the model adapters cap a reply at 4,096 output tokens,
  and on this task Opus 5.6's thinking uses the whole cap in 178 of the 425 calls, so the reply comes back empty
  after about 45 s and the turn is lost (132 k output tokens an episode against 8.5 k on the other tasks). Over
  the whole run that is 3.2% of the calls and 17% of the output tokens; Opus 5.5 and the GPT models never reach
  the cap. The adapters' default is now 16,384 output tokens (4,096 only for a self-hosted Chat Completions
  server, whose window may be small; `max_tokens=` or `--max-tokens` sets it). Rerun with a cap of 16,384
  (same setting, the 10 drawer episodes and the 10 of LIBERO-10 task 3, the next most affected;
  [results/output_cap_test.csv](../results/output_cap_test.csv)): the drawer task goes from 0 to 6 of 10 solved
  (Claude Code 9), no call of 836 reaches the cap, and 19% of the drawer task's replies are longer than 4,096
  tokens. It stays the slow and dear task: $2.71 and 1,169 s an episode against Claude Code's $1.16 and 345 s
  (94 k output tokens an episode, 27 s of model time a turn). LIBERO-10 task 3 went from 7 to 4 of 10 (Claude
  Code 5), which at 10 episodes is noise; it had 6 cut calls before. With these 20 episodes put in place of the
  same 20 of the 400-episode run (a splice, not one run): 370 against 377, -1.8 points (-4.0 to +0.5), 111% of
  the cost (99 to 123), median time 123%, mean 159% (143 to 176). So the cap cost Opus 5.6 success on one
  task; it is not why mini-RUA is the dearer and slower harness for this model. Every other Opus 5.6 number in
  this README was measured with the 4,096 cap.
- **What keeping the images buys.** The cache-hit share of the loop's input rises from 59 to 70% to 85 to 91%, and
  the bill falls by less than that suggests, because every request is longer: against the goal step with images
  dropped, GPT-6.2 Astra pays 95% (85 to 107) for -2.5 points (-7.2 to +2.2), and Opus 5.6 pays 85% (77 to 94),
  of which the moved cache mark alone is 88%, for +0.2 points. With GPT-6.2 Astra a call gets slower as the kept
  history grows (7.2 s a turn beyond 32 turns against 4.5 s with images dropped; 3.3 against 3.9 s up to 8
  turns); with Opus 5.6 it does not. So not rewriting history is the cheaper policy by a few per cent, it costs
  nothing in success, and it helps Opus 5.5 clearly; it is not where most of the money is.
- **The finish check** adds 0.5 to 2.0 points with the two newer models and 5.8 and 3.8 with the two older ones
  (measured without the goal step), for 3 to 37% more cost and 9 to 51% more time. GPT-6 Astra is the model that
  needs it.
- **No single setting is level, not dearer and not slower with all four models.** Over the four, each weighted
  equally, goal step + images kept solves 69.2% against the own agents' 70.1%. Every other benchmark table in
  this README was run with goal step + finish check and images dropped; the setting above has been measured on
  these 400 LIBERO episodes only.

**The two newer models on every benchmark (2026-12-24).** GPT-6.2 Astra and Opus 5.6, each inside mini-RUA (loop +
goal step + finish check, the settings of the larger test) and inside its maker's own agent, on the same episodes;
one run each. Every row is in [results/benchmarks_pairs.csv](../results/benchmarks_pairs.csv). Solved, mini-RUA against
the own agent, with the paired difference in points and its 95% interval; then mini-RUA's input tokens, cost and
median time as a share of the own agent's:

| Benchmark | GPT-6.2 Astra: mini-RUA / Codex | tokens, cost, time | Opus 5.6: mini-RUA / Claude Code | tokens, cost, time |
|---|---|---|---|---|
| LIBERO, 400 episodes (initial states 0 to 9) | 323 / 311, +3.0 (-1.2 to +7.0) | 47%, 147%, 156% | 368 / 377, -2.2 (-5.0 to +0.5) | 31%, 140%, 149% |
| LIBERO-Plus, the 100 sampled episodes | 87 / 80, +7.0 (-1.0 to +15.0) | 36%, 121%, 141% | 88 / 94, -6.0 (-12.0 to 0.0) | 40%, 179%, 157% |
| LIBERO-PRO, the 100 sampled episodes | 75 / 74, +1.0 (-9.0 to +11.0) | 44%, 145%, 155% | 91 / 89, +2.0 (-3.0 to +8.0) | 27%, 129%, 140% |
| LIBERO-MAX Lite, 200 of the 800 cases | 146 / 153, -3.5 (-10.5 to +3.5) | 48%, 153%, 162% | 183 / 183, 0.0 (-4.0 to +4.0) | 30%, 141%, 128% |
| robosuite, four arms, 48 episodes | 43 / 42, +2.1 (-6.2 to +10.4) | 65%, 190%, 123% | 47 / 47 | 37%, 144%, 161% |
| RoboCasa, 65 tasks (the adapter's default rule) | 30 / 37, -10.8 (-24.6 to +3.1) | 40%, 152%, 114% | 49 / 50, -1.5 (-12.3 to +9.2) | 37%, 154%, 120% |
| RoboTwin 2.0, 49 tasks, by RoboTwin's rule | 28 / 26, +4.1 (-12.2 to +20.4) | 96%, 301%, 193% | 35 / 39, -8.2 (-20.4 to +2.0) | 38%, 160%, 147% |

- With GPT-6.2 Astra no interval excludes zero on any of the seven (+7.0 to -10.8; RoboCasa is the -10.8, and on
  the adapter's other tracker rule it is 36 against 36). With Opus 5.6 mini-RUA is level on LIBERO, LIBERO-MAX, the
  PRO sample, the four arms and RoboCasa (-1.5) and behind on the Plus sample and RoboTwin (-6.0 and -8.2; counted
  at the end of the episode, RoboTwin is -12.2, -22.4 to -2.0, the one interval that excludes zero).
- mini-RUA reads a quarter to two thirds of the input tokens (on RoboTwin as many as Codex, 96%) and is still the
  dearer and the slower one: with GPT-6.2 Astra 1.2 to 3.0 times Codex's cost and 1.1 to 1.9 times its median time,
  with Opus 5.6 1.3 to 1.8 times Claude Code's cost and 1.2 to 1.6 times its time. The agents' input is 92 to 94%
  cache reads, mini-RUA's about 60%: it sends two new images a turn and reads the history again each time old
  images are dropped (the table under "Why fewer tokens is not less money" below). The lower cost of the larger
  test holds for GPT-6 Astra only.

**What each part adds, with the newer models** (the same 400 LIBERO episodes, one run each, paired;
[results/ablation_newer_models.csv](../results/ablation_newer_models.csv)):

| | GPT-6.2 Astra: solved of 400 | $ per episode | Median time | Opus 5.6: solved of 400 | $ per episode | Median time |
|---|---|---|---|---|---|---|
| loop alone | 280 (70.0%) | 0.34 | 45 s | 346 (86.5%) | 0.46 | 64 s |
| loop + finish check | 257 (64.2%) | 0.45 | 50 s | 348 (87.0%) | 0.45 | 66 s |
| loop + goal step | 315 (78.8%) | 0.41 | 49 s | 366 (91.5%) | 0.55 | 92 s |
| loop + goal step + finish check (the default) | 323 (80.8%) | 0.57 | 74 s | 368 (92.0%) | 0.57 | 100 s |
| the model's own agent | 311 (77.8%) | 0.38 | 47 s | 377 (94.2%) | 0.41 | 67 s |

- The goal step is the part that matters: +8.8 points over the loop alone with GPT-6.2 Astra (+4.0 to +13.7) and +5.0
  with Opus 5.6 (+1.7 to +8.3); wrong finishes fall from 104 to 57 and from 36 to 15.
- The finish check on top of the goal step adds +2.0 (-2.5 to +6.5) and +0.5 (-1.7 to +2.7), for 37% and 3% more
  money and half as much time again with GPT-6.2 Astra. Without a written goal it hurts GPT-6.2 Astra: -5.8 points
  against the loop alone (-10.5 to -1.0); wrong finishes stay (104, then 102) and episodes that use up the robot's
  time go from 16 to 42.
- `--spec` without `--check` is therefore the economical setting for GPT-6.2 Astra: level with Codex on success (+1.0,
  -3.5 to +5.8), cost (108%, 96 to 120) and time (104%), on 35% of the input tokens. The default stays goal step +
  finish check, the setting every other table here was run with.
- Two cheaper ways of sending images, tried with the default on the 360 episodes of initial states 0 and 2 to 9:
  keeping the images of 16 to 32 turns as JPEG instead of 4 to 8 turns as PNG (`--images 16 --drop 16 --jpeg 90`),
  alone and with 512 px images (`size=512`). GPT-6.2 Astra: 293 solved and 85% of the default's cost (75 to 96) with
  the first; 281 solved (-2.2 points, -6.9 to +2.5) and 68% of the cost with both, which is Codex's cost (100%, 91 to
  109) at Codex's success (+1.1, -3.6 to +5.8). Opus 5.6: no saving from the first (98%, 91 to 107); with both, 75% of
  the cost (69 to 82), which is Claude Code's (104%, 93 to 116), and 3.1 points fewer solved (-5.8 to -0.6), so not
  for Opus.
- The finish check told the robot's last commands (`--check-moves 12`, made for RoboTwin's tasks that ask for a motion;
  see below) changes nothing on LIBERO: with GPT-6 Astra on 200 episodes (initial states 1 to 5) 132 solved against
  134 with the default (-1.0, -8.0 to +6.0), cost 103%, median time 89%.

**What each part adds, with the two models of the larger test** (LIBERO, initial states 1 to 10 of every task, 400
episodes, one run each, paired; [results/ablation_main_models.csv](../results/ablation_main_models.csv)). These are the
episodes the goal step was chosen on, so its part is an upper estimate; the loop with the goal step alone was not
run for these two models:

| | GPT-6 Astra: solved of 400 | $ per episode | Median time | Opus 5.5: solved of 400 | $ per episode | Median time |
|---|---|---|---|---|---|---|
| loop alone | 218 (54.5%) | 0.84 | 80 s | 164 (41.0%) | 1.04 | 290 s |
| loop + finish check | 241 (60.2%) | 0.90 | 92 s | 179 (44.8%) | 1.03 | 311 s |
| loop + goal step + finish check (the default) | 267 (66.8%) | 1.09 | 135 s | 193 (48.2%) | 1.09 | 305 s |
| the model's own agent | 259 (64.8%) | 1.34 | 105 s | 175 (43.8%) | 0.96 | 256 s |

- GPT-6 Astra: the finish check adds 5.8 points to the loop (+0.5 to +11.0) and the goal step another 6.5 (+1.0 to
  +12.0); wrong finishes go from 118 to 85 to 45. Both parts are needed to reach Codex: the loop alone is 10.2 points
  behind it (-15.3 to -5.5) at 63% of its cost.
- Opus 5.5: +3.8 (-1.2 to +9.0) and +3.5 (-1.8 to +9.0), together +7.3 (+1.8 to +12.5); the loop alone is level with
  Claude Code (-2.8, -8.0 to +2.8) at 108% of its cost, on 18% of the input tokens.
- Across the four models the goal step and the finish check together add 5 to 12 points to the loop. Which of the
  two carries it differs: with GPT-6 Astra both, with the newer models the goal step.

**Why fewer tokens is not less money** (the same 400 LIBERO episodes per model as above;
[results/cost_breakdown.csv](../results/cost_breakdown.csv); this table and the next two are written by
[results/scripts/cost_and_check_tables.py](../results/scripts/cost_and_check_tables.py) from per-episode collections of the run folders). A provider bills four things at four prices: input it has
not seen before; input it is asked to keep for the next request (a cache write; Claude only, 1.25 times the input
price); input that repeats the start of an earlier request word for word (a cache read: a tenth of the input price
for GPT-6 Astra, a twentieth for the other three); and output (five times the input price). Per episode:

| | Input tokens | Read from cache | Paid per million input tokens, all kinds together | Output tokens | $ for input | $ for output | $ per episode |
|---|---|---|---|---|---|---|---|
| mini-RUA, GPT-6 Astra | 253 k | 69% | $3.81 | 2,522 | 0.96 | 0.13 | 1.09 |
| Codex, GPT-6 Astra | 835 k | 96% | $1.40 | 3,494 | 1.17 | 0.17 | 1.34 |
| mini-RUA, GPT-6.2 Astra | 157 k | 63% | $3.24 | 1,390 | 0.51 | 0.06 | 0.57 |
| Codex, GPT-6.2 Astra | 333 k | 92% | $1.05 | 867 | 0.35 | 0.03 | 0.38 |
| mini-RUA, Opus 5.5 | 411 k | 61% | $1.91 | 15,213 | 0.79 | 0.30 | 1.09 |
| Claude Code, Opus 5.5 | 2,181 k | 98% | $0.32 | 13,493 | 0.69 | 0.27 | 0.96 |
| mini-RUA, Opus 5.6 | 162 k | 58% | $2.03 | 11,951 | 0.33 | 0.24 | 0.57 |
| Claude Code, Opus 5.6 | 522 k | 94% | $0.50 | 7,284 | 0.26 | 0.15 | 0.41 |

- The cache is an exact match on the start of the request: OpenAI, Anthropic and Bedrock all document it so, and a
  change anywhere re-bills everything after it. Our call logs show it. On the call right after a batch of old images
  is dropped, the cached share of the request is 0% with the GPT models and about 10% with Opus (the system prompt);
  on the other calls it is 79 to 87% and 71 to 76% ([results/cache_hit_by_call.csv](../results/cache_hit_by_call.csv),
  [results/image_drop_cost.csv](../results/image_drop_cost.csv)).
- An agent CLI only ever appends to its conversation, so 92 to 98% of what it sends is a cache read. mini-RUA's
  requests are short (the images of 4 to 8 turns), so the two new images of a turn are a fifth of a request, and every
  fourth turn the rest is billed again. It pays three to six times as much per input token on a fifth to a half of the
  tokens: 82% of Codex's input bill with GPT-6 Astra, 146% with GPT-6.2 Astra, 114% and 126% of Claude Code's with the
  two Opus models.
- Re-reading after drops is 12 to 31% of mini-RUA's bill, but keeping the images puts a longer history into every
  request. Measured on 360 episodes with the images of 16 to 32 turns kept (`--images 16 --drop 16 --jpeg 90`): 85% of
  the cost with GPT-6.2 Astra and 98% with Opus 5.6, at the same success. So dropping images saves tokens and not
  money, except where cache reads are not cheap: no discount for Kimi, Qwen and Gemma on Bedrock, a tenth instead of a
  twentieth for GPT-6 Astra. The makers' own APIs do discount (read 2026-12-24): Moonshot's price for Kimi K2.5 is $0.10 per
  million tokens on a cache hit against $0.60 (from listings that quote its price page; the page itself now marks
  K2.5 as deprecated and showed me no numbers); xAI lists Grok 4.7 at $0.50 against $2.00; Alibaba's Model Studio
  bills an automatic cache hit at 20% of the input price and an explicit one at 10% for qwen3-vl-plus (the
  open-weights Qwen3-VL 235B is not on its list of cached models). So appending and never rewriting is the cheaper
  policy there too; none of this was measured, those models ran on Bedrock only. What it does buy is room: Bedrock refuses a request once about 60 images are in it.
- Until 2026-12-24 the two Claude adapters marked the cache one message late, so each turn's images were billed as
  fresh input and, on the next call, again as a cache write. The mark is now on the newest message. Re-pricing the
  logged calls gives 86 to 87% of the cost (Opus 5.5 on these 400 episodes $0.94 instead of $1.09, with Claude Code
  at $0.96; Opus 5.6 $0.49 instead of $0.57, with Claude Code at $0.41), and live runs of 20 episodes with each
  model were billed 87% of what the same calls cost before (86.6% and 86.8%). Every Opus cost in this README is as run, before that fix.
- GPT-6 Astra is the one model with which mini-RUA is cheaper because its cache reads cost a tenth of the input
  price, not a twentieth: Codex pays $0.80 an episode for cache reads alone.
- Opus thinks before each reply even at the lowest effort setting, in either harness: 460 to 720 output tokens a
  call inside mini-RUA (the reply itself is about 20), 290 to 500 inside Claude Code. Output is 28 to 42% of an Opus
  bill and 9 to 13% of a GPT bill. Bedrock does not report thinking tokens separately for Claude, so they are
  counted as output here.
- Correction (2026-12-24): tables before this date gave Claude Code about 200 to 700 output tokens an episode. That
  was a counting error of this repository's: the usage attached to each message in Claude Code's event stream is
  written when the message starts. The count in its closing summary is used now (7,000 to 17,000 an episode).
  Claude Code's costs were the CLI's own bill all along and did not change; Codex's counts come from its session
  totals and were not affected.

**What the finish check buys** ([results/finish_check_paired.csv](../results/finish_check_paired.csv),
[results/finish_check_refusals.csv](../results/finish_check_refusals.csv)). In the default setting on the 2,000 LIBERO
episodes GPT-6 Astra said finish in 1,721. The first finish was accepted in 1,071 (990 of them right, 92%) and
refused in 650; after a refusal the model worked on for 82 s on average, and 394 of the 650 ended solved, 94 on a
later finish that was wrong, 162 with the robot's time used up. Opus 5.5: 354 refused, 136 solved afterwards, 140
wrong, 78 out of time. Some of those would have been solved without the check, so the gain is read from the same 400
episodes with and without it:

| | Solved without -> with | Points (95% interval) | Wrong finishes | Robot time used up | Median time |
|---|---|---|---|---|---|
| GPT-6 Astra, loop | 218 -> 241 | +5.8 (+0.5 to +11.0) | 118 -> 85 | 64 -> 74 | 80 -> 92 s |
| Opus 5.5, loop | 164 -> 179 | +3.8 (-1.2 to +9.0) | 104 -> 86 | 132 -> 135 | 290 -> 311 s |
| GPT-6.2 Astra, loop | 280 -> 257 | -5.8 (-10.5 to -1.0) | 104 -> 102 | 16 -> 41 | 45 -> 50 s |
| GPT-6.2 Astra, loop + goal step | 315 -> 323 | +2.0 (-2.5 to +6.5) | 57 -> 32 | 28 -> 45 | 49 -> 74 s |
| Opus 5.6, loop | 346 -> 348 | +0.5 (-2.8 to +3.8) | 36 -> 33 | 18 -> 19 | 64 -> 66 s |
| Opus 5.6, loop + goal step | 366 -> 368 | +0.5 (-1.7 to +2.7) | 15 -> 14 | 19 -> 18 | 92 -> 100 s |

- The check turns a wrong finish into more work; whether the work ends solved depends on the model. GPT-6 Astra: 33
  fewer wrong finishes, 23 more solved, 10 more out of time. GPT-6.2 Astra with a written goal: 25 fewer wrong
  finishes, 8 more solved, 17 more out of time, and half as much median time again. Opus 5.6: a finish was refused
  in 2 of 400 episodes, and nothing changes.
- So the check is worth 4 to 6 points with the two models of the larger test and next to nothing with the two newer
  ones, which is why `--spec` alone is the economical setting for those.
- A still image cannot show a goal that is a motion. By their wording such goals are 0 of LIBERO's 40 tasks, 4 of
  RoboCasa's 65 (button presses; 6 more are knobs and levers whose new setting is small in an image) and 6 of
  RoboTwin's 49 (a hit, two taps, a press, two shakes). On RoboTwin those 6 tasks drew 62 of the four models' 205
  refused finishes (30%, on 12% of the tasks); on RoboCasa the button, knob and lever tasks drew 29 of 56 on 15% of
  the tasks ([results/finish_check_by_goal_kind.csv](../results/finish_check_by_goal_kind.csv)). `--check-moves 12` is
  the switch for this: the check then also gets the robot's last commands and uses them only when the goal is a
  motion. With GPT-6 Astra the refusals on the six tasks fell from 29 to 4, and the two shake tasks ended after 7 and
  8 turns instead of 43 and 45.

**Where the longer time comes from** (the same 400 episodes, the default against the own agent;
[results/time_by_ending.csv](../results/time_by_ending.csv)):

| | Median time, all: mini-RUA / own agent | Both solved: episodes, mini-RUA / own agent | mini-RUA's failures: number, median time, out of robot time | The own agent's failures: the same |
|---|---|---|---|---|
| GPT-6 Astra | 135 / 105 s | 211: 91 / 88 s | 133, 360 s, 88 | 141, 181 s, 17 |
| Opus 5.5 | 305 / 256 s | 121: 163 / 145 s | 207, 546 s, 126 | 225, 505 s, 98 |
| GPT-6.2 Astra | 74 / 47 s | 278: 59 / 43 s | 77, 372 s, 45 | 89, 73 s, 1 |
| Opus 5.6 | 100 / 67 s | 356: 92 / 62 s | 32, 698 s, 18 | 23, 130 s, 0 |

- With GPT-6 Astra the two are equally fast when both solve the episode (91 against 88 s here, 91 against 91 s on all
  2,000). The longer median comes from the failures: mini-RUA's go on until the robot's 150 s are used up, Codex's
  stop early on a wrong finish.
- With the newer models mini-RUA is also slower when both succeed (59 against 43 s, 92 against 62 s). The goal step
  and the check take 7 to 11 s of that, GPT-6.2 Astra moves the robot for longer (21 against 15 s), and Opus 5.6
  spends longer in each model call.

**Fifteen models in the same loop** (mini-RUA with its default settings; LIBERO, tasks 0 to 9 of each suite, initial
state 1: 40 episodes a model, one run; [results/model_table.csv](../results/model_table.csv)). These 40 belong to the
episodes the goal step was chosen on with GPT-6 Astra:

| Model (on Bedrock) | Solved of 40 | Object / Spatial / Goal / LIBERO-10 (of 10) | Said finish / right | Input tokens | Turns | Median time | $ per episode |
|---|---|---|---|---|---|---|---|
| Sonnet 5.6 | 37 | 10 / 10 / 9 / 8 | 40 / 37 | 211 k | 19 | 160 s | 0.43 |
| Opus 5.6 | 36 | 10 / 10 / 8 / 8 | 37 / 36 | 172 k | 16 | 106 s | 0.60 |
| GPT-6.2 Astra | 34 | 10 / 9 / 9 / 6 | 36 / 33 | 154 k | 16 | 67 s | 0.55 |
| GPT-6.2 Sol | 29 | 10 / 7 / 6 / 6 | 31 / 28 | 368 k | 34 | 182 s | 0.32 |
| GPT-6 Astra | 25 | 10 / 4 / 7 / 4 | 29 / 25 | 279 k | 27 | 142 s | 1.19 |
| Fable 5.2 | 23 | 5 / 8 / 5 / 5 | 28 / 23 | 315 k | 26 | 330 s | 2.04 |
| Opus 5.5 | 19 | 8 / 3 / 5 / 3 | 26 / 19 | 389 k | 30 | 262 s | 1.04 |
| GPT-6.1 Terra | 12 | 8 / 2 / 2 / 0 | 20 / 11 | 527 k | 46 | 343 s | 0.20 |
| Haiku 5.5 | 2 | 1 / 0 / 1 / 0 | 23 / 2 | 1,002 k | 60 | 412 s | 0.06 |
| Grok 4.7 | 1 | 1 / 0 / 0 / 0 | 1 / 1 | 857 k | 71 | 1,298 s | 2.01 |
| Qwen3-VL 235B | 1 | 0 / 1 / 0 / 0 | 1 / 1 | 1,138 k | 80 | 440 s | 0.62 |
| Kimi K2.5 | 0 | | 1 / 0 | 2,101 k | 94 | 595 s | 1.32 |
| Nova Pro | 0 | | 3 / 0 | 1,913 k | 79 | 437 s | 1.55 |
| Gemma 3 27B | 0 | | 36 / 0 | 262 k | 37 | 231 s | 0.06 |
| Pixtral Large | 0 (did not run) | | | | | | |

- The loop needs no change per model, and what it yields follows the model: 37 of 40 with Sonnet 5.6, nothing with
  models that cannot turn what they see into coordinates. Costs are at the list prices in
  `minirua/models/__init__.py` (the makers' own for Anthropic and OpenAI models, Bedrock's for the others; Nova Pro's
  and Pixtral Large's from third-party listings of Bedrock's prices). Sonnet 5.6 solves the most at $0.43 an episode,
  under Opus 5.6's $0.60 and GPT-6.2 Astra's $0.55.
- The finish check holds back wrong finishes only for models that can judge an image: Haiku 5.5 got 23 finishes
  through and 2 were right, Gemma 3 27B 36 and none.
- Fable 5.2 ran out of its $4 in 9 episodes. Pixtral Large on Bedrock takes 8 images a request and has a low token
  rate; the loop keeps the images of 4 to 8 turns of two cameras, so 27 of its 40 episodes ended on a refused call
  and the rest on the turn limit.
- These rows were run with a cap of 4,096 output tokens a reply, hidden thinking included (the default is 16,384
  since 2026-12-25). A reply cut at the cap comes back empty and the turn is lost. Counted in the
  runs of 2026-12-24 (all 40 episodes of a model; for Grok 4.7, Fable 5.2, Qwen3-VL and Kimi K2.5 the 20 newer
  ones): Grok 4.7 reached the cap in 39 of 1,102 calls, in 16 of those 20 episodes (29% of its output tokens), so
  its row understates it by an unknown amount; Sonnet 5.6 in 16 of 851 calls (6 episodes, 5 of them solved
  anyway); Haiku 5.5 and Fable 5.2 in 4 calls each; GPT-6.2 Sol, GPT-6.1 Terra, Qwen3-VL, Kimi K2.5, Nova Pro,
  Gemma and Pixtral never.

**Earlier and smaller: T-40.** The same setting on 40 episodes, with the benchmark's scoring rule given to every agent in words. T-40 is 40 episodes: LIBERO-10 and ten hard episodes each from LIBERO-PRO, LIBERO-Plus and LIBERO-MAX. Development used 20 other episodes (LIBERO-Goal and LIBERO-Spatial). One run of each; differences of three or four episodes are within noise.

| Model | Harness | LIBERO-10 | PRO | Plus | MAX | T-40 | Said "finish" / was right | $ per episode | Median time |
|---|---|---|---|---|---|---|---|---|---|
| GPT-6 Astra | Codex | 4 | 3 | 5 | 4 | 16 | 30 / 15 | 2.18 | 219 s |
| GPT-6 Astra | **mini-RUA**, the loop alone | 3 | 4 | 4 | 3 | 14 | 26 / 14 | 1.15 | 151 s |
| GPT-6 Astra | **mini-RUA** + second look at "finish" | 5 | 5 | 3 | 4 | 17 | 26 / 17 | 1.19 | 191 s |
| GPT-6 Astra | **mini-RUA** + memory written during the test | 5 | 3 | 3 | 4 | 15 | 29 / 15 | 1.40 | 193 s |
| GPT-6 Astra | **mini-RUA** + told how much time is left | 4 | 3 | 5 | 1 | 13 | 38 / 12 | 1.42 | 239 s |
| GPT-6 Astra | **mini-RUA** + memory from practice episodes + second look | 4 | 3 | 3 | 0 | 10 | 23 / 10 | 1.74 | 321 s |
| Opus 5.5 | Claude Code | 2 | 3 | 2 | 3 | 10 | 21 / 9 | 1.49 | 604 s |
| Opus 5.5 | **mini-RUA**, the loop alone | 2 | 2 | 0 | 1 | 5 | 15 / 5 | 1.52 | 521 s |
| Opus 5.5 | **mini-RUA** + second look at "finish" | 2 | 3 | 2 | 2 | 9 | 16 / 9 | 1.48 | 501 s |
| Opus 5.5 | **mini-RUA** + memory written during the test | 4 | 2 | 2 | 3 | 11 | 20 / 11 | 1.81 | 519 s |
| Opus 5.5 | **mini-RUA** + told how much time is left | 5 | 1 | 2 | 1 | 9 | 39 / 9 | 1.30 | 456 s |
| Opus 5.5 | **mini-RUA** + memory from practice episodes + second look | 2 | 1 | 2 | 2 | 7 | 8 / 6 | 2.20 | 664 s |

- This is hard for everyone: 13% to 43%. About half of the "finish" calls are wrong, and the rest of the failures run out of the robot's time. Success is concentrated in two kinds of task: putting things in a basket and putting one pot on the stove account for 115 of the 136 successes in the table. Four other kinds (a mug into the microwave, two mugs onto two plates, a mug on a plate with a box beside it, a book into a caddy), 17 of the 40 episodes, were solved 7 times in 204 attempts. Nothing below moved those.
- With GPT-6 Astra the 99-line loop solves about as many episodes as Codex (14 and 17 in two runs, against 16) at a little over half its cost. The second look objected in only 4 of the 40 episodes and turned one of them into a success, so the two mini-RUA rows mostly show how much one run of 40 varies.
- With Opus 5.5 the loop solves 5 and 9 against Claude Code's 10, at the same cost and about 15% less time: behind or level, not ahead. Here too the second look changed one episode. Opus sends about twice as many commands per episode as Astra (106 against 56), and most of its failures are the robot's time running out (25 of 35 for the loop alone).
- Memory written during the test is the setting to use: no practice episodes, the file starts empty, and after every four episodes the model reviews them (told whether each one passed) and rewrites its rules ([bench/stream.sh](../bench/stream.sh)). It made no visible difference for Astra (15 against 14 and 17) and gave Opus its best row (11 against Claude Code's 10, 14% faster, 21% dearer). Neither is outside the noise of one run.
- Telling the model how much robot time is left (`clock=true`) turned "ran out of time" into "said finish", not into success: almost every episode now ends with a finish, and two thirds to three quarters of them are wrong. It makes Opus cheaper and faster than Claude Code at 9 against 10, at the price of a finish that means less.
- Memory from practice episodes helped where it was written and hurt elsewhere. On the 20 development episodes (one object each), the model's own rules plus the second look took Astra from 10 to 11, 14 and 13 in three runs and Opus from 9 to 11 and 13, and wrong "finish" calls fell from 5 to 7 down to 1 to 3. On T-40, whose tasks have two steps, the same rules made Astra spend 38 turns instead of 28 on checking and re-doing, and it solved 10 instead of 14 to 17.
- When a model says "finish" and the benchmark disagrees, the picture usually shows the task done: of 14 such episodes looked at by eye, 11 had the object at its destination. The benchmark asks for more than the sentence does (a centre within 3 cm, or inside a patch of table). That rule is given to every agent in words; see [bench/libero.py](../bench/libero.py).
- Nearly all of the cost is image tokens, not the model's output.

**What the agent is told about the goal** (same loop, same second look, T-40, one run of 40 each). The table above gave every agent the benchmark's scoring rule in words. The rows below change only that.

| What is said about the goal | Astra: solved | wrong "finish" | out of time | $ per episode | Opus: solved | wrong "finish" | out of time | $ per episode |
|---|---|---|---|---|---|---|---|---|
| The benchmark's instruction, nothing else | 16 | 7 | 17 | 1.49 | 9 | 4 | 27 | 1.58 |
| + the benchmark's scoring rule in words (the table above) | 17 | 9 | 14 | 1.19 | 9 | 7 | 24 | 1.48 |
| + what this task's own file counts as done | 12 | 7 | 21 | 1.60 | 11 | 2 | 27 | 1.53 |
| + the harness writes what done will look like (`--spec`) | 17 | 4 | 19 | 1.68 | 10 | 3 | 27 | 1.68 |
| + the same, as numbered conditions with a measure each | 14 | 4 | 22 | 1.78 | 8 | 3 | 29 | 1.81 |

- None of the five changes the number solved beyond run-to-run noise: between any two of these runs seven to nine episodes flip, for a net change of one or two. A more exact goal moves episodes from "said finish wrongly" to "ran out of time", not to "solved". What limits these runs is doing the task in the time, not knowing what the task is.
- Given the task file's own condition, Codex solved 18 (16 before) and Claude Code 10 (10 before). The mug-and-pudding tasks were solved for the first time (Codex 3 of 5, Astra 1 of 5; 0 of 60 before): the benchmark wants the pudding's centre inside a 10 cm square beside the plate, which no sentence says.
- A measure the model picks for itself is a guess. Opus wrote "12 to 25 cm to the right of the plate's centre" where the benchmark wants 5 to 15, met its own condition, passed its own check and failed. So the goal step stays a switch, off by default, in its short form.
- Pooled over the two conditions run for all four systems (80 episodes each): Codex 34 solved, $2.24 and 1.55 M input tokens per episode, 335 s; mini-RUA with Astra 29, $1.39, 0.34 M, 275 s. Claude Code 20, $1.46, 3.43 M, 609 s; mini-RUA with Opus 20, $1.50, 0.59 M, 506 s. About a fifth of the tokens in both cases; 38% cheaper than Codex and level with Claude Code on cost, because nearly all of a CLI's tokens are cache reads; 17 to 18% less time. The five-episode gap to Codex is inside the noise of 80 episodes, and T-40 has been looked at too often to settle it, which is what the larger run on unseen episodes is for.

Earlier tables (a robot description that still carried tips I had worked out from simulator state, and a scoring hint that was wrong for containers) are left out of this page. Under the benchmark's usual convention, where the simulator stops an episode at the first moment its success check holds, the first configuration scored 18 to 20 out of 40 and Codex 17; a real robot gets no such signal.

**Other arms, same loop (2026-12-23).** [minirua/robots/robosuite.py](../minirua/robots/robosuite.py) is one adapter for any
fixed-base two-finger arm of robosuite 1.5: where the base is, how the fingers close and where the cameras look are
read from the robot, so nothing is written per arm. Four of robosuite's own tasks (Lift, Stack, PickPlaceCan,
NutAssemblySquare, each with a sentence written from its success check), seeds 0 to 2, three cameras, the same
settings as the larger test; solved of 12 per arm, with $ per episode and median time
([results/other_robots.csv](../results/other_robots.csv), per episode in
[results/other_robots_episodes.csv](../results/other_robots_episodes.csv)):

| Arm | mini-RUA, GPT-6 Astra | Codex, GPT-6 Astra | mini-RUA, Opus 5.5 | Claude Code, Opus 5.5 |
|---|---|---|---|---|
| Panda | 12 ($0.72, 99 s) | 12 ($0.88, 76 s) | 10 ($1.41, 246 s) | 12 ($0.42, 96 s) |
| UR5e | 11 ($0.98, 114 s) | 11 ($0.90, 95 s) | 10 ($1.04, 230 s) | 9 ($0.55, 118 s) |
| Sawyer | 7 ($1.58, 325 s) | 8 ($1.58, 174 s) | 1 ($2.07, 605 s) | 5 ($1.18, 463 s) |
| Kinova3 | 12 ($0.66, 101 s) | 9 ($0.85, 85 s) | 7 ($1.17, 288 s) | 12 ($0.56, 178 s) |
| All 48 | 42 ($0.99, 115 s) | 40 ($1.05, 104 s) | 28 ($1.42, 470 s) | 38 ($0.68, 163 s) |

- GPT-6 Astra: level with Codex, +4.2 points (95% interval -8.3 to +16.7), at 94% of its cost, 37% of its input tokens
  and 110% of its median time. Every "finish" of either agent was right (42 of 42 and 40 of 40); Codex stopped seven
  times without saying it.
- Opus 5.5: mini-RUA is clearly behind Claude Code here, -20.8 points (-33.3 to -8.3), at 2.1 times the cost and 2.9
  times the median time. The losses are Sawyer (1 against 5) and Kinova3's PickPlaceCan and NutAssemblySquare (1 of 6
  against 6 of 6). It is robot time, not wrong finishes: 19 of mini-RUA's 20 failures used up the robot's 150 s of
  motion (8 of Claude Code's 10), 15 of them without ever saying "finish"; it sends 80 commands an episode against
  Claude Code's 46. The finish check refused 12 finishes in 10 episodes, and 5 of those episodes then failed; some
  refusals were right (the can still in the wrong place), one at least was not: in Kinova3's PickPlaceCan, seed 0,
  the can stood in its compartment by the check's own words, and the check sent the arm back because it was "not
  centred on the faint grey can", a condition the goal step had written and robosuite does not ask for. In that
  episode Claude Code held the can after its fifth call to the robot; mini-RUA closed on air four times first. On LIBERO the same configuration is ahead of Claude
  Code, so this is about these arms and tasks; why the same model wastes less motion inside the CLI is not known yet.
  Tried since on the same 48 episodes, eight mini-RUA runs in all
  ([results/opus_arms_settings.csv](../results/opus_arms_settings.csv)): the released setting twice (28 and 28), the loop
  alone (31), the images of the last 8 to 12 turns kept instead of 4 to 8 (33 and 29; 30 with the images sent as
  JPEG), 24 to 32 turns kept as JPEG (32), and two cameras instead of three (31). None closes the gap: the eight runs
  solve 28 to 33, Claude Code 38; pooled, -16.1 points (-26.8 to -6.5). Keeping images longer may help a little (+6.2
  points over the released setting, -2.1 to +14.6, with fewer episodes out of robot time), but that is not outside the
  noise: two runs of one setting differ by up to 4 episodes, and 16 of the 48 episodes change sides between the two
  runs of the released setting. NutAssemblySquare stays behind in every run (3 to 6 of 12 against 9). So with Opus 5.5
  on these arms the agent CLI is the better harness, and I have not found why. One difference seen in the records:
  Claude Code opens about one image per robot call (front 647 times, wrist 478, wide 114 in 1,189 calls) and keeps
  what it opened; mini-RUA sends every camera every turn and drops the images a few turns later.
- Sawyer is the weak arm for every agent: in a check without a model it could not move from the table's centre toward
  -y at 0.9 m height with the gripper held straight down.
- These are reruns. The first runs were made with a fault I had put into the adapter's tracker the evening before (it
  stopped leaning into an error of more than 2 cm, so Sawyer stayed 2.6 cm short on longer moves); with it the totals
  were 42 and 40 for the Astra pair and 25 and 36 for the Opus pair. The tracker now leans in only once the arm has
  stopped short. One run each.

**A mobile arm in a kitchen (RoboCasa, 2026-12-23; rerun 2026-12-24 below).** A second simulator needed no change to the loop either.
RoboCasa's arm on a wheeled base is one more adapter ([minirua/robots/robocasa.py](../minirua/robots/robocasa.py)): the
base is three more named axes plus a `drive` command of the adapter's own, and the simulator runs in its own Python
environment behind the bridge. All 65 single-stage tasks of RoboCasa 1.0.1, initial state 1, the task's own sentence
and nothing about scoring, the same settings as the larger test.

**Result, on the adapter's default rule for following the arm's target** (four models, the 65 tasks; GPT-6 Astra's
pair ran them twice; [results/robocasa_earlier_rule_pairs.csv](../results/robocasa_earlier_rule_pairs.csv)):

| Model | mini-RUA / own agent, solved | Points (95% interval) | Cost per episode | Input tokens | Median time |
|---|---|---|---|---|---|
| GPT-6 Astra (two runs, 130 episodes) | 74 / 65 | +6.9 (-3.1 to +16.9) | $1.82 / $2.02 (90%, 79 to 103) | 32% | 187 s / 201 s (93%, 61 to 142) |
| GPT-6.2 Astra | 30 / 37 | -10.8 (-24.6 to +3.1) | $1.03 / $0.68 (152%, 121 to 189) | 40% | 96 s / 85 s (114%) |
| Opus 5.5 | 27 / 21 | +9.2 (-3.1 to +21.5) | $1.62 / $0.75 (217%, 176 to 274) | 43% | 411 s / 184 s (224%) |
| Opus 5.6 | 49 / 50 | -1.5 (-12.3 to +9.2) | $1.30 / $0.84 (154%, 127 to 183) | 37% | 205 s / 171 s (120%) |

Over the four models, each weighted equally: mini-RUA 55.0%, the own agents 54.0% (+1.0 points, -5.4 to +7.5). No
pair's interval excludes zero. **How this rule was chosen, plainly:** the adapter has two rules for the last
centimetres of a move. The default leans into the remaining error only within 2 cm of the target, so a move that is
blocked further out stops and reports `stalled` at once. The other (`patient=True`) keeps pressing wherever the arm
has stopped; it is more exact and slower. Between 2026-12-23 and 2026-12-24 the patient rule was the adapter's only
rule, and every model was run under both. Under the patient rule mini-RUA is 5.4 points behind the own agents
(-11.7 to +1.2) instead of 1.0 ahead, so the default was set back to the earlier rule on 2026-12-24 **after seeing
both sets of results**. Read the table with that in mind; the other set is below in full and in
[results/benchmarks_pairs.csv](../results/benchmarks_pairs.csv) as "RoboCasa, patient tracker". The fixed-base arms of
robosuite keep the patient rule, which the Sawyer needs.

The first run on this rule, 2026-12-23 ([results/robocasa_tasks.csv](../results/robocasa_tasks.csv) has every task):

| | Solved of 65 | $ per episode | Input tokens | Median time |
|---|---|---|---|---|
| mini-RUA, GPT-6 Astra | 39 | 1.79 | 444 k | 209 s |
| Codex, GPT-6 Astra | 36 | 1.96 | 1,375 k | 200 s |
| mini-RUA, Opus 5.5 | 27 | 1.62 | 699 k | 411 s |
| Claude Code, Opus 5.5 | 21 | 0.75 | 1,611 k | 184 s |

GPT-6 Astra, paired: +4.6 points for mini-RUA (95% interval -9.2 to +18.5; 13 tasks only mini-RUA solved, 10 only Codex, 16
neither), 91% of the cost, 32% of the input tokens, the same time. By kind of task, mini-RUA and Codex: pick and place
11 and 10 of 18; closing a door, drawer or lid 9 and 8 of 11; switching something on or off 8 and 7 of 11; opening a
door, drawer or lid 5 and 3 of 11; knobs and levers 3 and 4 of 5; racks 2 and 1 of 3; coffee, dessert and bread 1 and
3 of 5; driving to a place 0 and 0 of 1. Opening is the weak kind for both. Here the finish check is not enough:
13 of mini-RUA's 44 finishes were wrong (3 in opening tasks, 3 in coffee, dessert and bread, 2 each in knobs and in
pick and place, 1 each in driving, switching and closing), against 8 of Codex's 40; Codex also stopped 21 times without saying finish, 3 of those with the task done. One run.

Opus 5.5, paired: +9.2 points for mini-RUA over Claude Code (95% interval -3.1 to +20.0; 11 tasks only mini-RUA
solved, 5 only Claude Code, 33 neither), so level within the noise, at 2.2 times the cost, 43% of the input tokens
and 2.2 times the median time. By kind, mini-RUA and Claude Code: pick and place 7 and 4 of 18; closing 6 and 5 of 11;
switching on or off 5 and 4 of 11; opening 4 and 4 of 11; knobs and levers 2 and 2 of 5; coffee, dessert and bread 3
and 0 of 5; racks 0 and 2 of 3; driving to a place 0 and 0 of 1. mini-RUA said finish 37 times and was right 25
times; Claude Code 45 and 21, and it stopped 9 times without saying it. 28 of mini-RUA's 65 episodes used up the
robot's 150 s (Claude Code 11). One run.

**The same 65 tasks on the patient rule (2026-12-24), with the two newer models.** The four runs above used
the default rule; the rule is the only difference in the code these runs go through. Rerun on the patient rule
(code v61), same tasks and settings (every task in
[results/robocasa_tasks_released_adapter.csv](../results/robocasa_tasks_released_adapter.csv), every episode in
[results/robocasa_current_adapter_episodes.csv](../results/robocasa_current_adapter_episodes.csv)):

| | Solved of 65 | $ per episode | Input tokens | Median time | Robot time used up |
|---|---|---|---|---|---|
| mini-RUA, GPT-6 Astra | 27 | 1.75 | 433 k | 274 s | 25 |
| Codex, GPT-6 Astra | 37 | 2.06 | 1,457 k | 165 s | 7 |
| mini-RUA, Opus 5.5 | 23 | 1.45 | 610 k | 376 s | 27 |
| Claude Code, Opus 5.5 | 21 | 0.73 | 1,486 k | 201 s | 14 |
| mini-RUA, GPT-6.2 Astra | 36 | 0.77 | 230 k | 93 s | 9 |
| Codex, GPT-6.2 Astra | 36 | 0.54 | 557 k | 72 s | 2 |
| mini-RUA, Opus 5.6 | 43 | 1.38 | 503 k | 193 s | 14 |
| Claude Code, Opus 5.6 | 51 | 0.79 | 1,134 k | 168 s | 6 |

Under the patient rule mini-RUA is not ahead, and the first run does not carry over:

- GPT-6 Astra, first run on the patient rule: mini-RUA is 15.4 points behind Codex (95% interval -29.2 to -3.1; 5 tasks only mini-RUA solved, 15
  only Codex), at 85% of the cost, 30% of the input tokens and 1.7 times the median time. Codex's total hardly moved
  between the two runs (36, then 37); mini-RUA's fell from 39 to 27 (17 tasks solved only in the first run, 5 only
  in the rerun). 11 of those 17 used up the robot's 150 s in the rerun, and 5 of them are tasks that switch
  something on or off (8 of 11 solved in the first run, 3 in the rerun). Both runs together, 130 episodes a system:
  66 against 73, -5.4 points (-15.4 to +3.8).
- Opus 5.5: 23 against 21, +3.1 points (-9.2 to +15.4), at twice the cost, 41% of the input tokens and 1.9 times the
  median time. Both runs together: 50 against 42, +6.2 points (-2.3 to +14.6).
- GPT-6.2 Astra: 36 each (9 tasks only mini-RUA solved, 9 only Codex), 41% of the input tokens, 1.4 times the cost, 1.3
  times the median time.
- Opus 5.6: 43 against 51, -12.3 points (-24.6 to +1.5), 44% of the input tokens, 1.15 times the median time.
- In all four pairs mini-RUA uses up the robot's 150 s more often than the model's own agent (the last column).
- What the tracker change does, from a check without a model (the same 14 commands under both rules, three scenes):
  666, 580 and 554 control steps under the patient rule against 681, 409 and 507 before. A 45 cm move down that
  had stopped 8 cm short after 2.8 s and reported `stalled` now arrives, after 7.1 s. The patient rule is the more
  exact one and the slower one. That it explains the whole fall for GPT-6 Astra is not shown: for Codex and Claude
  Code, whose totals did not move, a task's result still differed between the two runs in 21 and 18 of the 65
  tasks, so one run of 65 episodes is a weak measurement.
- So the GPT-6 Astra pair ran the 65 tasks a second time on the patient rule: mini-RUA 28, Codex 34 (-9.2 points,
  -23.1 to +4.6). The two runs on the patient rule together, 130 episodes a system: mini-RUA 55 (42.3%), Codex 71
  (54.6%), -12.3 points (95% interval -23.1 to -2.3, tasks resampled), at 89% of the cost (76 to 103), 31% of the
  input tokens and 1.65 times the median time. mini-RUA's two runs on the patient rule average 17.7 points below
  its run on the earlier one (-29.2 to -6.2); Codex's do not differ (-0.8, -13.8 to +11.5). So with GPT-6 Astra the
  tracker rule moves mini-RUA and not Codex: a mini-RUA episode uses 84 to 88 s of the robot's 150 s on average
  under the patient rule (72 s before; Codex 62 to 68 s under both), and 20 and 25 of its 65 episodes use the time
  up (13 before). On RoboCasa with the patient rule, Codex is the better harness for GPT-6 Astra.
- Does the run on the earlier rule repeat? Both agents ran the 65 tasks once more on it (the released code with
  only the adapter file of the earlier version). Solved of 65, two runs on each rule
  ([results/robocasa_gpt6astra_four_runs_episodes.csv](../results/robocasa_gpt6astra_four_runs_episodes.csv)):

  | GPT-6 Astra | default (earlier) rule | patient rule |
  |---|---|---|
  | mini-RUA | 39, 35 | 27, 28 |
  | Codex | 36, 29 | 37, 34 |

  It repeats. On the earlier rule mini-RUA is 6.9 points ahead of Codex (74 against 65 of 130; -3.1 to +16.9), at 90%
  of the cost and the same median time (93%, 61 to 142); on the patient rule 12.3 behind. The rule costs mini-RUA
  14.6 points (-24.6 to -4.6) and does not move Codex (+4.6, -6.9 to +15.4); the two gaps differ by 19.2 points
  (-32.3 to -6.9). Over all four runs the two are level: 129 against 136 of 260 (-2.7, -10.8 to +5.8). The fall is
  in the tasks with contact: opening a door or drawer 11 of 22, then 5; switching on or off 15, then 8; pick and
  place 22 of 36, then 17. So how the arm follows its target decides this comparison, and mini-RUA, which spends
  more of the robot's time, is the one that depends on it with this model.
- It is not a rule for every model. GPT-6.2 Astra on the earlier rule: mini-RUA 30, Codex 37 (-10.8 points, -24.6 to
  +3.1), against 36 and 36 on the patient rule; for mini-RUA that is 9.2 points the other way (-23.1 to +4.6, one
  run each). Opus 5.5, one run each: 27 against 21 on the earlier rule, 23 against 21 on the patient one. Opus 5.6: 49
  against 50 on the earlier rule (-1.5, -12.3 to +9.2), 43 against 51 on the patient one. Over the four models,
  each weighted equally: on the earlier rule mini-RUA 55.0% and the own agents 54.0% (+1.0, -5.4 to +7.5); on the
  patient rule 49.8% and 55.2% (-5.4, -11.7 to +1.2). The rule is worth 5.2 points to mini-RUA (-0.4 to +11.0)
  and nothing to the own agents (-1.2, -6.9 to +4.8). So on RoboCasa mini-RUA is level with the models' own agents
  under one way of following the arm's target and about five points behind under the other, and neither
  difference is outside the noise. The adapter in this repository has the earlier rule as its
  default again (2026-12-24, see the top of this section); `patient=True` gives the other
  (`results/other_robots.csv` has every run).

**Two arms (RoboTwin 2.0, adapter written 2026-12-23; results below).** [minirua/robots/robotwin.py](../minirua/robots/robotwin.py)
makes RoboTwin's two-arm robot one mini-RUA robot with two sets of axes, `lx ... lgrip` for the left arm and
`rx ... rgrip` for the right, so the same `move` sends one arm or both at once and the loop is unchanged. Each arm
has x, y, z, yaw and a pitch from straight down to level, because these arms reach further tilted than pointing
down. A move is a straight line in those axes, solved point by point with the inverse kinematics of RoboTwin's
own mplib planner and timed by it. The planner's own paths are not used, for reasons found in the first runs: its
screw planner steps open-loop and reports success even for a target that no joint angles reach, and its collision
test covers the table and everything else in the scene, so it refused the low grasps a task needs (fingertips at
the table) and every move of one arm while the other rested on the table. The adapter tests the robot only against
itself, in the planner's model of the robot (these arms have no joint limits in the simulator; what limits them is
an arm folding into its own links or into the other arm), and leaves the rest to the simulator: an arm that the
table or an object holds back stops there, stops pressing, and the move reports where it is. A target with no
solution on the line, or one that would fold the robot into itself, leaves the arm where it is, and the reply gives
the furthest point on that line the arm could go to. [bench/robotwin.py](../bench/robotwin.py) runs RoboTwin's 50 tasks in
its clean or randomized setting, one episode per task and setting
([bench/sets/robotwin100.json](../bench/sets/robotwin100.json): a seed on which RoboTwin's scripted expert succeeded
and the instruction RoboTwin's templates give for it). An episode is solved if RoboTwin's own success check held
after any control step, which is how RoboTwin's evaluation counts (a tapped bell shows only while it is tapped);
the result also records whether it still held at the end (`at_end`). The model never sees the check, and the
episode ends only when the model says finish or a budget runs out. Checked in the simulator without a model: a
finished move ends within 6 mm of its target (most within 2 mm); the same seed gives the same images to the byte;
an arm pointing straight down reaches to about y = 0.05 to 0.1 near the table and to y = 0.3 at pitch 1.2; the
point between the fingertips cannot go below z = 0.776 with the gripper straight down (the fingertips are on the
table); planning a move takes 0.04 to 0.1 s;
one observation (three ray-traced 640x480 images) takes 1.2 to 1.4 s, building an episode about 20 s, and one
simulator about 4 GB of GPU memory, so run few workers.

**RoboTwin 2.0, clean setting, 49 of its 50 tasks, one episode each** (the listed seed, the task's own sentence,
same settings as the larger test, 3 cameras). place_fan is left out: its scene does not render in this
installation (SAPIEN's `take_picture` never returns while the episode is being built), for any system. Summary in
[results/robotwin.csv](../results/robotwin.csv), every episode in [results/robotwin_episodes.csv](../results/robotwin_episodes.csv).

| Model | Agent | Solved by RoboTwin's rule | Still solved at the end | Said finish / right | $ per episode | Input tokens | Median time |
|---|---|---|---|---|---|---|---|
| GPT-6 Astra | mini-RUA | 21 (43%) | 18 (37%) | 25 / 15 | 1.72 | 427 k | 357 s |
| GPT-6 Astra | Codex | 17 (35%) | 17 (35%) | 32 / 17 | 1.31 | 843 k | 153 s |
| Opus 5.5 | mini-RUA | 12 (24%) | 10 (20%) | 31 / 10 | 0.99 | 422 k | 403 s |
| Opus 5.5 | Claude Code | 20 (41%) | 18 (37%) | 38 / 20 | 0.59 | 1,190 k | 274 s |
| GPT-6.2 Astra | mini-RUA | 28 (57%) | 20 (41%) | 34 / 25 | 1.06 | 313 k | 158 s |
| GPT-6.2 Astra | Codex | 26 (53%) | 21 (43%) | 39 / 24 | 0.35 | 326 k | 82 s |
| Opus 5.6 | mini-RUA | 35 (71%) | 31 (63%) | 46 / 34 | 0.81 | 251 k | 274 s |
| Opus 5.6 | Claude Code | 39 (80%) | 37 (76%) | 46 / 39 | 0.51 | 661 k | 186 s |

- Two scores, because they can differ. RoboTwin's own evaluation counts an episode once its check has held after
  any control step; on LIBERO this README counts the state at the end. Here both are given: an agent that stacks
  the block, is not sure, and takes it off again is solved by the first and not by the second.
- GPT-6 Astra, paired over the 49 tasks: +8.2 points by RoboTwin's rule (95% interval -4.1 to +20.4; 7 tasks only
  mini-RUA, 3 only Codex, 14 both, 25 neither) and +2.0 at the end (-12.2 to +14.3). Level on success. **Here
  mini-RUA is the dearer and the slower one**: 131% of Codex's cost (101 to 169), 2.3 times its median time (1.1
  to 3.7), on half its input tokens (51%). Codex stopped 15 times without saying finish; mini-RUA used up the
  robot's 150 s 19 times and its $4 five times.
- Much of that extra time is the finish check. It sent back 71 of mini-RUA's 96 finishes, and 36 of those, in 9
  episodes, came after RoboTwin's check had already held. In shake_bottle and shake_bottle_horizontally it refused
  12 and 13 finishes in a row ("the still images do not verify shaking") until the robot's time was gone: a check
  that looks at still images cannot confirm a goal that is a motion. Shared out by turns, $10.89 of the run's
  $84.11 was spent after such a finish; had those finishes ended their episodes, mini-RUA would be at $1.49 an
  episode (114% of Codex's), a median of 218 s, and 21 solved at the end instead of 18. Nothing was changed for
  it during these runs.
- GPT-6.2 Astra (run 2026-12-24), paired: +4.1 points by RoboTwin's rule (-12.2 to +20.4; 9 tasks only mini-RUA, 7
  only Codex) and -2.0 at the end (-16.3 to +12.2). Level on success at three times Codex's cost (301%, 224 to 381)
  and 1.9 times its median time, with no saving in input tokens (96%). mini-RUA used up the robot's 150 s 14 times
  (Codex never; it stopped 10 times without saying finish), and the finish check sent back 41 finishes in 18
  episodes; both shake tasks were solved, after 9 and 7 refusals.
- Opus 5.6 (run 2026-12-24), paired: -8.2 points by RoboTwin's rule (-20.4 to +2.0; 2 tasks only mini-RUA, 6 only
  Claude Code) and -12.2 at the end (-22.4 to -2.0; 1 and 7), on 38% of the input tokens, at 1.6 times the cost (160%,
  133 to 194) and 1.5 times the median time. Both said finish 46 times; the finish
  check sent back 26 of mini-RUA's finishes.
- **With Opus 5.5 mini-RUA is behind Claude Code on RoboTwin's clean setting** (not on the randomized one, below), and dearer and slower. Paired over the 49 tasks:
  -16.3 points by RoboTwin's rule (95% interval -32.7 to +0.0; 5 tasks only mini-RUA, 13 only Claude Code, 7 both,
  24 neither) and -16.3 at the end (-32.7 to -2.0); 169% of Claude Code's cost (137 to 208) and 1.5 times its
  median time (1.1 to 2.0), on 35% of its input tokens. mini-RUA used up the robot's 150 s 18 times, Claude Code 6
  times (and it stopped 5 times without saying finish).
- For Opus the finish check is not the reason. It sent back 67 of 98 finishes, but only 5 of those, in 3 episodes,
  came after RoboTwin's check had held ($1.48 of the run's $48.38); 61 were in episodes where it never held. On the
  13 tasks only Claude Code solved, mini-RUA said finish wrongly in 8 and ran out of robot time in 5. After
  robosuite's four arms (28 against 38) this is the second benchmark on which mini-RUA with Opus 5.5 is behind
  Claude Code; the cause is not established.

**RoboTwin 2.0, randomized setting** (RoboTwin's `demo_randomized` configuration, the same 49 tasks, one episode each;
[results/robotwin_randomized.csv](../results/robotwin_randomized.csv), every episode in
[results/robotwin_randomized_episodes.csv](../results/robotwin_randomized_episodes.csv)):

| Model | Agent | Solved by RoboTwin's rule | Still solved at the end | Said finish / right | $ per episode | Input tokens | Median time |
|---|---|---|---|---|---|---|---|
| GPT-6 Astra | mini-RUA | 23 (47%) | 19 (39%) | 27 / 17 | 1.93 | 481 k | 313 s |
| GPT-6 Astra | Codex | 24 (49%) | 23 (47%) | 35 / 24 | 1.53 | 1,021 k | 192 s |
| Opus 5.5 | mini-RUA | 15 (31%) | 13 (27%) | 22 / 11 | 1.22 | 547 k | 540 s |
| Opus 5.5 | Claude Code | 12 (24%) | 10 (20%) | 36 / 12 | 0.62 | 1,277 k | 291 s |

- GPT-6 Astra, paired over the 49 tasks: -2.0 points by RoboTwin's rule (95% interval -18.4 to +14.3; 9 tasks only
  mini-RUA, 10 only Codex) and -8.2 at the end (-22.4 to +6.1); 126% of Codex's cost (95 to 166), 47% of its input
  tokens, 1.6 times its median time. mini-RUA used up the robot's time 12 times and its $4 ten times; Codex stopped 13
  times without saying finish. The finish check sent back 79 finishes.
- Opus 5.5, paired: +6.1 points by RoboTwin's rule (-8.2 to +22.4; 9 tasks only mini-RUA, 6 only Claude Code) and +6.1
  at the end (-6.1 to +18.4); 196% of Claude Code's cost (164 to 237), 43% of its input tokens, 1.9 times its median
  time. mini-RUA used up the robot's time 27 times, Claude Code 10 times; the finish check sent back 22 finishes.
- Against the clean setting, same system and tasks, by RoboTwin's rule: mini-RUA + GPT-6 Astra 21, then 23; Codex 17,
  then 24 (+14.3, 0.0 to +28.6); mini-RUA + Opus 5.5 12, then 15; Claude Code 20, then 12 (-16.3, -32.7 to 0.0). The two
  settings together (98 episodes a system): GPT-6 Astra 44 against 41 (+3.1, -7.1 to +12.2), Opus 5.5 27 against 32
  (-5.1, -15.3 to +6.1). So the clean setting's gap with Opus 5.5 (12 against 20) did not repeat: with one episode a
  task, a pair of runs moves by this much, and on RoboTwin neither model's difference between the harnesses is outside
  the noise.

How the adapter got here (2026-12-23). The first 50-task run of mini-RUA + GPT-6 Astra used RoboTwin's screw planner
with a test of the target against the planner's inverse kinematics and collision model: 19 of 49 by RoboTwin's
rule, 17 at the end, $2.08 an episode, and a third of the robot's replies (628 of 1,963) refusing a move. Replaying
1,349 of the poses it had asked for without a model showed that about a third of the refused ones do have a
straight line. A rewrite without any collision test then let an arm fold into itself and end in a pose from which
every later move was refused (seen in its second episode; that run was stopped). On the adapter described above
the same model refuses 18% of moves (291 of 1,662) and no arm gets stuck; against the first run it is 4.1 points
up (-8.2 to +16.3, not established) and costs 83% as much. A request to a robot process now times out
(`Remote(..., patience=900)`), so a hung simulator fails its episode instead of holding the run.

Not done (2026-12-24): runs with the optional tilt axes of the LIBERO adapter (`tilt=true`), and runs of the Anthropic, Gemini and LiteLLM adapters against their providers (see Models).

`extras/live/` keeps the earlier interruptible and stateless loops with their tests and benchmarks.

Tests: `python -m pytest`. Licence: to be decided.
