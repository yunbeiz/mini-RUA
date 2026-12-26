"""The LIBERO adapter against a fake simulator, and the converter that replays the old runs."""
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("PIL")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scipy.spatial.transform import Rotation  # noqa: E402

from minirua.robots.libero import Panda  # noqa: E402


def observation():
    return {"robot0_eef_pos": np.zeros(3), "robot0_eef_quat": np.array([1., 0, 0, 0]),
            "robot0_gripper_qpos": np.array([.04, -.04]), "robot0_gripper_qvel": np.zeros(2),
            "agentview_image": np.zeros((4, 4, 3), dtype=np.uint8),
            "robot0_eye_in_hand_image": np.zeros((4, 4, 3), dtype=np.uint8)}


def arm(**options):
    env = Mock()
    env.step.return_value = observation(), 0, False, {}
    return env, Panda(env, observation(), base=[-.5, 0, .4], **options)


def test_the_model_gets_images_and_proprioception_only():
    env, panda = arm()
    obs = panda.observe()
    assert obs["state"] == {"x": 0, "y": 0, "z": 0, "yaw": 0, "grip": -1, "width": .08}
    assert list(obs["images"]) == ["front", "wrist"] and obs["images"]["front"].startswith(b"\x89PNG")
    card = panda.describe()
    assert "Nothing in the state describes the objects" in card and "at [-0.5, 0.0, 0.4]" in card
    assert "Tips" not in card and "rim" not in card  # facts about the robot only; experience goes in its memory
    assert "'front' is fixed" in card and "'wrist' is on the gripper, looking down" in card and "at the latest after 4 s" in card
    assert '{"move": {"x": 0.0, "y": 0.0, "z": 0.0, "yaw": 0.0, "grip": 0.0}}' in card and '{"look"' in card
    source = (ROOT / "minirua/robots/libero.py").read_text()
    assert not any(word in source for word in ("objects_dict", "fixtures_dict", "_check_success", "site_xpos"))


def test_a_camera_can_be_sent_smaller_than_it_is_rendered():
    from PIL import Image
    import io
    env, panda = arm(shrink={"wrist": 2})
    sizes = {name: Image.open(io.BytesIO(data)).size for name, data in panda.observe()["images"].items()}
    assert sizes == {"front": (4, 4), "wrist": (2, 2)}


def test_any_number_of_cameras():
    env = Mock()
    o = {**observation(), "sideview_image": np.zeros((4, 4, 3), dtype=np.uint8)}
    panda = Panda(env, o, base=[0, 0, 0], cameras={"side": "sideview"})
    assert list(panda.observe()["images"]) == ["side"] and "'side' is the simulator camera sideview." in panda.describe()


def test_slow_image_work_runs_only_on_the_images_that_are_read():
    from PIL import Image
    import io
    from bench.libero import late

    class Core:  # like LIBERO-Plus: every step corrupts the front image when the task carries noise
        noise, calls = 7, 0

        def __init__(self):
            self.env = Mock()
            self.env.step.side_effect = lambda action: (observation(), 0, False, {})

        def step(self, action):
            obs = self.env.step(action)
            if self.noise != 0:
                Core.calls += 1
                obs[0]["agentview_image"] = np.full((4, 4, 3), 10 * self.noise, dtype=np.uint8)
            return obs

    core = Core()
    spoil = late(core)
    panda = Panda(core, core.step(None)[0], base=[0, 0, 0], late=spoil)
    for _ in range(5):
        panda.drive({"x": .1, "y": 0, "z": 0, "yaw": 0, "grip": -1})
    assert Core.calls == 0 and core.noise == 0  # the steps ran without it
    shade = lambda: {name: Image.open(io.BytesIO(data)).getpixel((0, 0))[0] for name, data in panda.observe()["images"].items()}
    assert shade() == {"front": 70, "wrist": 0} and Core.calls == 1  # the image that is read got it, by the same code
    assert shade() == {"front": 70, "wrist": 0} and Core.calls == 1  # once for one observation
    panda.drive({"x": .1, "y": 0, "z": 0, "yaw": 0, "grip": -1})
    assert shade()["front"] == 70 and Core.calls == 2


