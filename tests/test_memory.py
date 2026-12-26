"""Memory on the toy world, with a model that says what it is told."""
import json

from minirua import run
from minirua.memory import HEAD, learn, recall
from minirua.toy import Scripted, Toy


class Says:
    def __init__(self):
        self.seen = []

    def chat(self, messages, system):
        self.seen.append((messages, system))
        merging = "Rewrite" in messages[0]["content"][0]
        return "- Close on a block only when the ring is over it." if merging else "Check the ring before closing."


def test_lessons_are_written_after_an_episode_and_read_before_the_next(tmp_path):
    toy, model, memory = Toy(), Says(), tmp_path / "memory.md"
    run(toy.task, Scripted(toy), toy, trace=tmp_path / "e1")
    assert recall(memory) == ""
    learn(model, memory, [tmp_path / "e1"], ["the person watching said it was NOT done"])
    assert recall(memory) == HEAD + "- Close on a block only when the ring is over it.\n"
    review_content, review_system = model.seen[0][0][0]["content"], model.seen[0][1]
    assert sum(isinstance(part, tuple) for part in review_content) == 3  # the images it saw, nothing else
    assert "said it was NOT done; 3 turns; you said finish" in review_system
    assert "Robot: a gripper that slides" in review_system  # and what it had been told about the robot

    toy = Toy()
    run(toy.task, Scripted(toy), toy, hints=recall(memory), trace=tmp_path / "e2")
    assert HEAD in json.loads((tmp_path / "e2" / "trajectory.json").read_text())["system"]
    learn(model, memory, [tmp_path / "e2"])  # nobody said how it went
    assert "not judged by anyone" in model.seen[2][1]
    assert HEAD not in model.seen[2][1]  # a review does not get the old rules back to echo
    assert "Your rules so far" in model.seen[3][0][0]["content"][0]  # the merge does, to keep or improve them
