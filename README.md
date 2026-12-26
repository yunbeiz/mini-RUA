<h1 align="center">mini-RUA</h1>

<p align="center"><b>A minimal harness for robot-use agents: one model, one conversation, one loop of 100 lines.</b></p>

<p align="center">
  📝 <a href="https://yunbeizhang.github.io/mini-rua/">Blog post</a> &nbsp;·&nbsp;
  📊 <a href="docs/release-results.md">All results</a> &nbsp;·&nbsp;
  📖 <a href="docs/usage.md">Usage</a> &nbsp;·&nbsp;
  ⚖️ <a href="LICENSE">MIT license</a>
</p>

A robot-use agent is a general-purpose model that looks through a robot's cameras and drives the robot with short JSON
commands. Today each model comes with its maker's own harness (GPT models in Codex, Claude models in Claude Code), so
when two models differ it is hard to tell the model from the harness around it. mini-RUA is one small harness for all of
them: any LLM that takes images, any robot, one loop. Every model runs in the same 100 lines, so models can be compared
on equal terms, and the code is short enough to read in one sitting and easy to change. It is to robots what
[mini-SWE-agent](https://github.com/SWE-agent/mini-swe-agent) is to code.

<p align="center"><img src="docs/harness.gif" width="820" alt="The harness at work on one episode: the task, the goal step, seven turns of the loop between model and robot, and the end"></p>
<p align="center"><sub>All of mini-RUA on one real episode: Opus 5.6 on LIBERO, 7 turns, 46 seconds, $0.13.</sub></p>

## The harness

The whole agent is [minirua/agent.py](minirua/agent.py). Without its limits and logging:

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

| Plug in | Interface | Comes with |
|---|---|---|
| **Model** | `chat(messages, system) -> str` | OpenAI and any Chat Completions server, Anthropic, Gemini, Amazon Bedrock, LiteLLM |
| **Robot** | `describe()`, `observe()`, `act(command)`, `stop()` | LIBERO, four robosuite arms, RoboCasa, RoboTwin 2.0, a toy world |

The commands are the robot's own, so nothing assumes an arm, a gripper or an action space; only `{"finish": true}`
belongs to the loop. Two short files sit around it: the **goal step** ([spec.py](minirua/spec.py), on by default) is
one call before the first move that writes down what done will look like, and the **finish check**
([check.py](minirua/check.py), `--check`) is a second look when the model says finish.

## Results

We ran each model in mini-RUA and in its default harness (Codex for GPT models, Claude Code for Opus) on the same
episodes of seven benchmarks: LIBERO, LIBERO-Plus, LIBERO-PRO, LIBERO-MAX, four robosuite arms, RoboCasa and
RoboTwin 2.0. The model gets camera images and the robot's own state, nothing else, and has to say by itself when it
is done.

<p align="center"><img src="docs/fig_pooled.png" width="820" alt="Per model, over all of its benchmarks: success rate and cost per episode, the default harness beside mini-RUA"></p>

- **As many episodes solved, or more.** Averaged over the four models, 72% against 69%. GPT-6 Astra and Opus 5.5 solve
  more in mini-RUA; the two newest models solve as many.
- **About 10% cheaper on average.** Cost is 82%, 87%, 90% and 101% of the default harness's. It is not faster.
- **One harness, many models.** Fourteen models ran in the same loop on the same 40 LIBERO episodes. Solved of 40:
  Opus 5.6 38, Sonnet 5.6 36, GPT-6.2 Astra 31, GPT-6 Astra 31, Fable 5.2 26, GPT-6.2 Sol 24, Opus 5.5 18,
  GPT-6.1 Terra 8, Grok 4.7 3, Haiku 5.5 2, and Gemma 3 27B, Qwen3-VL 235B, Kimi K2.5 and Nova Pro 0.

Benchmark by benchmark, 21 of the 28 pairs are within the noise, mini-RUA is ahead in 6 and behind in 1. Everything is
in simulation, one run per episode; LIBERO is 2,000 of each model's 2,562 episodes; GPT-6 Astra runs with the finish
check switched on. Every benchmark by itself, the intervals and the per-episode data are in
[All results](docs/release-results.md); what each part of the harness adds and what we learned are in the
[blog post](https://yunbeizhang.github.io/mini-rua/).

## Try it

```bash
pip install -e .
minirua demo                                  # a built-in toy world and a scripted model: no key, no simulator
minirua demo --model openai/gpt-6-astra       # the same world, driven by a real model from its image
```

On your own robot:

```bash
export OPENAI_API_KEY=...        # or ANTHROPIC_API_KEY, GEMINI_API_KEY, AWS_BEARER_TOKEN_BEDROCK
minirua run "put the cup on the shelf" --robot my_robot:Arm --model openai/gpt-6.2-astra
```

A robot is four methods (`describe`, `observe`, `act`, `stop`), or three functions on top of the optional
[Kit](minirua/kit.py); [minirua/toy.py](minirua/toy.py) is a complete example in pure Python. Writing a robot adapter,
models and keys, the options of `minirua run` and the benchmark commands are in [Usage](docs/usage.md).

## Citation

```bibtex
@misc{zhang2026minirua,
  title  = {mini-RUA: A Minimal Robot-Use Agent},
  author = {Zhang, Yunbei},
  year   = {2026},
  url    = {https://github.com/yunbeiz/mini-RUA}
}
```
