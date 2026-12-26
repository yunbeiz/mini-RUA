import io
import json
import sys

import pytest

from minirua import Remote, run, serve
from minirua.toy import Scripted, Toy, make

SERVE = [sys.executable, "-m", "minirua", "serve", "minirua.toy:make"]


def test_serve_speaks_json_lines():
    requests = [{"op": "describe"}, {"op": "observe"}, {"op": "act", "command": {"move": {"x": 0.6}}},
                {"op": "act", "command": {"move": {"x": 9}}}, {"op": "stop"}, {"op": "fly"}, {"op": "score"}]
    out = io.StringIO()
    serve(make, lines=[json.dumps(r) + "\n" for r in requests] + ["not json\n"], out=out)
    replies = [json.loads(line) for line in out.getvalue().splitlines()]
    assert replies[0]["text"].startswith("Robot: a gripper")
    assert set(replies[1]) == {"images", "state"} and isinstance(replies[1]["images"]["top"], str)
    assert replies[2:5] == [{"result": "done"}, {"result": "rejected: x=9.000 is outside [0, 1]"}, {"ok": True}]
    assert replies[5] == {"error": "unknown op 'fly'"} and replies[6]["success"] is False
    assert replies[7]["error"].startswith("JSONDecodeError")


def test_remote_robot_runs_the_same_loop_in_another_process():
    robot = Remote(SERVE)
    try:
        first = robot.reset(blocks={"red": [0.2, 0.2], "blue": [0.5, 0.5]})
        assert first == {"instruction": "Put the red block in the green square.", "hints": "", "condition": ""}
        local = Toy(blocks={"red": (0.2, 0.2), "blue": (0.5, 0.5)})  # the scripted model plans on a twin
        assert robot.describe() == local.describe()
        assert robot.observe()["images"]["top"] == local.observe()["images"]["top"]

        class Both:  # every command goes to the remote robot and to its twin
            describe, observe, stop = robot.describe, robot.observe, robot.stop

            def act(self, command):
                local.act(command)
                return robot.act(command)
        assert run(first["instruction"], Scripted(local), Both()) == "finished"
        assert robot.score()["success"] is True
        with pytest.raises(RuntimeError, match="unknown op"):
            robot.call("fly")
    finally:
        robot.close()
    assert robot.process.returncode == 0
    with pytest.raises(RuntimeError, match="exited"):
        robot.observe()


def test_prints_from_the_robot_process_do_not_break_the_bridge(tmp_path):
    (tmp_path / "noisy.py").write_text(
        "from minirua.toy import Toy\n"
        "class Noisy(Toy):\n"
        "    def drive(self, goal):\n"
        "        print('simulator chatter')\n"
        "        return super().drive(goal)\n")
    robot = Remote([sys.executable, "-m", "minirua", "serve", "noisy:Noisy", "size=64"], cwd=tmp_path,
                   env={"PYTHONPATH": str(__import__("pathlib").Path(__file__).resolve().parents[1]), "PATH": ""})
    try:
        assert robot.act({"move": {"x": 0.6}}) == "done"
        assert robot.observe()["state"]["x"] == 0.6
    finally:
        robot.close()


def test_a_robot_process_that_stops_answering_is_ended_instead_of_waited_for(tmp_path):
    import time
    (tmp_path / "stuck.py").write_text(
        "import time\n"
        "from minirua.toy import Toy\n"
        "class Stuck(Toy):\n"
        "    def drive(self, goal):\n"
        "        time.sleep(60)\n")
    robot = Remote([sys.executable, "-m", "minirua", "serve", "stuck:Stuck", "size=64"], patience=2, cwd=tmp_path,
                   env={"PYTHONPATH": str(__import__("pathlib").Path(__file__).resolve().parents[1]), "PATH": ""})
    assert robot.describe().startswith("Robot")  # a request that is answered in time is not cut short
    started = time.monotonic()
    with pytest.raises(RuntimeError, match="did not answer within 2 s"):
        robot.act({"move": {"x": 0.6}})
    assert time.monotonic() - started < 10 and robot.process.wait(5) is not None
