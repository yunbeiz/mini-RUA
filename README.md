<h1 align="center">mini-RUA</h1>

<p align="center"><b>A minimal harness for robot-use agents</b></p>
<p align="center">One model, one conversation, one loop of 100 lines.</p>

<p align="center">
  <a href="https://yunbeizhang.github.io/mini-rua/"><img src="https://img.shields.io/badge/Blog%20post-1764C4?style=flat-square&logoColor=white&logo=rss" alt="Blog post"></a>
  <a href="docs/release-results.md"><img src="https://img.shields.io/badge/All%20results-1764C4?style=flat-square&logoColor=white&logo=googlesheets" alt="All results"></a>
  <a href="docs/usage.md"><img src="https://img.shields.io/badge/Usage-1764C4?style=flat-square&logoColor=white&logo=readthedocs" alt="Usage"></a>
</p>

mini-RUA lets any LLM that takes images control any robot through one 100-line loop. It gives every model the same
simple harness, so models can be compared on equal terms. We ran 14 models in it. Against Codex and Claude Code on
seven benchmarks it solves as many tasks or more (72% vs 69% on average) at about 10% lower cost.

## The harness

<p align="center"><img src="docs/fig_harness.png" width="820" alt="The harness: task, goal step, the loop with model and robot, optional finish check, done. Below it, one turn of a real episode"></p>

**Figure 1.** Top: all of mini-RUA. Blue is what the harness adds. The model and the robot are yours. Bottom: one turn
of a real LIBERO episode (Opus 5.6, solved in 7 turns and 46 seconds for $0.13).

The whole agent is [minirua/agent.py](minirua/agent.py), in the spirit of
[mini-SWE-agent](https://github.com/SWE-agent/mini-swe-agent). Without its limits and logging:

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

The commands are the robot's own. Only `{"finish": true}` belongs to the loop, so nothing assumes an arm, a gripper or
an action space. Two short files sit around the loop. The **goal step** ([spec.py](minirua/spec.py), on by default) is
one call before the first move that writes down what done will look like. The **finish check**
([check.py](minirua/check.py), `--check`) is a second look when the model says finish.

## Results

We ran each model in mini-RUA and in its default harness (Codex for GPT models, Claude Code for Opus) on the same
episodes of seven benchmarks. The model gets camera images and the robot's own state, nothing else, and has to say by
itself when it is done.

<p align="center"><img src="docs/fig_headline.png" width="760" alt="LIBERO's test set: success rate against cost per episode on a log scale, each model in its default harness and in mini-RUA"></p>

**Figure 2.** LIBERO's test set, 2,000 episodes per model. Each arrow goes from a model in its default harness to the
same model in mini-RUA. Up and to the left is better.

<p align="center"><img src="docs/fig_overview.png" width="820" alt="Seven panels, one per benchmark: success rate against cost per episode on a log scale, each model in its default harness and in mini-RUA"></p>

**Figure 3.** All seven benchmarks, drawn the same way.

<p align="center"><img src="docs/fig_pooled.png" width="820" alt="Per model, over all of its benchmarks: success rate and cost per episode, the default harness beside mini-RUA"></p>

**Figure 4.** Each model over all of its 2,562 episodes.

- **As many episodes solved, or more.** Averaged over the four models, 72% against 69%. GPT-6 Astra and Opus 5.5 solve
  more in mini-RUA, and the two newest models solve as many.
- **About 10% cheaper on average.** Cost is 82%, 87%, 90% and 101% of the default harness's. It is not faster.
- **Mostly level, benchmark by benchmark.** Of the 28 pairs of model and benchmark, 21 are within the noise, mini-RUA is
  ahead in 6 and behind in 1.

The same loop also ran fourteen models on the same 40 LIBERO episodes, with nothing changed per model:

| Model | Solved of 40 | Cost per episode | Median time |
|---|---|---|---|
| Opus 5.6 | 38 | $0.39 | 84 s |
| Sonnet 5.6 | 36 | $0.38 | 191 s |
| GPT-6.2 Astra | 31 | $0.45 | 53 s |
| GPT-6 Astra | 31 | $1.13 | 108 s |
| Fable 5.2 | 26 | $1.55 | 282 s |
| GPT-6.2 Sol | 24 | $0.24 | 102 s |
| Opus 5.5 | 18 | $0.86 | 271 s |
| GPT-6.1 Terra | 8 | $0.05 | 114 s |
| Grok 4.7 | 3 | $3.82 | 753 s |
| Haiku 5.5 | 2 | $0.02 | 152 s |
| Gemma 3 27B | 0 | $0.02 | 87 s |
| Qwen3-VL 235B | 0 | $0.35 | 381 s |
| Kimi K2.5 | 0 | $1.25 | 807 s |
| Nova Pro | 0 | $1.85 | 212 s |

Everything is in simulation, with one run per episode. LIBERO is 2,000 of each model's 2,562 episodes, and GPT-6 Astra
runs with the finish check switched on. Every benchmark by itself and the per-episode data are in
[All results](docs/release-results.md). What each part of the harness adds and what we learned are in the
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
[Kit](minirua/kit.py). [minirua/toy.py](minirua/toy.py) is a complete example in pure Python. Writing a robot adapter,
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

## License

[MIT](LICENSE)
