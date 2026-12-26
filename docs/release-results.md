# Results with the release setting

All 28 pairs of model and benchmark behind the figures in the [README](../README.md) and the
[blog post](https://yunbeizhang.github.io/mini-rua/), the reading of them, and the table of fourteen models. Runs of 2026-12-24 to 2026-12-26. What was measured before, with other settings, is in
[results.md](results.md).


What is compared: a model inside its default harness, its maker's own terminal agent (Codex for GPT models, Claude Code
for Claude models),
and the same model inside mini-RUA, on the same episodes and through the same robot adapter. The model gets RGB images
and the robot's own state and nothing else. Nothing ends an episode for it: it has to say finish, and the benchmark then
checks the final state. One run per episode; intervals are 95%, from resampling the paired episodes.

**The release setting (runs of 2026-12-25).** `minirua run` as it comes: the goal written down first, the images of
the last 16 to 32 turns kept, no second look. GPT-6 Astra is run with the second look as well (`--check`): without it
it says finish too early (229 of the 400 LIBERO episodes instead of 277).

<p align="center"><img src="fig_overview.png" width="760" alt="Per benchmark, success rate against cost per episode on a log scale: each model in its default harness and in mini-RUA"></p>

<!-- release table: made by results/scripts/release_pairs.py --libero-as-one -->
| Benchmark | Model | Episodes | Solved: mini-RUA / own agent | Difference, points | Cost, % of own agent's | Median time, % |
|---|---|---|---|---|---|---|
| LIBERO | GPT-6 Astra + check | 2000 | 1430 / 1272 | +7.9 (+5.7 to +10.2) | 82 (79 to 85) | 115 (110 to 121) |
|  | GPT-6.2 Astra | 2000 | 1584 / 1561 | +1.2 (-1.0 to +3.2) | 89 (85 to 93) | 110 (107 to 112) |
|  | Opus 5.5 | 2000 | 979 / 849 | +6.5 (+4.1 to +9.0) | 83 (80 to 87) | 90 (84 to 98) |
|  | Opus 5.6 | 2000 | 1871 / 1864 | +0.3 (-0.8 to +1.5) | 101 (97 to 105) | 126 (122 to 129) |
| LIBERO-Plus, 100 sampled | GPT-6 Astra + check | 100 | 73 / 68 | +5.0 (-5.0 to +15.0) | 79 (67 to 91) | 112 (91 to 131) |
|  | GPT-6.2 Astra | 100 | 77 / 80 | -3.0 (-11.0 to +5.0) | 91 (72 to 111) | 123 (108 to 141) |
|  | Opus 5.5 | 100 | 44 / 41 | +3.0 (-7.0 to +13.0) | 94 (82 to 109) | 101 (79 to 151) |
|  | Opus 5.6 | 100 | 95 / 94 | +1.0 (-5.0 to +7.0) | 107 (85 to 134) | 135 (127 to 152) |
| LIBERO-PRO, 100 sampled | GPT-6 Astra + check | 100 | 72 / 57 | +15.0 (+5.0 to +25.0) | 82 (68 to 98) | 98 (83 to 125) |
|  | GPT-6.2 Astra | 100 | 72 / 74 | -2.0 (-12.0 to +7.0) | 78 (64 to 93) | 97 (86 to 114) |
|  | Opus 5.5 | 100 | 43 / 45 | -2.0 (-13.0 to +9.0) | 83 (73 to 96) | 103 (69 to 152) |
|  | Opus 5.6 | 100 | 91 / 89 | +2.0 (-4.0 to +9.0) | 107 (89 to 125) | 132 (115 to 153) |
| LIBERO-MAX Lite, 200 cases | GPT-6 Astra + check | 200 | 142 / 105 | +18.5 (+11.0 to +25.5) | 72 (61 to 84) | 166 (138 to 191) |
|  | GPT-6.2 Astra | 200 | 148 / 153 | -2.5 (-9.5 to +4.5) | 83 (71 to 97) | 153 (134 to 174) |
|  | Opus 5.5 | 200 | 96 / 81 | +7.5 (-0.5 to +15.5) | 90 (81 to 100) | 121 (94 to 148) |
|  | Opus 5.6 | 200 | 183 / 183 | 0.0 (-3.5 to +3.5) | 90 (77 to 103) | 142 (132 to 162) |
| robosuite, four arms | GPT-6 Astra + check | 48 | 45 / 40 | +10.4 (+2.1 to +20.8) | 92 (70 to 117) | 112 (87 to 167) |
|  | GPT-6.2 Astra | 48 | 41 / 42 | -2.1 (-14.6 to +10.4) | 120 (85 to 158) | 69 (53 to 97) |
|  | Opus 5.5 | 48 | 30 / 38 | -16.7 (-29.2 to -4.2) | 135 (99 to 182) | 126 (73 to 255) |
|  | Opus 5.6 | 48 | 47 / 47 | 0.0 (0.0 to 0.0) | 108 (95 to 123) | 137 (107 to 171) |
| RoboCasa, 65 tasks | GPT-6 Astra + check | 65 | 32 / 32.5 | -0.8 (-14.6 to +13.1) | 91 (76 to 107) | 97 (62 to 193) |
|  | GPT-6.2 Astra | 65 | 31 / 37 | -9.2 (-23.1 to +4.6) | 101 (79 to 128) | 119 (78 to 144) |
|  | Opus 5.5 | 65 | 18 / 21 | -4.6 (-16.9 to +7.7) | 151 (116 to 198) | 164 (93 to 284) |
|  | Opus 5.6 | 65 | 50 / 50 | 0.0 (-12.3 to +12.3) | 117 (96 to 139) | 128 (99 to 212) |
| RoboTwin 2.0, clean | GPT-6 Astra + check | 49 | 27 / 17 | +20.4 (+6.1 to +34.7) | 109 (79 to 143) | 132 (98 to 273) |
|  | GPT-6.2 Astra | 49 | 26 / 26 | 0.0 (-12.2 to +12.2) | 144 (93 to 201) | 112 (81 to 150) |
|  | Opus 5.5 | 49 | 15 / 20 | -10.2 (-24.5 to +4.1) | 120 (100 to 144) | 129 (91 to 193) |
|  | Opus 5.6 | 49 | 37 / 39 | -4.1 (-14.3 to +6.1) | 92 (79 to 107) | 97 (87 to 147) |

