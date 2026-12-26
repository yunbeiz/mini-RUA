"""The trajectory of one run: a folder with trajectory.json and the images it names."""
import json
from pathlib import Path


def save(folder, record, history):
    """record is the task, exit, system prompt and steps; history is the conversation. Images become
    files named by turn and camera. Hidden benchmark data never goes in here."""
    folder, messages, turn = Path(folder), [], 0
    folder.mkdir(parents=True, exist_ok=True)
    for m in history:
        turn += m["role"] == "user"
        content = []
        for part in m["content"]:
            if not isinstance(part, str):
                (folder / f"{turn:03d}-{part[0]}.png").write_bytes(part[1])
                part = {"image": f"{turn:03d}-{part[0]}.png"}
            content.append(part)
        messages.append({"role": m["role"], "content": content})
    (folder / "trajectory.json").write_text(json.dumps({**record, "messages": messages}, indent=1))
