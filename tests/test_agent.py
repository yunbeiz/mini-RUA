import json

import pytest

from minirua.agent import commands, run, trim
from minirua.toy import Scripted, Toy


class Replies:
    """A model that says what it is told to and remembers what it was shown."""

    def __init__(self, *replies):
        self.replies, self.seen, self.spent = list(replies), [], 0.

    def chat(self, messages, system):
        self.seen.append((messages, system))
        self.spent += 0.5
        return self.replies.pop(0) if self.replies else '{"wait": 0}'


def test_commands_accept_what_models_really_write():
    one = {"move": {"x": 0.1}}
    assert commands(json.dumps(one)) == [one]
    assert commands('Lower onto the rim.\n\n```json\n{"move": {"x": 0.1}}\n```') == [one]  # Opus 5.5 style
    assert commands('[{"move": {"x": 0.1}}, {"finish": true}]') == [one, {"finish": True}]
    assert commands(json.dumps(one) + " \n" + json.dumps(one)) == [one]  # Astra once sent its reply twice
    assert commands("I will go to [0.5, 0.2] next. " + json.dumps(one)) == [one]
    for bad in ("", "no json here", '{"move": {"x": 0.1}} {"move": {"x": 0.2}}', "[]", "[1, 2]",
                json.dumps([one] * 9)):
        with pytest.raises(ValueError):
            commands(bad)


def test_one_conversation_arrays_and_finish(tmp_path):
    toy = Toy()
    status = run(toy.task, Scripted(toy), toy, trace=tmp_path)
    assert (status, toy.success()) == ("finished", True)
    saved = json.loads((tmp_path / "trajectory.json").read_text())
    assert saved["exit"] == "finished" and saved["task"] == toy.task
    assert [s["results"] for s in saved["steps"]] == [["done", "done"], ["done", "done", "done"], []]
    assert [m["role"] for m in saved["messages"]] == ["user", "assistant"] * 3
    assert saved["messages"][0]["content"][-1] == {"image": "001-top.png"}
    assert (tmp_path / "003-top.png").read_bytes().startswith(b"\x89PNG")
    assert '"move"' in saved["system"] and "Limits: x in [0, 1]" in saved["system"]


def test_stop_at_first_failure_and_report_every_result():
    toy, model = Toy(), Replies('[{"move": {"x": 0.6}}, {"move": {"x": 7}}, {"move": {"x": 0.1}}]', '{"finish": true}')
    assert run("t", model, toy) == "finished"
    assert toy.at[0] == 0.6  # the third command never ran
    news = model.seen[1][0][-1]["content"][0]
    assert news.startswith("Result: done; rejected: x=7.000 is outside [0, 1]\nState: ")
    assert model.seen[0][0][0]["content"][0].startswith("Task: t\nState: ")
    assert [type(p) for p in model.seen[0][0][0]["content"]] == [str, str, tuple]  # text, camera label, image


def test_bad_reply_is_rejected_and_the_model_asks_again():
    toy, model = Toy(), Replies("", "hello", '{"finish": true}')
    assert run("t", model, toy) == "finished"
    assert model.seen[1][0][-2]["content"] == ["(empty reply)"]
    assert "rejected: reply with exactly one JSON command" in model.seen[2][0][-1]["content"][0]


def test_limits_veto_and_ended():
    assert run("t", Replies(), Toy(), turns=3) == "turn_limit"
    assert run("t", Replies(), Toy(), budget=1.0) == "budget"  # two calls at $0.50
    ticks = iter(range(100))
    assert run("t", Replies(), Toy(), seconds=5, clock=lambda: next(ticks)) == "time_limit"
    toy = Toy()
    toy.drive = lambda goal: False
    assert run("t", Replies('{"move": {"x": 0.9}}'), toy) == "ended"


def test_an_independent_look_can_send_a_finish_back_once():
    finish, seen = '{"finish": true}', []

    def check(task, observation):
        seen.append(sorted(observation["images"]))
        return "NOT DONE: the block is beside the square." if len(seen) < 3 else ""
    model = Replies(finish, '{"move": {"x": 0.6}}', finish, finish)
    toy = Toy()
    assert run("t", model, toy, check=check) == "finished" and toy.at[0] == 0.6 and len(model.seen) == 4
    assert "a fresh look at the images says it is not done. NOT DONE: the block" in model.seen[1][0][-1]["content"][0]
    assert model.seen[2][0][-1]["content"][0].startswith("Result: done")  # it went back to work
    assert seen == [["top"], ["top"]]  # the finish repeated right after a doubt stood without a third look
    assert run("t", Replies(finish), Toy(), check=lambda task, observation: "") == "finished"


