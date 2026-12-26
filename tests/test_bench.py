"""The benchmark side, on the toy world: the CLI-agent relay, the watcher and the command line."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def test_the_runner_takes_one_thing_from_the_simulator_the_final_verdict():
    from bench.run import Watched
    from minirua.toy import make
    ep = make()
    clock = iter(range(100))
    robot = Watched(ep.robot, lambda: next(clock))
    for command in ({"move": {"x": 0.3, "y": 0.25}}, {"move": {"grip": 1}}, {"move": {"x": 0.75, "y": 0.7}}, {"move": {"grip": 0}}):
        assert robot.act(command) == "done"
    assert (robot.first, robot.count) == (0, 4) and robot.describe() == ep.robot.describe()
    assert ep.score()["success"] is True
    for path in ("bench/libero.py", "bench/robocasa.py", "bench/run.py", "bench/cli_agent.py", "bench/digest.py"):
        source = (ROOT / path).read_text()
        assert not any(word in source for word in ("objects_dict", "site_xpos", "hidden.json", "geom_xpos")), path


def test_cli_agents_reach_the_same_robot(tmp_path):
    from bench.cli_agent import CLIENT, PROMPT, Relay
    from minirua.toy import Toy
    toy = Toy()
    relay = Relay(toy, tmp_path, batch=8)
    (tmp_path / "robot").write_text(CLIENT)

    def robot(*args):
        proc = subprocess.Popen([sys.executable, str(tmp_path / "robot"), *args], stdout=subprocess.PIPE, text=True)
        while proc.poll() is None:
            relay.serve_once()
        return proc.stdout.read()
    assert robot("observe").startswith('State: {"x": 0.5, "y": 0.5, "grip": 0.0}\nImages refreshed: top.png')
    assert (tmp_path / "top.png").read_bytes().startswith(b"\x89PNG")
    text = robot("act", '[{"move": {"x": 0.3, "y": 0.25}}, {"move": {"grip": 1}}, {"move": {"x": 5}}]')
    assert text.startswith("Result: done; done; rejected: x=5.000 is outside [0, 1]\nState: ") and toy.held == "red"
    assert robot("act", "nothing").startswith("Result: rejected: reply with exactly one JSON command")
    assert robot("act", '{"finish": true}') == "Finished. Stop now.\n" and relay.finished
    assert "episode is over" in robot("observe") and len(relay.requests) == 5
    assert "./robot act" in PROMPT.format(task="t", robot=toy.describe(), hints="", batch=8)


def test_demo_from_the_command_line(tmp_path):
    done = subprocess.run([sys.executable, "-m", "minirua", "demo", "--trace", str(tmp_path / "demo")], cwd=ROOT,
                          capture_output=True, text=True)
    assert done.returncode == 0 and "exit: finished   success: True" in done.stdout
    assert (tmp_path / "demo" / "trajectory.json").exists()


def test_episode_sets_cover_the_design():
    sets = json.loads((ROOT / "bench/sets/episodes.json").read_text())
    from bench.run import span
    assert sum(len(span(sets[k]["tasks"])) * len(span(sets[k]["inits"])) for k in sets if k.startswith("t40")) == 40
    assert sum(len(span(sets[k]["tasks"])) for k in sets if k.startswith("d-hard")) == 14
    assert len(span(sets["t-ext"]["tasks"])) * len(span(sets["t-ext"]["inits"])) == 40
    cases = {c["task_index"] for c in json.loads((ROOT / "bench/sets/max10.json").read_text())}
    assert cases == set(span(sets["t40-max"]["tasks"]))


def test_what_counts_as_done_is_read_from_the_task_file_without_naming_anything():
    from bench.libero import done
    table = "living_room_table"
    pudding = {"goal_state": [["on", "porcelain_mug_1", "plate_1"], ["on", "chocolate_pudding_1", f"{table}_plate_right_region"]],
               "regions": {f"{table}_plate_right_region": {"target": table, "ranges": [[0.1, 0.05, 0.2, 0.15]]},
                           f"{table}_plate_init_region": {"target": table, "ranges": [[0.125, -0.025, 0.175, 0.025]]}}}
    text = done(pudding)
    assert text == ("Done means: What goes on another object must rest on it with the two centres within 3 cm of each other. "
                    "What goes on the table beside another thing must rest with its centre inside a 10 cm by 10 cm patch of "
                    "table (that other thing's 'right' region), centred 10 cm in +y from where that other thing's centre starts.")
    assert not any(word in text for word in ("mug", "pudding", "plate"))  # a fork may have reworded them on purpose
    drawer = {"goal_state": [["close", "white_cabinet_1_bottom_region"], ["in", "akita_black_bowl_1", "white_cabinet_1_bottom_region"]],
              "regions": {"white_cabinet_1_bottom_region": {"target": "white_cabinet_1", "ranges": []}}}
    assert done(drawer) == ("Done means: What has to be closed must end fully closed. What goes inside something must rest "
                            "in it with its centre inside that space (its 'bottom' region).")
    pots = {"goal_state": [["on", "moka_pot_1", "flat_stove_1_cook_region"], ["on", "moka_pot_2", "flat_stove_1_cook_region"],
                           ["turnon", "flat_stove_1"]],
            "regions": {"flat_stove_1_cook_region": {"target": "flat_stove_1", "ranges": []}}}
    assert done(pots) == ("Done means: What goes on a part of something larger must rest there with its centre inside that "
                          "part (its 'cook' region). What has to be turned on must be on at the end.")
    assert done({}) == "" and done({"goal_state": [["on", "a_1", "b_1"], ["on", "c_1", "d_1"]], "regions": {}}).count("3 cm") == 1


def test_claude_code_output_tokens_come_from_its_closing_summary(tmp_path):
    """A message's usage in Claude Code's event stream is written when the message starts, so summing those
    undercounts output about fiftyfold; the closing summary has the whole count and the CLI's own bill."""
    from bench.cli_agent import usage
    use = lambda out, read, write: {"input_tokens": 2, "output_tokens": out, "cache_read_input_tokens": read, "cache_creation_input_tokens": write}
    events = [{"type": "assistant", "message": {"id": "a", "usage": use(8, 1000, 200), "content": [{"type": "tool_use"}]}},
              {"type": "assistant", "message": {"id": "b", "usage": use(5, 1200, 100), "content": []}}]
    (tmp_path / "events.jsonl").write_text("\n".join(json.dumps(e) for e in events))
    stopped = usage("claude", "us.anthropic.claude-opus-5-6", tmp_path)  # no summary: the sum is a floor, priced at list prices
    assert stopped["output"] == 13 and stopped["output_from"] == "messages"
    assert stopped["cost"] == pytest.approx((4 * 4 + 300 * 5 + 2200 * .2 + 13 * 20) / 1e6)
    events.append({"type": "result", "usage": {"output_tokens": 900}, "total_cost_usd": 0.0321})
    (tmp_path / "events.jsonl").write_text("\n".join(json.dumps(e) for e in events))
    done = usage("claude", "us.anthropic.claude-opus-5-6", tmp_path)
    assert done["output"] == 900 and done["output_from"] == "summary" and done["cost"] == 0.0321 and done["reported_cost"]
    assert done["input"] == 2504 and done["cached"] == 2200 and done["calls"] == 2 and done["tool_calls"] == 1
