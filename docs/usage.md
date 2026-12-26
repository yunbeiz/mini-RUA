# Using mini-RUA

The details behind the [README](../README.md): the loop and what plugs into it, writing a robot adapter, models and
their keys, the defaults of `minirua run`, and running the benchmarks.

## How it works

```python
def run(task, model, robot, hints="", turns=60):
    system = PROMPT.format(robot=robot.describe(), hints=hints)
    history, news = [], f"Task: {task}"
    for _ in range(turns):
        obs = robot.observe()                         # camera images and the robot's own state
        history.append(user(news, obs))
        reply = model.chat(trim(history), system)     # the whole conversation; old images are dropped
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

That is [minirua/agent.py](../minirua/agent.py) without its limits and logging. Three things plug into it:

| | Interface | Provided |
|---|---|---|
| **Model** | `chat(messages, system) -> str` | Bedrock, OpenAI and any Chat Completions server (vLLM, Ollama, OpenRouter), Anthropic, Gemini, LiteLLM |
| **Robot** | `describe()`, `observe()`, `act(command)`, `stop()` | LIBERO's Panda, any fixed-base arm of robosuite (Panda, UR5e, Sawyer, Kinova3 tried), RoboCasa's mobile Panda, RoboTwin 2.0's two arms, the toy world; anything in another process through the bridge |
| **Hints** | a string | whatever you know in advance: "the drawer handle must be gripped sideways" |

One episode, and one turn of a real one (the goal step is on by default, the finish check is a switch):

<p align="center"><img src="fig_harness.png" width="820" alt="The harness: task, goal step, the loop with model and robot, optional finish check, done; and one turn of a real episode"></p>

**The action interface is the robot's own.** The loop passes the model's JSON to `robot.act()` and returns a one-line result: `done`, `stalled: why`, `rejected: why` or `ended: why`. Which commands exist is up to the robot, which lists them in `describe()`. Only `{"finish": true}` belongs to the loop. So nothing here assumes an arm, a gripper, or any action space.

**Observations are what a real robot has**: `{"images": {camera: png}, "state": {...}}`, with as many cameras as the robot happens to have and its own proprioception. No object poses, for the model or for anyone analysing its runs: the only thing a benchmark runner takes from the simulator is its verdict on the final state, as a person watching a real robot would give it.

**Three optional pieces sit around the loop, one short file each.** The goal step is on by default in `minirua run`; the second look and memory are switches.

- *A second look at "finish"* ([minirua/check.py](../minirua/check.py)). The model that did the work tends to believe it worked. With `run(check=checker(model))`, a finish triggers one fresh call with no history, only the task and the current images. If that call finds something wrong, the reason goes back to the model and the loop continues.
- *What done will look like* ([minirua/spec.py](../minirua/spec.py)). With `run(spec=specifier(model))`, one call looks at the first images before anything moves and writes down which thing each word of the task names here, and where and in what state it has to end up. Those lines go under the task, for the model to work towards and for the second look to check against. `minirua run` does this by default (`--no-spec` skips it). It is worth having on where a task can be done almost right (a bowl on a plate, a thing in a basket): 7 to 11 points on the larger test below. It did nothing on T-40, where the limit is doing the task at all in the time.
- *Memory* ([minirua/memory.py](../minirua/memory.py)). After an episode the model reviews it: the task, what it was told about the robot, every reply with its result, and the camera images it saw. It writes down what would have made the episode go better, and the file is rewritten as at most eight general rules, which the next episode starts with. `minirua run --memory notes.md` does this around every run; whoever is watching can say whether the task was done, and that is the only thing the model learns from outside.

**A robot can live elsewhere.** Simulators rarely share a Python environment, and a real robot's adapter runs on its control PC. `minirua serve module:factory` answers one JSON line per request on stdin and stdout, and `Remote(command)` is the robot on the other end, so `--serve "ssh arm-pc python -m minirua serve my_robot:Arm"` works as well as a local virtualenv.

## Writing a robot adapter

Implement the four methods directly, or subclass the optional [Kit](../minirua/kit.py) and supply three functions. The kit then provides absolute and relative moves over any subset of named axes, limits, stall detection, `wait`, `look`, and the command list in `describe()`.

```python
from minirua import Kit