LIBERO is its whole test set, 2,000 episodes, for every model. Its
two parts separately, the 400 episodes that the parts of the harness were developed on and the other 1,600, which were
not looked at while choosing them:

<!-- made by results/scripts/release_pairs.py -->
| Benchmark | Model | Episodes | Solved: mini-RUA / own agent | Difference, points | Cost, % of own agent's | Median time, % |
|---|---|---|---|---|---|---|
| LIBERO, 400 episodes | GPT-6 Astra + check | 400 | 277 / 259 | +4.5 (-0.5 to +9.5) | 89 (82 to 96) | 130 (113 to 149) |
|  | GPT-6.2 Astra | 400 | 305 / 311 | -1.5 (-6.0 to +3.0) | 103 (93 to 113) | 102 (95 to 112) |
|  | Opus 5.5 | 400 | 207 / 175 | +8.0 (+2.8 to +13.2) | 80 (74 to 87) | 88 (71 to 104) |
|  | Opus 5.6 | 400 | 376 / 377 | -0.3 (-2.7 to +2.2) | 103 (94 to 113) | 125 (117 to 133) |
| LIBERO, the other 1,600 episodes | GPT-6 Astra + check | 1600 | 1153 / 1013 | +8.7 (+6.2 to +11.3) | 81 (77 to 84) | 111 (106 to 118) |
|  | GPT-6.2 Astra | 1600 | 1279 / 1250 | +1.8 (-0.5 to +4.1) | 86 (81 to 90) | 112 (109 to 115) |
|  | Opus 5.5 | 1600 | 772 / 674 | +6.1 (+3.3 to +8.9) | 84 (81 to 88) | 91 (84 to 101) |
|  | Opus 5.6 | 1600 | 1495 / 1487 | +0.5 (-0.8 to +1.8) | 100 (96 to 105) | 126 (122 to 130) |

