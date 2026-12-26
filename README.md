# mini-RUA

**A minimal robot-use agent: one model, one conversation, one loop of 100 lines.**

A general-purpose model looks at a robot's camera images and drives the robot with short JSON commands. mini-RUA is a
simple, universal harness around that idea: any vision model, any robot, one loop. Because the harness is the same for
every model, models can be compared inside it. Against each model's default harness (Codex, Claude Code) it solves about
as many episodes, for 82% to 101% of the cost. It is to robots what
[mini-SWE-agent](https://github.com/SWE-agent/mini-swe-agent) is to code: small enough to read in one sitting, and a
baseline to start from before building anything more elaborate.

[Blog post](https://yunbeizhang.github.io/mini-rua/) · [All results](docs/release-results.md) · [Usage](docs/usage.md)

<p align="center"><img src="docs/harness.gif" width="820" alt="The harness at work on one episode: the task, the goal step, seven turns of the loop between model and robot, and the end"></p>

All of mini-RUA on one real episode (Opus 5.6 on LIBERO: 7 turns, 46 seconds, $0.13). The images and replies are the
episode's own. A larger copy is in the [blog post](https://yunbeizhang.github.io/mini-rua/).

## Results

We compare each model in mini-RUA with the same model in its default harness, its maker's own agent: Codex for GPT
models, Claude Code for Opus. Same episodes, same robot adapter. The model gets RGB images and the robot's own state,
nothing else, and has to say by itself when it is done.

<p align="center"><img src="docs/fig_headline.png" width="760" alt="LIBERO's test set: success rate against cost per episode on a log scale, each model in its default harness and in mini-RUA"></p>

**Figure 1.** LIBERO's test set: success rate against cost per episode (log scale). Each model is two circles, open in
its default harness and blue in mini-RUA, on the same episodes. Up and to the left is better. The test set is 2,000 episodes (40
tasks, 50 initial states each), and every model ran all of them in both harnesses.

<p align="center"><img src="docs/fig_overview.png" width="820" alt="Seven panels, one per benchmark: success rate against cost per episode on a log scale, each model in its default harness and in mini-RUA"></p>

**Figure 2.** Every benchmark, one panel each, all with the same axes, drawn as Figure 1. n is the number of episodes.
Seven benchmarks, four models, 28 pairs.

- **About as many episodes solved.** In 21 of the 28 pairs the difference is within the noise. mini-RUA is clearly
  ahead in 6 and clearly behind in 1 (Opus 5.5 on the robosuite arms).
- **A little cheaper with most models.** Cost per episode is 72% to 151% of the default harness's, and lower in 16 of the 28
  pairs: in 13 of 16 on LIBERO and its harder variants, in 3 of 12 on the other robots.
- **Not faster.** The median time per episode is shorter in only 6 of the 28 pairs.

Each model over all of its benchmarks:

<p align="center"><img src="docs/fig_pooled.png" width="820" alt="Per model, over all of its benchmarks: success rate and cost per episode, the default harness beside mini-RUA"></p>

**Figure 3.** Each model over every episode it ran in both harnesses: success rate on the left, cost per episode on the
right. Grey is the default harness, blue is mini-RUA; the difference is written above each pair.

| Model | Episodes | Solved: mini-RUA / own agent | Difference, points | Cost, % of own agent's |
|---|---|---|---|---|
| GPT-6 Astra | 2,562 | 71.1% / 62.1% | +9.0 | 82 |
| Opus 5.5 | 2,562 | 47.8% / 42.7% | +5.1 | 87 |
| Opus 5.6 | 2,562 | 92.7% / 92.3% | +0.3 | 101 |
| GPT-6.2 Astra | 2,562 | 77.2% / 77.0% | +0.2 | 90 |

Two caveats. LIBERO is 2,000 of each model's 2,562 episodes, so these numbers are mostly
LIBERO's. With the seven benchmarks weighted equally the differences are
+10.9 (GPT-6 Astra), -2.5 (GPT-6.2 Astra), -2.4 (Opus 5.5), -0.1 (Opus 5.6) points, and Opus 5.5 is behind
on the three other robots. GPT-6 Astra is run with mini-RUA's optional finish check, the other three with the defaults.
Intervals for every pair are in [docs/release-results.md](docs/release-results.md).

The same loop also ran fourteen models on the same 40 LIBERO episodes, with nothing changed per model: from 38 of 40
solved (Opus 5.6) down to none. That table, all 28 pairs and the per-episode data are in
[docs/release-results.md](docs/release-results.md).

## The whole harness

<p align="center"><img src="docs/fig_harness.png" width="820" alt="The harness: task, goal step, the loop with model and robot, optional finish check, done; and one turn of a real episode"></p>

**Figure 4.** Top: all of mini-RUA. Blue is what the harness adds; the model and the robot are yours. Bottom: one turn
of a real LIBERO episode: the two images and the state the model was sent, its reply, and the robot's answer.

The loop is [minirua/agent.py](minirua/agent.py). Without its limits and logging:

```python
def run(task, model, robot, hints="", turns=60):
    system = PROMPT.format(robot=robot.describe(), hints=hints)
    history, news = [], f"Task: {task}"
    for _ in range(turns):
        obs = robot.observe()                         # camera images and the robot's own state
        history.append(user(news, obs))
        reply = model.chat(trim(history), system)     # the whole conversation
        history.append(assistant(reply))
        results = []
        for command in commands(reply):               # one JSON object, or an array of them
            if "finish" in command:
                return "finished"
            results.append(robot.act(command))        # handed over as is
            if not results[-1].startswith("done"):
                break                                 # stop at the first failure and tell the model
        news = "Result: " + "; ".join(results)
    return "turn_limit"
```

Three things plug into it:

| | Interface | Comes with |
|---|---|---|
| **Model** | `chat(messages, system) -> str` | OpenAI and any Chat Completions server, Anthropic, Gemini, Amazon Bedrock, LiteLLM |
| **Robot** | `describe()`, `observe()`, `act(command)`, `stop()` | LIBERO, four robosuite arms, RoboCasa, RoboTwin 2.0, a toy world |
| **Hints** | a string | whatever you know in advance |

The commands are the robot's own: the loop passes the model's JSON to `robot.act()` and gives back a one-line result.
Only `{"finish": true}` belongs to the loop, so nothing assumes an arm, a gripper or an action space.

Two short files sit around the loop. The **goal step** ([spec.py](minirua/spec.py), on by default) is one call before
the first move: from the first images it writes down which thing each word of the task names and what done will look
like. The **finish check** ([check.py](minirua/check.py), `--check`) is a second look when the model says finish: a
fresh call with only the task and the current images.

## What each part adds

<p align="center"><img src="docs/fig_components.png" width="820" alt="GPT-6 Astra on 400 LIBERO episodes: success rate, cost and median time for Codex and for mini-RUA with one part added per row"></p>

**Figure 5.** One model, GPT-6 Astra, on 400 LIBERO episodes. The first row is the model in Codex, its default harness;
each later row adds one part to mini-RUA. Success rate is blue (higher is better); cost is red and time is green (lower
is better).

The loop alone is cheap and fast but solves 54.5% against Codex's 64.8%. The finish check and the goal step add about
six points each, and the released setting ends at 69.2% for 89% of Codex's cost. It takes longer: a median of 137 s
against 105 s. Figure 5 uses 400 of LIBERO's 2,000 test episodes, the first ten initial states of every task: every
setting had to be run on the same episodes, and these are the ones we looked at while choosing the parts. On the other
1,600 episodes, run only after the setting was fixed, the released setting solves 72.1% against Codex's 63.3%.

Models differ in what they need. GPT-6 Astra says finish too early without the finish check (57.2% instead of 69.2%).
With the newer models the check adds little (GPT-6.2 Astra +2.0 points, Opus 5.6 +0.5), which is why it is a switch
and not a default. The goal step adds 3.5 to 8.8 points with each of the four.

## What we learned

- **Write the goal down first.** One call before the first move that says what done will look like added 3.5 to 8.8
  points with each of the four models.
- **Saying "done" is the hard part.** In the plain loop GPT-6 Astra said finish too early in 118 of 400 episodes; the
  finish check brought that to 85. The two newest models hardly need it (+0.5 to +2.0 points), so it is a switch.
- **Never rewrite the conversation.** Prompt caches match exact prefixes. Dropping old images read fewer tokens and
  cost more: re-reading after each cut was 12% to 31% of the bill. The loop now only appends.
- **Leave room to think.** Hidden reasoning counts toward the reply limit; a limit of 4,096 tokens cost Opus 5.6 one
  whole task (0 of 10 solved, 6 of 10 with 16,384).
- **Let the robot define its own commands.** The loop owns only `{"finish": true}`, so the same 100 lines drive one arm,
  four other arms, a mobile manipulator and a two-arm robot.

More on each in the [blog post](https://yunbeizhang.github.io/mini-rua/#lessons).

## Try it

```bash
pip install -e .
minirua demo                                  # a built-in toy world and a scripted model: no key, no simulator
minirua demo --model openai/gpt-6-astra       # the same world, driven by a real model from its image
```

```python
from minirua import run
from minirua.models import select
from minirua.toy import Toy

robot = Toy()
print(run(robot.task, select("bedrock/opus-5.5"), robot, trace="my-run"))   # "finished"
```

On your own robot:

```bash
export OPENAI_API_KEY=...        # or ANTHROPIC_API_KEY, GEMINI_API_KEY, AWS_BEARER_TOKEN_BEDROCK
minirua run "put the cup on the shelf" --robot my_robot:Arm --model openai/gpt-6.2-astra
minirua run "put the cup on the shelf" --robot my_robot:Arm --model anthropic/claude-opus-5-6 --check
```

## Your own robot

Implement the four methods, or subclass the optional [Kit](minirua/kit.py) and supply three functions. The kit then
provides moves over any named axes, limits, stall detection and the command list.

```python
from minirua import Kit

class Arm(Kit):
    axes = {"x": (0.2, 0.7), "y": (-0.4, 0.4), "z": (0.0, 0.5), "grip": (0, 1)}
    card = "Robot: ... Frame: ... Cameras: ... State: ..."      # in words, for the model

    def pose(self):         return {...}       # where every axis is now
    def drive(self, goal):  ...; return True   # one control step toward {axis: value}
    def images(self):       return {"front": png_bytes, "wrist": png_bytes}
```

[minirua/toy.py](minirua/toy.py) is a complete example in pure Python, and
[minirua/robots/libero.py](minirua/robots/libero.py) is the LIBERO adapter. A robot can live in another process or on
another machine: `minirua serve module:factory` answers JSON lines, and `--serve "ssh arm-pc ..."` talks to it. Models,
keys, the defaults of `minirua run` and the benchmark commands are in [docs/usage.md](docs/usage.md).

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
[results/release_setting_episodes.csv](results/release_setting_episodes.csv) (20,561 rows).

## What this is not

- **Not tested on a real robot yet.** Everything is simulation, one run per episode, through robot adapters written
  for this project.
- **Not faster** than the models' own agents, and not cheaper for every model.
- **Not a harness for every model.** Of fourteen models tried in the same loop, seven do not get these tasks done
  ([docs/release-results.md](docs/release-results.md)).
- **Checked through Amazon Bedrock only.** The OpenAI, Anthropic, Gemini and LiteLLM adapters are covered by offline
  tests of what they send and read; treat a first run against those APIs as a check.

Results from before the release setting, with other settings, are in [docs/results.md](docs/results.md).

## License

[MIT](LICENSE)

## Citation

```bibtex
@misc{zhang2026minirua,
  title  = {mini-RUA: A Minimal Robot-Use Agent},
  author = {Zhang, Yunbei},
  year   = {2026},
  url    = {https://github.com/yunbeiz/mini-RUA}
}
```
