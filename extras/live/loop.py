"""A tiny, synchronous agent loop for simulators. Python 3.10+, standard library."""
import json
import math
import time
from pathlib import Path

FORMAT = ('Reply with one JSON object and nothing else. {{"path":[{t}, ...]}} replaces the current path with 1 to '
          '5 absolute targets visited in order; {{"next":[...]}} keeps the current path and runs these targets '
          'right after it (replacing any queued ones; if nothing is moving they start at once); {{"move":{t}}} '
          'is a one-target path; {{"keep":true}} changes nothing; {{"finish":true}} ends the task. An optional '
          '"note":"..." (at most 300 characters) replaces your note, which is shown to you on the next request.')


def prompt(task, robot, state, memory=""):
    """The one prompt both loops send: task, robot, newest state, short memory, reply format."""
    limits = getattr(robot, "limits", {})
    target = "{" + ",".join(f'"{k}":0.0' for k in robot.axes) + "}"
    bounds = ", ".join(f"{k} in [{lo}, {hi}]" for k in robot.axes for lo, hi in [limits.get(k, (-1, 1))])
    return (f"Task: {task}\nRobot: {robot.description}\nState: {json.dumps(state, allow_nan=False)}\n"
            f"{memory}Targets use axes {bounds}. " + FORMAT.format(t=target))


def recent(events, n=8):
    """Short memory: what the model sent lately and what came of it, oldest first."""
    return "".join(f"Earlier: {e}\n" for e in events[-n:])


def said(reply):
    return "you sent " + " ".join(reply.split())[:400]


def decode(reply, axes, limits=None):
    """Return (kind, plan, note). kind is "path", "next", "keep" or "finish"; plan is a list of vectors."""
    start, end = reply.find("{"), reply.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Expected one JSON object")
    obj = json.loads(reply[start:end + 1])
    if not isinstance(obj, dict):
        raise ValueError("Expected a JSON object")
    note = obj.pop("note", None)
    if note is not None and not isinstance(note, str):
        raise ValueError("note must be a string")
    note = note[:300] if note else note
    if set(obj) in ({"finish"}, {"keep"}) and obj[next(iter(obj))] is True:
        return next(iter(obj)), [], note
    kind = next(iter(obj)) if len(obj) == 1 else None
    steps = [obj["move"]] if kind == "move" else obj.get(kind) if kind in ("path", "next") else None
    if not isinstance(steps, list) or not 1 <= len(steps) <= 5:
        raise ValueError('Send exactly one of "path" or "next" (1-5 targets), "move", "keep" or "finish", '
                         'plus an optional "note"')
    plan = []
    for step in steps:
        if not isinstance(step, dict) or set(step) != set(axes):
            raise ValueError(f"Send exactly these axes in every target: {list(axes)}")
        for k in axes:
            lo, hi = (limits or {}).get(k, (-1, 1))
            if type(step[k]) not in (int, float) or not math.isfinite(step[k]) or not lo <= step[k] <= hi:
                raise ValueError(f"{k} must be a finite number in [{lo}, {hi}]")
        plan.append([step[k] for k in axes])
    return ("next" if kind == "next" else "path"), plan, note


def follow(robot, plan, *, ticks=80, period=0., clock=time.monotonic, sleep=time.sleep):
    """Visit targets in order. Robots with reached() track absolute targets; others take one step each."""
    reached = getattr(robot, "reached", None)
    due = clock()
    for k, target in enumerate(plan):
        for _ in range(ticks if reached else 1):
            ended = robot.step(list(target))
            if type(ended) is not bool:
                raise TypeError("step must return bool")
            if period:
                due += period
                sleep(max(0., due - clock()))
            if ended:
                return "environment_ended"
            if reached and reached(target):
                break
        else:
            if reached:
                return f"stalled at target {k + 1} of {len(plan)}"
    return f"done ({len(plan)} targets)"


def ask(model, obs, folder):
    """No simulator or action callback here. This is also the one-turn replay path."""
    images = [(name, (folder / f"camera-{i}.png").read_bytes())
              for i, name in enumerate(obs["cameras"])]
    return model(obs["prompt"], images)


def rethink(turn, model):
    """Ask another model about the exact saved input, with no control channel."""
    folder = Path(turn)
    record = json.loads((folder / "input.json").read_text(encoding="utf-8"))
    return decode(ask(model, record, folder), record["axes"], record.get("limits"))[1]


def run(task, model, robot, trace, *, turns=12, ticks=80, period=0., seconds=None, clock=time.monotonic):
    """robot.observe() -> (JSON state, {label: PNG bytes}), robot.step(target) -> terminal bool.
    task may be a callable returning the current goal; a new goal is only seen at the next turn."""
    axes = list(robot.axes)
    if not axes or len(set(axes)) != len(axes) or not all(isinstance(k, str) and k for k in axes):
        raise ValueError("Declare unique, nonempty axis names")
    limits = getattr(robot, "limits", None)
    root = Path(trace)
    root.mkdir(parents=True, exist_ok=False)
    start, note, last, goal, previous, events = clock(), "", "none", None, None, []
    for i in range(turns):
        if seconds is not None and clock() - start >= seconds:
            return "time_limit"
        new = task() if callable(task) else task
        if new != goal:
            previous, goal, note = goal, new, note if goal is None else ""
            events = events if previous is None else []
        state, cameras = robot.observe()
        folder = root / f"{i:03d}"
        folder.mkdir()
        for j, data in enumerate(cameras.values()):
            (folder / f"camera-{j}.png").write_bytes(data)
        memory = (f"Previous goal for context: {previous}\n" if previous else "") + recent(events) + \
            f"Your last note: {note or '-'}\nCurrent path: {last}\n"
        obs = dict(axes=axes, limits=limits, cameras=list(cameras), prompt=prompt(goal, robot, state, memory))
        (folder / "input.json").write_text(json.dumps(obs, indent=2), encoding="utf-8")
        reply = ask(model, obs, folder)
        (folder / "reply.txt").write_text(reply, encoding="utf-8")
        try:
            kind, plan, new_note = decode(reply, axes, limits)
        except ValueError as err:
            outcome = f"rejected: {err}"
        else:
            note = note if new_note is None else new_note
            if kind == "finish":
                outcome = "model_finished"
            elif kind == "keep":
                outcome = "kept"
            else:
                # If the callback raises, never replay an uncertain move automatically.
                (folder / "status.txt").write_text("unconfirmed", encoding="utf-8")
                outcome = follow(robot, plan, ticks=ticks, period=period)
        (folder / "status.txt").write_text(outcome, encoding="utf-8")
        last = outcome
        events += [said(reply), f"result: {outcome}"]
        if outcome in ("environment_ended", "model_finished"):
            return outcome
    return "turn_limit"
