"""Memory: after its episodes the model writes down what it learned, and the next ones start with it.

    notes = recall("memory.md")                                   # "" the first time
    run(task, model, robot, hints=notes, trace="runs/1")
    learn(model, "memory.md", ["runs/1"], ["FAILURE: the cup fell over"])

The reviewer is the model itself, reading its own saved episode: the task, what it was told about the
robot, each reply with its results, and some of the camera images. An outcome, if somebody watching
supplies one, is the only thing it gets from outside. The file stays short: every round the new
lessons and the old rules are rewritten into a few general rules.
"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REVIEW = """You are reviewing one episode of a robot you will control again, on other tasks and scenes. Below is \
what you were told about the robot, then the episode: every reply with its results, and some of the camera images.

Outcome: {outcome}

Write at most three lessons that would have made this episode succeed, or succeed sooner. Each is one sentence about \
how to act with this robot in general, drawn from what the images and results show. No coordinates, object names or \
anything that only fits this scene. If nothing went wrong, reply "none"."""
MERGE = """Here are lessons from {n} episodes of one robot, one block per episode.{previous}

Rewrite them as at most {most} short rules for controlling this robot, the most useful first. Keep a rule only if it \
is general and would change what you do; merge duplicates; drop anything about one particular scene. Reply with the \
rules only, one per line, each starting with "- "."""
HEAD = "What you wrote down after your own earlier episodes with this robot:\n"


def recall(path):
    """The rules written so far, ready to pass as hints."""
    return Path(path).read_text() if path and Path(path).exists() else ""


def review(model, folder, outcome="not judged by anyone"):
    """Lessons from one saved episode (a trace folder written by run)."""
    folder = Path(folder)
    data = json.loads((folder / "trajectory.json").read_text())
    lines = [f"Task: {data['task']}", ""] + [
        f"[{i}] {' '.join(step['reply'].split())[:400]}\n    -> {'; '.join(step['results']) or 'finish'}"
        for i, step in enumerate(data["steps"], 1)]
    users = [m for m in data["messages"] if m["role"] == "user"]
    shots = sorted({round(i * (len(users) - 1) / 5) for i in range(6)}) if users else []
    content = ["\n".join(lines)]
    for i in shots:  # six turns' images, spread over the episode, the last one included
        for part in users[i]["content"]:
            if isinstance(part, dict):
                content += [f"Turn {i + 1}, {part['image']}:", (part["image"], (folder / part["image"]).read_bytes())]
    card = data["system"].split("\n\n", 1)[-1].rsplit("\nReply with one JSON", 1)[0].replace(recall_text(data), "")
    said = "you said finish" if data["exit"] == "finished" else f"you never said finish: it stopped with '{data['exit']}'"
    outcome = f"{outcome}; {len(data['steps'])} turns; {said}"
    system = REVIEW.format(outcome=outcome) + "\n\nWhat you were told:\n" + card
    return model.chat([{"role": "user", "content": content}], system).strip()


def recall_text(data):
    """The part of an episode's prompt that was this memory, so that a review does not just echo it."""
    return HEAD + data["system"].split(HEAD, 1)[1].split("\nReply with one JSON", 1)[0] if HEAD in data["system"] else "\0"


def learn(model, path, folders, outcomes=None, most=8):
    """Review the episodes, merge their lessons with the rules already in `path`, and rewrite the file."""
    outcomes = outcomes or ["not judged by anyone"] * len(folders)
    with ThreadPoolExecutor(8) as pool:
        notes = list(pool.map(lambda pair: review(model, *pair), zip(folders, outcomes)))
    blocks = "\n\n".join(f"Episode {i} ({outcome}):\n{note}" for i, (outcome, note) in enumerate(zip(outcomes, notes), 1))
    old = recall(path).replace(HEAD, "").strip()
    previous = f"\n\nYour rules so far, to keep unless these episodes show better:\n{old}" if old else ""
    prompt = MERGE.format(n=len(notes), previous=previous, most=most) + "\n\n" + blocks
    rules = model.chat([{"role": "user", "content": [prompt]}], "You write short, practical rules.").strip()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(HEAD + rules + "\n")
    return rules, blocks