def test_tracker_matches_the_old_one():
    env, panda = arm(steps=2, patience=None, fingers=None, lean=None)
    every = ["x", "y", "z", "yaw", "grip"]
    assert panda.drive({"x": .003, "y": -1, "z": 0, "yaw": 0, "grip": -1})
    np.testing.assert_allclose(env.step.call_args[0][0], [.00075, -.25, 0, 0, 0, 0, -1], atol=1e-5)  # 1.25 cm stride
    assert panda.reached({"x": 0, "y": 0, "z": .005, "yaw": 0, "grip": -1}, every)  # within 1 cm, fingers long settled
    assert panda.reached({"x": 0, "y": 0, "z": 0, "yaw": 3.1, "grip": -1}, every)  # a half turn is the same grasp
    assert not panda.reached({"x": 0, "y": 0, "z": .02, "yaw": 0, "grip": -1}, every)
    assert not panda.reached({"x": 0, "y": 0, "z": 0, "yaw": .5, "grip": -1}, every)
    panda.stop()
    np.testing.assert_allclose(panda.setpoint, 0)  # stop revokes the setpoint's lead
    assert not panda.drive({"x": 0, "y": 0, "z": 0, "yaw": 1.2, "grip": 1})  # step budget reached
    np.testing.assert_allclose(env.step.call_args[0][0][3:6], [0, 0, .4], atol=1e-9)  # 1.2 rad about +z, clipped
    assert panda.ended
    assert panda.act({"move": {"z": .1}}) == "ended: the episode is over" and env.step.call_count == 2


def test_the_gripper_can_lean_when_asked_to():
    env, upright = arm()
    assert "roll" not in upright.describe() and "roll" not in upright.observe()["state"]  # as before by default
    assert upright.act({"move": {"pitch": .3}}).startswith("rejected: unknown axis")
    env, panda = arm(tilt=True)
    assert "pitch in [-1.2, 1.2]" in panda.describe() and "lean the gripper away from straight down" in panda.describe()
    assert panda.observe()["state"] == {"x": 0, "y": 0, "z": 0, "yaw": 0, "grip": -1, "roll": 0, "pitch": 0, "width": .08}
    panda.drive({"x": 0, "y": 0, "z": 0, "yaw": 0, "grip": -1, "roll": 0, "pitch": .2})
    np.testing.assert_allclose(env.step.call_args[0][0][3:6], [0, .4, 0], atol=1e-9)  # 0.2 rad about +y, scaled
    panda.drive({"x": 0, "y": 0, "z": 0, "yaw": 0, "grip": -1, "roll": -.1, "pitch": 0})
    np.testing.assert_allclose(env.step.call_args[0][0][3:6], [-.2, 0, 0], atol=1e-9)
    panda.drive({"x": 0, "y": 0, "z": 0, "yaw": 3.1, "grip": -1, "roll": 0, "pitch": 0})  # upright: the short way round
    assert abs(env.step.call_args[0][0][5]) < .1
    panda.drive({"x": 0, "y": 0, "z": 0, "yaw": 3.1, "grip": -1, "roll": 0, "pitch": .5})  # leaning: a real half turn
    assert np.abs(env.step.call_args[0][0][3:6]).max() == pytest.approx(.4)
    leaning = Rotation.from_euler("ZYX", [.4, .3, -.2]).as_matrix() @ np.diag([1., -1., -1.])
    panda.obs = {**observation(), "robot0_eef_quat": Rotation.from_matrix(leaning).as_quat()}
    pose = panda.pose()
    assert (round(pose["yaw"], 6), round(pose["pitch"], 6), round(pose["roll"], 6)) == (.4, .3, -.2)


