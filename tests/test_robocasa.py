"""The RoboCasa adapter against a fake arm-on-wheels: no simulator needed."""
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("PIL")

from minirua.robots.robocasa import PandaOmron  # noqa: E402


class Kitchen:
    def __init__(self):
        split = {"right": (0, 6), "right_gripper": (6, 7), "base": (7, 10), "torso": (10, 11)}
        controller = SimpleNamespace(_action_split_indexes=split, action_limits=(np.zeros(12), np.zeros(12)))
        self.robots = [SimpleNamespace(composite_controller=controller)]
        self.eef, self.base, self.yaw = np.array([1., 0., 1.]), np.array([.5, 0., .7]), 0.

    def obs(self):
        image = np.zeros((4, 4, 3), np.uint8)
        return {"robot0_eef_pos": self.eef.copy(), "robot0_eef_quat": np.array([0, 0, 0, 1.]),
                "robot0_base_pos": self.base.copy(), "robot0_gripper_qpos": np.array([.04, -.04]),
                "robot0_base_quat": np.array([0, 0, math.sin(self.yaw / 2), math.cos(self.yaw / 2)]),
                "robot0_agentview_left_image": image, "robot0_agentview_right_image": image,
                "robot0_eye_in_hand_image": image, "cup_pos": np.zeros(3)}

    def step(self, a):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        if a[-1] > 0:  # base mode: the arm rides along
            shift = R @ np.array([a[7], a[8], 0]) * .025
            self.base, self.eef, self.yaw = self.base + shift, self.eef + shift, self.yaw + a[9] * .05
        else:  # arm mode: deltas arrive in the base frame
            self.eef = self.eef + R @ a[0:3] * .025
        return self.obs(), 0, False, {}


def test_arm_and_base_share_one_command_set():
    env = Kitchen()
    robot = PandaOmron(env, env.obs())
    assert robot.act({"move": {"x": 1.1, "z": .9}}) == "done" and abs(robot.pose()["x"] - 1.1) < .01
    assert robot.act({"drive": {"forward": .3, "turn": 1.0}}) == "done"
    pose = robot.pose()
    assert abs(pose["base_x"] - .8) < .03 and abs(pose["base_yaw"] - 1.0) < .05
    assert abs(pose["x"] - 1.4) < .04  # the gripper rode along with the base
    z = pose["z"]
    assert robot.act({"move_by": {"z": .05}}) == "done" and abs(robot.pose()["z"] - z - .05) < .01
    assert abs(robot.pose()["base_yaw"] - pose["base_yaw"]) < 1e-9  # an arm command leaves the base where it is
    assert robot.act({"move": {"base_yaw": 0.}}) == "done" and abs(robot.pose()["base_yaw"]) < .05
    assert robot.act({"drive": "far"}).startswith("rejected") and robot.act({"move": {"x": 99}}).startswith("rejected")


def test_only_the_robots_own_senses_reach_the_model():
    env = Kitchen()
    robot = PandaOmron(env, env.obs(), finished=lambda: False)
    obs = robot.observe()
    assert set(obs["state"]) == {"x", "y", "z", "yaw", "grip", "width", "base_x", "base_y", "base_yaw"}
    assert list(obs["images"]) == ["left", "right", "wrist"]
    card = robot.describe()
    assert '{"drive": {"forward": 0.2' in card and '"base_x": 0.0' in card and "Limits:" in card
    source = (Path(__file__).resolve().parents[1] / "minirua/robots/robocasa.py").read_text()
    assert "_check_success" not in source and "obj_" not in source


def test_a_blocked_move_is_pressed_harder_only_under_the_patient_rule():
    class Wall(Kitchen):  # nothing moves the gripper past x = 1.05
        def step(self, a):
            super().step(a)
            self.eef[0], self.last = min(self.eef[0], 1.05), float(a[0])
            return self.obs(), 0, False, {}

    last = {}
    for patient in (False, True):
        env = Wall()
        robot = PandaOmron(env, env.obs(), patient=patient)
        assert robot.act({"move": {"x": 1.08}}).startswith("stalled")  # 3 cm short: outside the default rule's 2 cm
        last[patient] = env.last
    assert abs(last[False] - .6) < 1e-6 and last[True] > .9  # the default rule adds no push there, the patient one does
    assert PandaOmron(Kitchen(), Kitchen().obs()).patient is False  # the default is the rule the README's RoboCasa table was run with
