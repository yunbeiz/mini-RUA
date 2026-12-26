"""An independent look when the model says it is done.

The model that did the work tends to believe it worked. checker(model) returns a function that asks
afresh, with no history: only the task and the newest camera images. Pass it to run(check=...); a
finish that fails the check goes back to the model with the reason, and it carries on.

Some tasks ask for a motion (shake the bottle, press the bell), and a picture taken afterwards cannot
show a motion. checker(model, moves=12) also tells it the commands of the last 12 turns and what each
returned, to be used for such a task only. Off by default.
"""
import json

from .agent import commands

ASK = """A robot was asked to do this: {task}

These are its camera images now, after it stopped. Decide from the images alone whether the task is \
done. Go through each thing the task names: has it ended up where the task says, and is it resting \
there? Judge what you see, not whether the robot tried. Reply with one line: "DONE", or "NOT DONE: " \
with what is still wrong and which way to correct it."""


MOVES = """

If the task asks for a motion (shake, press, tap, wave) and not for an end state, images taken afterwards \
cannot show it. Then, and only then, go by the robot's own record below: reply "DONE" if its commands carried \
the motion out and the images show nothing against it (the thing still held, nothing dropped or knocked \
over). For any other task ignore the record and judge the images.
The robot's last commands and what each returned:
{moves}"""


def told(steps):
    """One line per command of these turns: what was sent and what came back. No words of the model's."""
    lines = []
    for step in steps:
        try:
            lines += [f"- {json.dumps(sent)} -> {result}" for sent, result in zip(commands(step["reply"]), step["results"])]
        except ValueError:
            pass  # a reply that was rejected sent nothing
    return "\n".join(lines)


def checker(model, hints="", system="You inspect a robot's finished work from its camera images. Be strict.", moves=0):
    def check(task, observation):
        """'' when the task looks done, else what is still wrong."""
        record = told(observation.get("moves", [])[-moves:]) if moves else ""
        content = [ASK.format(task=task) + (MOVES.format(moves=record) if record else "") + ("\n" + hints if hints else "")] + [
            part for name, png in observation["images"].items() for part in (f"Camera {name}:", (name, png))]
        verdict = model.chat([{"role": "user", "content": content}], system).strip()
        return "" if verdict.upper().startswith("DONE") else verdict
    return check
