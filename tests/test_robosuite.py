"""The robosuite arm adapter against a fake arm whose controller reads its deltas in a turned base frame: no simulator."""
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("PIL")

from scipy.spatial.transform import Rotation  # noqa: E402

from minirua.robots.robosuite import Arm, aim, axis  # noqa: E402

DOWN = np.diag([1., -1., -1.])


class Bench:
    """An arm on a base that is turned a quarter turn about z; its fingers close along the hand's own y."""

    def __init__(self, frame="base"):
        self.base = Rotation.from_euler("z", math.pi / 2).as_matrix()
        self.eef, self.R, self.grip = np.array([0., 0., 1.]), DOWN.copy(), -1.
        cameras = {"agentview": np.array([[0., 0, 1], [1, 0, 0], [0, 1, 0]]),     # looks toward -x: right is +y
                   "robot0_eye_in_hand": np.array([[0., 1, 0], [1, 0, 0], [0, 0, 1]])}  # looks down: up is +x
        data = SimpleNamespace(get_camera_xmat=lambda name: cameras[name].T.copy().T,
                               geom_xpos={0: None, 1: None})
        self.sim = SimpleNamespace(model=SimpleNamespace(geom_name2id={"left_pad": 0, "right_pad": 1}.__getitem__), data=data,
                                   render=lambda camera_name, width, height: np.zeros((height, width, 3), np.uint8))
        gripper = SimpleNamespace(important_geoms={"left_fingerpad": ["left_pad"], "right_fingerpad": ["right_pad"]})
        self.robots = [SimpleNamespace(name="UR5e", gripper={"right": gripper}, base_ori=self.base, base_pos=np.array([-.56, 0, .9]),
                                       part_controllers={"right": SimpleNamespace(input_ref_frame=frame)})]
        self.frame = self.base if frame == "base" else np.eye(3)
        self.place()

    def place(self):
        half = self.R @ np.array([0., .04 if self.grip < 0 else .01, 0.])
        self.sim.data.geom_xpos[0], self.sim.data.geom_xpos[1] = self.eef - half, self.eef + half

    def obs(self):
        image = np.zeros((4, 4, 3), np.uint8)
        return {"robot0_eef_pos": self.eef.copy(), "robot0_eef_quat": Rotation.from_matrix(self.R).as_quat(),
                "robot0_gripper_qvel": np.zeros(2), "agentview_image": image, "robot0_eye_in_hand_image": image,
                "cube_pos": np.zeros(3)}

    def step(self, a):
        self.eef = self.eef + self.frame @ a[0:3] * .025
        self.R = Rotation.from_rotvec(self.frame @ a[3:6] * .25).as_matrix() @ self.R
        self.grip = a[6]
        self.place()
        return self.obs(), 0, False, {}


@pytest.mark.parametrize("frame", ["base", "world"])
def test_moves_are_in_the_world_frame_whatever_frame_the_controller_reads(frame):
    env = Bench(frame)
    arm = Arm(env, env.obs(), cameras={"front": "agentview", "wrist": "robot0_eye_in_hand"})
    assert arm.act({"move_by": {"x": .1}}) == "done" and np.allclose(env.eef, [.1, 0, 1], atol=.01)
    assert arm.act({"move": {"y": -.05, "z": .9}}) == "done" and np.allclose(env.eef, [.1, -.05, .9], atol=.01)
    assert arm.act({"move": {"yaw": 1.2}}) == "done" and abs(arm.pose()["yaw"] - 1.2) < .06
    line = env.sim.data.geom_xpos[1] - env.sim.data.geom_xpos[0]
    assert abs(math.remainder(math.atan2(line[1], line[0]) - (1.2 + math.pi / 2), math.pi)) < .06  # the fingers turned with it


def test_the_card_is_read_off_the_robot_and_only_its_own_senses_reach_the_model():
    env = Bench()
    arm = Arm(env, env.obs(), cameras={"front": "agentview", "wrist": "robot0_eye_in_hand"})
    card = arm.describe()
    assert "a UR5e arm" in card and "8 cm apart when open" in card and "[-0.56, 0.0, 0.9]" in card
    assert "0 closes the fingers along y, 1.57 along x" in card
    assert "'front' is fixed. It looks toward -x" in card and "+y is to the right" in card
    assert "up in its image is +x and right is +y" in card
    obs = arm.observe()
    assert set(obs["state"]) == {"x", "y", "z", "yaw", "grip", "width"} and obs["state"]["width"] == .08
    assert list(obs["images"]) == ["front", "wrist"]
    assert arm.act({"move": {"grip": 1}}) == "done" and arm.observe()["state"]["width"] == .02
    assert arm.act({"look": {"wrist": [2, 2]}}) == "done" and "wrist_look" in arm.observe()["images"]
    source = (Path(__file__).resolve().parents[1] / "minirua/robots/robosuite.py").read_text()
    assert "_check_success" not in source and "obj_" not in source and "cube" not in source


def test_directions_are_named_by_their_nearest_axis():
    assert axis(np.array([.9, -.2, .3])) == "+x" and axis(np.array([.1, -.7, .9])) == "-y"
    assert "looks toward +y" in aim(np.array([[1., 0, 0], [0, 0, -1], [0, 1, 0]]).T.T, False)
