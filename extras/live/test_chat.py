import json
from unittest import TestCase
from chat import run
from live_demo import Table


class Scripted:
    """Moves the table to the red mark in two small steps, then finishes."""

    def __init__(self):
        self.seen = []

    def chat(self, messages, system):
        self.seen.append(messages)
        state = json.loads(messages[0]["content"][0].split("State: ")[1])
        red = state["red"]
        step = len(self.seen)
        if step == 1:
            return json.dumps({"move": {"x": 0.025, "y": 0.025}})
        if step == 2:
            return "not json"
        if step == 3:
            return json.dumps({"path": [{"x": 0.05, "y": 0.05}, {"x": red["x"], "y": red["y"]}]})
        return '{"finish":true}'


class TestChat(TestCase):
    def test_history_images_and_finish(self):
        table, model = Table(), Scripted()
        table.observe = lambda obs=table.observe: (obs()[0], {"front": b"png"})
        log = []
        self.assertEqual(run("go to red", model, table, log=log), "model_finished")
        self.assertEqual(table.position, {"x": .9, "y": .6})
        self.assertEqual([len(m) for m in model.seen], [1, 3, 5, 7])  # one conversation, growing
        last = model.seen[2]
        self.assertEqual(last[-1]["content"][-2:], ["Camera front:", ("front", b"png")])
        self.assertEqual(last[0]["content"][-1], ("front", b"png"))  # history keeps its images: a stable prefix
        self.assertIn("Result: rejected: Expected one JSON object", last[-1]["content"][0])
        self.assertEqual([e["result"] for e in log], ["done (1 targets)", "rejected: Expected one JSON object",
                                                      "done (2 targets)"])

    def test_terminal_and_turn_limit(self):
        table = Table()
        table.step = lambda target: True
        self.assertEqual(run("x", Scripted(), table), "environment_ended")
        model = Scripted()
        model.chat = lambda m, s: '{"keep":true}'
        self.assertEqual(run("x", model, Table(), turns=3), "turn_limit")