The 400-episode LIBERO rows of GPT-6.2 Astra and Opus 5.5 were run on 2026-12-24 with a reply cap of 4,096 output tokens, which no
call of theirs reached; every other row has the cap of 16,384. GPT-6 Astra and Opus 5.5 are on initial states 1 to 10 of
every LIBERO task, the two newer models on 0 to 9; the other 1,600 episodes are the remaining initial states of the same 40 tasks (0 and
11 to 49, or 10 to 49; the two newer models' were run on 2026-12-26). RoboTwin is scored by its own rule (its check held after some control step). On RoboCasa, Codex with GPT-6
Astra had run twice, and its two runs are averaged per task (hence the half). Three of GPT-6 Astra's 1,600 episodes
were started twice by mistake, by two sessions writing to one folder; the run that was started first counts, and in all
three the two runs agree on whether the episode was solved.
Per-episode rows: [results/release_setting_episodes.csv](../results/release_setting_episodes.csv); the tables are made by
[results/scripts/release_pairs.py](../results/scripts/release_pairs.py), the figure by [docs/make_figures.py](make_figures.py).

**What these runs support, and what they do not** (28 pairs of model and benchmark, LIBERO counted once; each model
pooled over its benchmarks in [results/release_setting_by_model.csv](../results/release_setting_by_model.csv): 2,562
episodes a model, 2,000 of them LIBERO's).

- *About as many episodes solved as the model's own agent, and more with two of the four models.* One pair is clearly
  behind (Opus 5.5 on the robosuite arms, 30 against 38 of 48) and six are clearly ahead
  (GPT-6 Astra with the second look on LIBERO, LIBERO-PRO, LIBERO-MAX, the robosuite arms and RoboTwin; Opus 5.5 on LIBERO);
  in the other 21 the interval includes zero. Pooled: GPT-6 Astra +9.0 (+7.0 to +10.9) points, Opus 5.5 +5.1 (+2.9 to +7.2), Opus 5.6 +0.3 (-0.8 to +1.4), GPT-6.2 Astra +0.2 (-1.6 to +2.0).
  These pooled numbers are mostly LIBERO's, which is 2,000 of each model's 2,562 episodes. With the seven benchmarks
  weighted equally: GPT-6 Astra +10.9 (+7.1 to +14.9), GPT-6.2 Astra -2.5 (-6.1 to +1.3), Opus 5.5 -2.4 (-6.5 to +1.8), Opus 5.6 -0.1 (-2.7 to +2.4).
  Opus 5.5 is ahead on LIBERO and LIBERO-MAX, level on LIBERO-Plus and LIBERO-PRO, behind on the three other robots.
  GPT-6.2 Astra is above Codex on LIBERO and at or below it on the other six,
  never outside the interval.
- *Cheaper for some models, not for all.* Cost is 72 to 151% of the own agent's and lower in 16 of the 28 pairs. Pooled:
  GPT-6 Astra 82% (79 to 85), Opus 5.5 87% (84 to 90), GPT-6.2 Astra 90% (86 to 93), Opus 5.6 101% (97 to 105). On
  LIBERO and its three harder relatives mini-RUA is cheaper in 13 of 16 pairs; on the other robots (robosuite arms,
  RoboCasa, RoboTwin) in 3 of 12, and Opus 5.5 costs half as much again as Claude Code on RoboCasa.
- *Not faster.* The median time per episode is 69 to 166% of the own agent's and shorter in 6 of the 28 pairs.
- *Fewer input tokens in every pair* (39 to 96%). That is not the same as cheaper: an agent CLI's input is almost all
  cache reads ([docs/results.md](results.md), "Why fewer tokens is not less money").
- *One model needs a switch.* GPT-6 Astra says finish too early without the second look; the other three were run with
  the defaults. Which side of that line a new model falls on has to be tried.
- *What was not measured.* Everything here is simulation, one run per episode, through robot adapters written for this
  project, with each maker's agent at its default settings driving the same adapter from a shell. No real robot yet.

**Fourteen models in the same loop** (the release setting; LIBERO, tasks 0 to 9 of each of the four suites, initial
state 1: 40 episodes a model, one run; [results/model_table_release.csv](../results/model_table_release.csv)). Nothing was
changed per model except what the note says.

| Model | Solved of 40 | Object / Spatial / Goal / LIBERO-10 | Said finish (right) | $ per episode | Median time | Note |
|---|---|---|---|---|---|---|
| Opus 5.6 | 38 | 10 / 9 / 10 / 9 | 40 (38) | 0.39 | 84 s |  |
| Sonnet 5.6 | 36 | 10 / 10 / 8 / 8 | 40 (36) | 0.38 | 191 s |  |
| GPT-6.2 Astra | 31 | 10 / 10 / 7 / 4 | 36 (31) | 0.45 | 53 s |  |
| GPT-6 Astra | 31 | 10 / 7 / 7 / 7 | 33 (30) | 1.13 | 108 s | with the finish check |
| Fable 5.2 | 26 | 9 / 7 / 5 / 5 | 31 (26) | 1.55 | 282 s | 4 episodes used up the $4 budget |
| GPT-6.2 Sol | 24 | 9 / 5 / 6 / 4 | 34 (24) | 0.24 | 102 s |  |
| Opus 5.5 | 18 | 7 / 4 / 3 / 4 | 27 (18) | 0.86 | 271 s |  |
| GPT-6.1 Terra | 8 | 4 / 0 / 3 / 1 | 39 (8) | 0.05 | 114 s |  |
| Grok 4.7 | 3 | 2 / 0 / 0 / 1 | 1 (1) | 3.82 | 753 s | 31 episodes used up the $4 budget |
| Haiku 5.5 | 2 | 2 / 0 / 0 / 0 | 39 (2) | 0.02 | 152 s |  |
| Gemma 3 27B | 0 | 0 / 0 / 0 / 0 | 37 (0) | 0.02 | 87 s | images of 6 to 12 turns |
| Qwen3-VL 235B | 0 | 0 / 0 / 0 / 0 | 20 (0) | 0.35 | 381 s | images of 6 to 12 turns |
| Kimi K2.5 | 0 | 0 / 0 / 0 / 0 | 18 (0) | 1.25 | 807 s | images of 6 to 12 turns |
| Nova Pro | 0 | 0 / 0 / 0 / 0 | 22 (0) | 1.85 | 212 s | reply cap 8,192; 14 episodes used up the $4 budget |

GPT-6 Astra is run with the second look. Kimi, Qwen and Gemma keep the images of 6 to 12 turns, because Bedrock caps
their requests at about 4 MB. The seven models from GPT-6.1 Terra down do not get these tasks done in this loop: most
say finish and are wrong, Grok and Nova spend the budget first. Grok, Qwen and Kimi did no better inside their makers'
own terminal agents on 20 of these episodes ([docs/results.md](results.md)).

## Reproducing the numbers

```bash
# one LIBERO suite as in the tables, in LIBERO's own environment (more in docs/usage.md)
python -m bench.run --model bedrock/gpt-6-astra --spec bedrock/gpt-6-astra --check bedrock/gpt-6-astra \
       --suite libero_10 --tasks 0-9 --inits 1-10 --turns 100 --budget 4 --seconds 1500 --out runs/mine steps=3000 size=768
python -m bench.cli_agent --agent codex --model openai.gpt-6-astra --effort low \
       --suite libero_10 --tasks 0-9 --inits 1-10 --out runs/codex steps=3000 size=768     # the same episodes in Codex

python results/scripts/release_pairs.py --libero-as-one   # the table of 28 pairs, from results/release_setting_episodes.csv
python results/scripts/release_pairs.py --by-model        # each model over all of its benchmarks
python docs/make_figures.py                               # the five figures
node docs/video/film.js scene B harness.mp4               # the clip of the harness (docs/video/index.html, filmed frame by frame)
```

Every episode behind the figures is a row in
[results/release_setting_episodes.csv](../results/release_setting_episodes.csv) (20,561 rows). The five figures
([LIBERO](fig_headline.png), [every benchmark](fig_overview.png), [each model](fig_pooled.png),
[the harness](fig_harness.png), [what each part adds](fig_components.png)) are drawn by [make_figures.py](make_figures.py).
