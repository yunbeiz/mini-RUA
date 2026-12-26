"""mini-RUA: one model, one conversation, one loop.
The model reads the task, the robot's own description and the camera images, and replies with JSON
commands. The loop hands each command to robot.act() uninterpreted and tells the model what happened;
only {"finish": true} is the loop's own. robot.py describes the Robot interface. A model is anything
with chat(messages, system) -> str; a message is {"role", "content": [text | (camera, png bytes)]}.
"""
import json
import time

from .trace import save

PROMPT = """You control a robot by sending it JSON commands. Each turn you get the result of your last \
commands, the robot's state and its current camera images, so you never need to wait or look again \
just to see what a command did.

{robot}
{hints}
Reply with one JSON command, or one JSON array of up to {batch} commands to run in order. If a command \
does not end in "done", the rest are skipped; you see every result. You may write one short line before \
the JSON. Nothing ends the task for you: when you can see in the images that it is done, reply \
{{"finish": true}}."""


def commands(reply, batch=8):
    """The one JSON object, or array of objects, in a reply. Text around it is allowed."""
    decoder, found, i = json.JSONDecoder(), [], 0
    while i < len(reply):
        try:
            value, end = decoder.raw_decode(reply, i) if reply[i] in "{[" else (None, i + 1)
        except ValueError:
            value, end = None, i + 1
        value = value if isinstance(value, list) else [value]
        if value and all(isinstance(c, dict) and c for c in value) and value not in found:
            found.append(value)  # the same command written twice counts once
        i = end
    if len(found) != 1 or len(found[0]) > batch:
        raise ValueError(f"reply with exactly one JSON command, or one JSON array of at most {batch}")
    return found[0]


def trim(history, keep=16, drop=None):
    """Keep the images of at least the last `keep` turns: they are the model's memory of what it saw. Older
    turns lose theirs `drop` at a time (default: keep), so the provider's cached prefix rarely changes."""
    users, drop = [m for m in history if m["role"] == "user"], drop or keep
    old = {id(m) for m in users[:max(0, (len(users) - keep) // drop * drop)]} if keep else ()
    return [{"role": "user", "content": [m["content"][0], "(the images of this turn were dropped)"]}
            if id(m) in old else m for m in history]


def run(task, model, robot, *, hints="", turns=60, seconds=None, budget=None, images=16, drop=None,
        batch=8, spec=None, check=None, trace=None, clock=time.monotonic):
    """Returns "finished", "ended", "turn_limit", "time_limit" or "budget" (USD, from model.spent). images, drop:
    see trim (images=0 keeps all). spec(task, observation) -> what done will look like, written once and put under
    the task. check(task, observation plus "moves", the turns so far) -> what is still wrong, or "". trace: a folder."""
    system = PROMPT.format(robot=robot.describe(), hints=hints, batch=batch)
    record = {"task": task, "exit": "error", "system": system, "steps": []}
    history, start = [], clock()

    def loop(news, doubted=False):
        for _ in range(turns):
            if seconds is not None and clock() - start >= seconds:
                return "time_limit"
            if budget is not None and getattr(model, "spent", 0) >= budget:
                return "budget"
            obs = robot.observe()
            history.append({"role": "user", "content": [f"{news}\nState: {json.dumps(obs['state'])}"] + [
                part for name, png in obs["images"].items() for part in (f"Camera {name}:", (name, png))]})
            asked = clock()
            reply = model.chat(trim(history, images, drop), system)
            replied = clock()
            history.append({"role": "assistant", "content": [reply.strip() or "(empty reply)"]})
            results, finished = [], False
            try:
                for command in commands(reply, batch):
                    if finished := "finish" in command:
                        break
                    results.append(robot.act(command))
                    if not results[-1].startswith("done"):
                        break
            except ValueError as err:
                results.append(f"rejected: {err}")
            record["steps"].append({"reply": reply, "results": results, "think": round(replied - asked, 3),
                                    "act": round(clock() - replied, 3)})
            why = check(task, {**robot.observe(), "moves": record["steps"]}) if finished and check and not doubted else ""
            if finished and not why or results and results[-1].startswith("ended"):
                return "finished" if finished else "ended"
            doubted = bool(why)  # a finish repeated right after a doubt stands
            news = "Result: " + (f"a fresh look at the images says it is not done. {why}" if why else "; ".join(results))
        return "turn_limit"

    try:
        if spec:
            record["spec"] = spec(task, robot.observe())
            task = f"{task}\n{record['spec']}"  # the model works towards it; check holds the end against it
        record["exit"] = loop(f"Task: {task}")
        return record["exit"]
    finally:
        robot.stop()
        if trace is not None:
            save(trace, record, history)