def test_the_robot_can_say_how_much_time_is_left():
    env, panda = arm(steps=100)
    assert "left" not in panda.observe()["state"] and "Time:" not in panda.describe()  # off by default
    env, panda = arm(steps=100, clock=True)
    assert "this task has 5 s of robot motion in all" in panda.describe()
    assert panda.observe()["state"]["left"] == 5
    panda.act({"wait": 1})
    assert panda.observe()["state"]["left"] == 4


def test_commands_through_the_kit():
    env, panda = arm()
    assert panda.act({"move": {"z": .005}}) == "done"  # already within 1 cm
    assert panda.act({"move": {"yaw": 3.1}}) == "done"  # used to be rejected: yaw outside [-1.6, 1.6]
    assert panda.act({"move": {"z": .3}}) == "stalled: z is 0.000, not 0.300 (blocked or out of reach)"
    assert env.step.call_count == 1 + 1 + 10  # it gave up after ten steps without motion, not after 4 s
    assert panda.act({"move": {"grip": 1}}) == "done" and panda.pose()["grip"] == 1  # done once the fingers settle
    trembling = {**observation(), "robot0_gripper_qvel": np.array([.1, .1])}  # fingers squeezing a thin rim
    env.step.return_value = trembling, 0, False, {}
    before = env.step.call_count
    assert panda.act({"move": {"grip": -1}}) == "done" and env.step.call_count - before == 21  # one second, then done
    env.step.return_value = observation(), 0, True, {}  # the simulator says the task is done
    assert panda.act({"wait": 0.1}) == "done" and not panda.ended  # a real robot gets no such signal
    panda.stop_on_done = True  # the standard LIBERO convention, on request
    assert panda.act({"wait": 1}) == "ended: the episode is over"
    panda.ended = False
    env.env.sim.render.return_value = np.zeros((8, 8, 3), dtype=np.uint8)
    assert panda.act({"look": {"wrist": [3, 1]}}) == "done"
    assert env.env.sim.render.call_args.kwargs == {"camera_name": "robot0_eye_in_hand", "width": 8, "height": 8}
    assert panda.act({"look": "wrist"}).startswith("rejected")
    assert list(panda.observe()["images"]) == ["front", "wrist", "wrist_look"]


def test_no_way_to_hand_the_model_ground_truth():
    import inspect
    assert not {"extra", "extra_card", "oracle"} & set(inspect.signature(Panda.__init__).parameters)
    for path in ("minirua/robots/libero.py", "bench/libero.py", "bench/run.py"):
        assert "oracle" not in (ROOT / path).read_text().lower()


def test_old_replies_convert_to_new_commands():
    from bench.replay import convert, outcome
    turns = json.loads((ROOT / "tests/old_turns.json").read_text())  # a real GPT-6 Astra episode from LIBERO-PRO
    plans = [convert(t["reply"]) for t in turns]
    assert plans[0] is None and turns[0]["result"].startswith("rejected")  # the reply that was sent twice
    assert [len(p) for p in plans[1:]] == [4, 4, 5, 5]
    assert plans[1][2] == {"move": {"x": -0.263, "y": -0.158, "z": 0.478, "yaw": 1.57, "grip": 1}}
    assert convert('{"finish":true}') == [{"finish": True}] and convert('{"keep":true,"note":"wait"}') == []
    assert convert('{"move":{"x":0,"y":0,"z":1,"yaw":2.1,"grip":1}}') is None  # rejected then, so skipped now
    assert outcome(["done"] * 4, 4) == turns[1]["result"] == "done (4 targets)"
    assert outcome(["done", "stalled: z is 0.52, not 0.515"], 4) == turns[2]["result"] == "stalled at target 2 of 4"
    assert outcome(["done", "ended: the episode is over"], 5) == turns[4]["result"] == "environment_ended"