class Arm(Kit):
    axes = {"x": (0.2, 0.7), "y": (-0.4, 0.4), "z": (0.0, 0.5), "grip": (0, 1)}
    card = "Robot: ... Frame: ... Cameras: ... State: ..."      # in words, for the model

    def pose(self):         return {...}       # where every axis is now
    def drive(self, goal):  ...; return True   # one control step toward {axis: value}
    def images(self):       return {"front": png_bytes, "wrist": png_bytes}
```

[minirua/toy.py](../minirua/toy.py) is a complete example in pure Python; [minirua/robots/libero.py](../minirua/robots/libero.py) is the LIBERO adapter.

## Models

A model is anything with `chat(messages, system) -> str`. The adapters in [minirua/models](../minirua/models) need only `requests`, and the official APIs are reached directly, not only through Bedrock:

| Provider | `--model` or `select(...)` | Key, as an environment variable | API it speaks | How it was checked |
|---|---|---|---|---|
| OpenAI | `openai/<model>` | `OPENAI_API_KEY` | Chat Completions | Live, as the same code against the OpenAI-compatible endpoint that Bedrock serves (GPT-6 Astra). Against api.openai.com itself: offline tests only. |
| Anthropic | `anthropic/<model>` | `ANTHROPIC_API_KEY` | Messages | Offline tests only: requests and replies are held against the documented format. Not run against api.anthropic.com. |
| Google | `gemini/<model>` | `GEMINI_API_KEY` | generateContent | Offline tests only, against the documented format. Not run against Google's endpoint. |
| Moonshot (Kimi), Z.ai (GLM), DeepSeek, OpenRouter, or a model you host with vLLM or Ollama | `openai/<model>@<base URL>` | `OPENAI_API_KEY` holding that provider's key; none for a local server | Chat Completions | Live, with Kimi K2.5 on two endpoints. |
| Amazon Bedrock | `bedrock/gpt-6-astra`, `bedrock/opus-5.5`, `bedrock/kimi-k2.5` and the other short names in [bedrock.py](../minirua/models/bedrock.py), or `bedrock/<Bedrock model ID>` | `AWS_BEARER_TOKEN_BEDROCK` | Responses for OpenAI models, Converse for the others | Live. Every result below ran through it. |
| Anything LiteLLM knows | `litellm/<name>` (`pip install litellm`) | as LiteLLM wants | LiteLLM | Offline test only: the call is handed to LiteLLM as written. |

Every number in this README was measured through Bedrock. The Anthropic, Gemini and LiteLLM adapters, and the OpenAI
adapter against api.openai.com, are 26 to 47 lines each and are covered by offline tests of what they send and how they
read the reply; they have not been run against their providers, so treat a first run there as a check and report what breaks.

```bash
export OPENAI_API_KEY=...        # or ANTHROPIC_API_KEY, GEMINI_API_KEY, AWS_BEARER_TOKEN_BEDROCK
minirua run "put the cup on the shelf" --robot my_robot:Arm --model openai/gpt-6.2-astra
minirua run "..." --robot my_robot:Arm --model anthropic/claude-opus-5-6 --check          # also a second look at "finish"
minirua run "..." --robot my_robot:Arm --model "openai/<model>@https://<provider>/v1"     # any Chat Completions server
```

**Defaults (since 2026-12-25).** `minirua run` writes down the goal first (`--no-spec` skips that one call), keeps the
images of the last 16 to 32 turns in the conversation (`--images`, `--drop`), sends them as JPEG of quality 90
(`--jpeg 0` sends them as they come) and lets a reply use up to 16,384 output tokens, hidden thinking included
(`--max-tokens`). `--check` adds the second look at "finish"; it then also gets the robot's commands of the last 12
turns, for tasks that ask for a motion (`--check-moves`). A model that says finish too early (GPT-6 Astra in the
tables below) needs `--check`; the newer models gain little from it. Because an episode shorter than 32 turns is
never rewritten, every request is a cache hit on the one before. No provider's size limit is built in: when a
provider refuses a request as too large (three cameras at 768 px reached Bedrock's limit for GPT-6 Astra after 31
turns), the adapter sends it again with the images of fewer turns and keeps to that for the rest of the run; and when
a model allows fewer output tokens than 16,384 (Nova Pro on Bedrock: 10,000), the cap is lowered to the limit the refusal
names. The results below say which setting they were run with; everything in
[docs/results.md](results.md) (before 2026-12-25) kept the images of 4 to 8 turns as PNG, with a cap of 4,096
output tokens, and most of it had goal step and second look both on.

```python
select("openai/gpt-6-astra", effort="low")              # options: effort, max_tokens, timeout, key=..., price=(in, cached, out)
select("openai/qwen3-vl@http://localhost:8000/v1")      # a model you host yourself, no key
select("bedrock/kimi-k2.5")                             # images go as JPEG of quality 90, so that many turns of them fit a request
select("anthropic/claude-opus-5-6", jpeg=None)          # jpeg=None sends each image as it came
```

The model has to accept images. Every adapter logs latency, tokens and cost per call (cost when the model's price is in `PRICES`, or passed as `price=`), and the loop can stop at a budget. The conversation only grows, and images leave it only after 32 turns and then 16 turns at a time, so providers with a prompt cache serve most of each request from it.

## Benchmarks

`bench/` holds what is specific to a benchmark: choosing tasks, resetting, scoring, ground truth. Run it from the repository root, inside the simulator's own environment:

```bash
python -m bench.check --suite libero_10 --task 0                      # no model: look, move a little, score
python -m bench.run --model bedrock/gpt-6-astra --set d-dev-goal --out runs/dev
python -m bench.cli_agent --agent codex --model openai.gpt-6-astra --set t40-libero10 --out runs/codex
python -m bench.run --env robocasa --python /path/to/robocasa/venv/bin/python --suite atomic --tasks 0-9 \
       --model bedrock/gpt-6-astra --out runs/casa      # a simulator in its own environment, through the bridge
