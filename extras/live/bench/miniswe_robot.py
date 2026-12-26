"""Baseline: mini-swe-agent's DefaultAgent (v3.1, unmodified) driving the same robot.

Only the two pluggable parts are swapped: a Model class that calls Bedrock, and an Environment whose
"command" is the same JSON path that loop.py and live.py accept. Prompts follow mini-swe-agent's
text-based config (THOUGHT + exactly one fenced action), with "bash" replaced by "robot". The agent
keeps its full linear history, as mini-swe-agent does, including earlier camera images.
"""
import base64
import json
import time

from minisweagent.agents.default import DefaultAgent
from minisweagent.exceptions import FormatError, Submitted
from minisweagent.models.utils.actions_text import format_observation_messages, parse_regex_actions
from minisweagent.models.utils.openai_multimodal import DEFAULT_MULTIMODAL_REGEX, expand_multimodal_content

from loop import FORMAT, decode, follow

SYSTEM = """You are a helpful assistant that can control a robot.

Your response must contain exactly ONE robot code block with ONE action.
Include a THOUGHT section before your action where you explain your reasoning process.
Format your response as shown in <format_example>.

<format_example>
Your reasoning and analysis here. Explain why you want to perform the action.

```robot
your_action_here
```
</format_example>

Failure to follow these rules will cause your response to be rejected."""

INSTANCE = """Please solve this task: {{task}}

Robot: {{robot}}

## Actions

{{actions}} The system executes your action, waits until the path is done or stalled, and shows you the \
result, the new state and both camera images. When the task is complete, send {"finish":true} as the \
only action.

## Important Rules

1. Every response must contain exactly one action
2. The action must be enclosed in triple backticks

## Formatting your response

Here is an example of a correct response:

<example_response>
THOUGHT: The gripper is open and above the bowl, so I will descend and grasp it.

```robot
{"path":[{{example}}]}
```
</example_response>

## Current state

{{observation}}"""

OBSERVATION = "<returncode>{{output.returncode}}</returncode>\n<output>\n{{output.output}}</output>"
FORMAT_ERROR = "Please always provide EXACTLY ONE action in triple backticks, found {{actions|length}} actions."
ACTION = r"```robot\s*\n(.*?)\n```"


def tag(png):
    data = base64.b64encode(png).decode("ascii")
    return f"<MSWEA_MULTIMODAL_CONTENT><CONTENT_TYPE>image_url</CONTENT_TYPE>data:image/png;base64,{data}</MSWEA_MULTIMODAL_CONTENT>"


class RobotModel:
    """mini-swe-agent Model protocol on top of models.Bedrock (text actions, images allowed)."""

    def __init__(self, bedrock, context_window=200_000):
        self.bedrock, self.context_window = bedrock, context_window
        self.config = {"model_id": bedrock.model_id, "context_window": context_window}

    def _chat(self, messages):
        system, turns = None, []
        for m in messages:
            content = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
            if m["role"] == "system":
                system = "".join(c.get("text", "") for c in content)
                continue
            parts = []
            for c in content:
                if c.get("type") == "image_url":
                    parts.append(("image", base64.b64decode(c["image_url"]["url"].split(",", 1)[1])))
                elif c.get("text"):
                    parts.append(c["text"])
            if turns and turns[-1]["role"] == m["role"]:
                turns[-1]["content"].extend(parts)
            else:
                turns.append({"role": m["role"], "content": parts})
        try:
            text = self.bedrock.chat(turns, system)
        except Exception as err:  # same treatment as the other harnesses: an unusable reply
            text = f"model error: {type(err).__name__}: {str(err)[:200]}"
        e = self.bedrock.log[-1] if self.bedrock.log else {}
        return text, {"cost": e.get("cost") or 0.0, "timestamp": time.time(),
                      "response": {"usage": {"total_tokens": e.get("input", 0) + e.get("output", 0)}}}

    def query(self, messages, **kwargs):
        text, extra = self._chat(messages)
        try:
            actions = parse_regex_actions(text, action_regex=ACTION, format_error_template=FORMAT_ERROR)
        except FormatError as err:
            err.messages[0]["extra"].update(extra)
            raise
        return {"role": "assistant", "content": text, "extra": {"actions": actions, **extra}}

    def query_text(self, messages):
        text, extra = self._chat(messages)
        return {"role": "assistant", "content": text, "extra": extra}

    def format_message(self, **kwargs):
        return expand_multimodal_content(kwargs, pattern=DEFAULT_MULTIMODAL_REGEX)

    def format_observation_messages(self, message, outputs, template_vars=None):
        return format_observation_messages(outputs, observation_template=OBSERVATION,
                                           template_vars=template_vars, multimodal_regex=DEFAULT_MULTIMODAL_REGEX)

    def get_template_vars(self, **kwargs):
        return dict(self.config)

    def serialize(self):
        return {"info": {"config": {"model": self.config, "model_type": "bench.miniswe_robot.RobotModel"}}}


class RobotEnvironment:
    """Executes one JSON path per action with the same tracker as loop.run, then reports the new state."""

    def __init__(self, robot, *, ticks=80, period=.05):
        self.robot, self.ticks, self.period, self.config = robot, ticks, period, {}

    def observation(self):
        state, cameras = self.robot.observe()
        return f"State: {json.dumps(state)}\n" + "".join(f"Camera {k}: {tag(v)}\n" for k, v in cameras.items())

    def execute(self, action, cwd="", **kwargs):
        command = action["command"].strip()
        if command.startswith("echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"):
            command = '{"finish":true}'
        try:
            kind, plan, _ = decode(command, self.robot.axes, getattr(self.robot, "limits", None))
        except ValueError as err:
            return {"output": f"rejected: {err}\n{self.observation()}", "returncode": 1, "exception_info": ""}
        if kind == "finish":
            raise Submitted({"role": "exit", "content": "", "extra": {"exit_status": "Submitted", "submission": ""}})
        result = follow(self.robot, plan, ticks=self.ticks, period=self.period) if plan else "kept"
        if result == "environment_ended":
            raise Submitted({"role": "exit", "content": "",
                             "extra": {"exit_status": "environment_ended", "submission": ""}})
        return {"output": f"{result}\n{self.observation()}", "returncode": 0, "exception_info": ""}

    def get_template_vars(self, **kwargs):
        return {}

    def serialize(self):
        return {}


def run(task, bedrock, robot, trajectory, *, calls, seconds, ticks=80, period=.05, env=None):
    env = env or RobotEnvironment(robot, ticks=ticks, period=period)
    example = ", ".join(f'"{k}":0.0' for k in robot.axes)
    agent = DefaultAgent(RobotModel(bedrock), env, system_template=SYSTEM, instance_template=INSTANCE,
                         step_limit=calls, cost_limit=1e9, wall_time_limit_seconds=int(seconds),
                         output_path=trajectory)
    target = "{" + ",".join(f'"{k}":0.0' for k in robot.axes) + "}"
    result = agent.run(task, robot=robot.description, actions=FORMAT.format(t=target),
                       example="{" + example + "}", observation=env.observation())
    return result.get("exit_status", "")
