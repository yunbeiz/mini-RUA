"""The simplest harness: one conversation, one action per turn, think then move.

Like mini-swe-agent, the model keeps the whole history, so it can act in small steps and learn from
each result, and need not plan the whole task again on every call. The history only grows, so each
request repeats the previous one as its prefix, which the provider serves from its prompt cache.
"""
import json
import time

from loop import FORMAT, decode, follow

SYSTEM = """You control a robot through short JSON actions. After every action you see its result and the new \
state, so you can work in small steps and check each one.

Robot: {robot}

{actions}"""


def run(task, model, robot, *, turns=60, ticks=80, period=0., seconds=None, clock=time.monotonic, log=None):
    """model.chat(messages, system) -> text, where a message is {"role", "content": [text | (label, png)]}."""
    target = "{" + ",".join(f'"{k}":0.0' for k in robot.axes) + "}"
    system = SYSTEM.format(robot=robot.description, actions=FORMAT.format(t=target))
    limits = getattr(robot, "limits", None)
    start = clock()
    history, news = [], f"Task: {task}"
    for _ in range(turns):
        if seconds is not None and clock() - start >= seconds:
            return "time_limit"
        state, cameras = robot.observe()
        history.append({"role": "user", "content": [f"{news}\nState: {json.dumps(state)}"] + [
            part for label, png in cameras.items() for part in (f"Camera {label}:", (label, png))]})
        reply = model.chat(list(history), system)
        try:
            kind, plan, _ = decode(reply, robot.axes, limits)
        except ValueError as err:
            result = f"rejected: {err}"
        else:
            if kind == "finish":
                return "model_finished"
            result = follow(robot, plan, ticks=ticks, period=period) if plan else "kept"
        if log is not None:
            log.append({"reply": reply, "result": result})
        if result == "environment_ended":
            return result
        history.append({"role": "assistant", "content": [reply.strip() or "(empty reply)"]})
        news = f"Result: {result}"
    return "turn_limit"