python -m bench.run --env robosuite --python /path/to/robosuite/venv/bin/python --suite UR5e --tasks 0-3 --inits 0-2 \
       --model bedrock/gpt-6-astra --out runs/ur5e      # another arm: the suite is the robot's name in robosuite
ROBOTWIN_ROOT=/path/to/RoboTwin python -m bench.run --env robotwin --python /path/to/robotwin/venv/bin/python \
       --suite clean --tasks 0-49 --workers 2 --model bedrock/gpt-6-astra --out runs/twin steps=2500   # two arms
python -m bench.summarize runs/dev runs/codex
# bench.run has the same defaults as `minirua run` for images; the goal step and the second look are named
# explicitly (--spec MODEL, --check MODEL). The tables before 2026-12-25 were run with --images 4 --jpeg 0 --max-tokens 4096 --check-moves 0.
python -m bench.reflect runs/dev --model bedrock/gpt-6-astra --memory memory/astra.md   # the model reviews its own episodes
python -m bench.run --model bedrock/gpt-6-astra --set t40-libero10 --out runs/t40 \
       --memory memory/astra.md --check bedrock/gpt-6-astra                             # frozen memory, checked finish
python -m bench.run --model bedrock/gpt-6-astra --set t40-libero10 --out runs/spec \
       --spec bedrock/gpt-6-astra --check bedrock/gpt-6-astra    # write down the goal first, check the finish against it
python -m bench.run --model bedrock/gpt-6-astra --suite libero_max --tasks 0-199 --out runs/max   # LIBERO-MAX cases by index into LIBERO_MAX_CASES
bash bench/stream.sh runs/stream memory/robot.md bedrock/gpt-6-astra t40-libero10 -- size=768   # memory written during the test itself
```

The agent gets RGB images and proprioception and nothing else: there is no switch that hands it simulator ground truth, and the robot's description holds facts about the robot only, no tips worked out from simulator state. The instruction is the benchmark's own sentence. `rule=` says what else every agent is told about scoring: `none` (the default) nothing, `general` the benchmark's scoring rule in words as a hint (for LIBERO: where a thing's centre must end up), `task` what this task's own file counts as done, read from its goal and stated without naming any object or giving any position. `python -m bench.goals --set ...` prints that text and `python -m bench.specs --set ... --model ...` prints what the harness itself would write from the first images. An episode ends when the agent says finish or a budget runs out, and success is the benchmark's check on the state it leaves behind; `stop_at_success=true` restores the standard LIBERO convention of stopping at the first success. `bench.cli_agent` gives Claude Code and Codex the same robot through a two-command CLI, as a baseline. Episode lists are in [bench/sets/episodes.json](../bench/sets/episodes.json).