def test_the_look_at_the_end_can_be_told_the_commands_for_a_task_that_is_a_motion():
    from minirua.check import checker
    judge, finish = Replies("DONE", "NOT DONE: still on the table."), '{"finish": true}'
    model = Replies('Up and down.\n[{"move": {"x": 0.6}}, {"move": {"x": 0.2}}]', "no json", finish)
    assert run("shake it", model, Toy(), check=checker(judge, moves=4)) == "finished"
    asked = judge.seen[0][0][0]["content"][0]
    assert '- {"move": {"x": 0.6}} -> done' in asked and '- {"move": {"x": 0.2}} -> done' in asked
    assert "Up and down" not in asked and "no json" not in asked  # the commands and their results, none of the model's words
    assert run("shake it", Replies('{"move": {"x": 0.6}}', finish, finish), Toy(), check=checker(judge)) == "finished"
    assert "record" not in judge.seen[1][0][0]["content"][0] and len(judge.seen) == 2  # off unless asked for


def test_what_done_will_look_like_is_written_once_and_reaches_the_model_and_the_check(tmp_path):
    from minirua.spec import HEAD, specifier
    finish, asked, checked = '{"finish": true}', [], []

    class Writer:
        def chat(self, messages, system):
            asked.append(messages[0]["content"])
            return " - the red block: resting centred on the white square.\n"
    model = Replies('{"move": {"x": 0.6}}', finish)
    status = run("put the block on the square", model, Toy(), spec=specifier(Writer(), "a hint"),
                 check=lambda task, observation: checked.append(task) or "", trace=tmp_path)
    assert status == "finished" and len(asked) == 1  # one look, before the first move
    assert "put the block on the square" in asked[0][0] and asked[0][0].endswith("a hint") and asked[0][1] == "Camera top:"
    told = f"put the block on the square\n{HEAD}\n- the red block: resting centred on the white square."
    assert model.seen[0][0][0]["content"][0].startswith(f"Task: {told}\nState:")  # the model works towards it
    assert checked == [told]  # and the look at the end holds the scene against the same lines
    saved = json.loads((tmp_path / "trajectory.json").read_text())
    assert saved["task"] == "put the block on the square" and saved["spec"].startswith(HEAD)  # kept apart in the trace


def test_stop_is_called_and_trace_survives_a_crash(tmp_path):
    toy, stopped = Toy(), []
    toy.stop = lambda: stopped.append(True)

    class Broken:
        def chat(self, messages, system):
            raise RuntimeError("provider down")
    with pytest.raises(RuntimeError):
        run("t", Broken(), toy, trace=tmp_path)
    assert stopped and json.loads((tmp_path / "trajectory.json").read_text())["exit"] == "error"


def test_old_images_leave_in_batches():
    history = []
    for i in range(12):
        history += [{"role": "user", "content": [f"turn {i}", "Camera top:", ("top", b"png")]},
                    {"role": "assistant", "content": ["ok"]}]

    def kept(n, keep=4):
        shown = trim(history[:2 * n], keep)
        return [sum(isinstance(p, tuple) for p in m["content"]) for m in shown if m["role"] == "user"]
    assert kept(7) == [1] * 7
    assert kept(8) == [0] * 4 + [1] * 4
    assert kept(11) == [0] * 4 + [1] * 7  # the prefix did not change for three turns
    assert kept(12) == [0] * 8 + [1] * 4
    assert kept(5, keep=1) == [0] * 4 + [1]  # only the newest images; the text before them never changes
    assert trim(history) == history  # by default the images of 16 to 32 turns stay: 12 turns are never rewritten
    assert [sum(isinstance(p, tuple) for p in m["content"]) for m in trim(history[:20], 2, 8) if m["role"] == "user"] == [0] * 8 + [1] * 2
    assert [sum(isinstance(p, tuple) for p in m["content"]) for m in trim(history[:18], 2, 8) if m["role"] == "user"] == [1] * 9
    assert trim(history, keep=0) == history
    assert trim(history, 4)[0]["content"] == ["turn 0", "(the images of this turn were dropped)"]
    assert len(history[0]["content"]) == 3  # the history itself is untouched
