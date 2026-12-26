"""The RoboTwin two-arm adapter against a fake pair of arms with RoboTwin's robot interface: no simulator."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("PIL")

from scipy.spatial.transform import Rotation  # noqa: E402

from minirua.robots.robotwin import TwoArms  # noqa: E402

FORWARD = np.array([[0., 1, 0], [1, 0, 0], [0, 0, -1]]).T  # pointing level toward +y, fingers closing along +x


class Joint:
    def __init__(self, link=""):
        self.link = link

    def get_child_link(self):
        return SimpleNamespace(get_name=lambda: self.link)


class Pair:
    """Two arms whose "joints" are the end pose itself (position, then quaternion w x y z). Each has what the adapter
    uses of RoboTwin's planner: inverse kinematics for one pose, the robot's contacts with itself, and the timing of
    a path. The fingertip point has no solution past y = reach."""

    def __init__(self, mirrored=False):
        for side, x in (("left", -.3), ("right", .3)):
            pose = [x, -.3, 1., *self.quat(FORWARD @ np.diag([1., -1., -1.]) if mirrored else FORWARD)]  # mirrored: the fingers' axis is -x
            joint = Joint()
            setattr(self, side, {"joints": pose, "real": list(pose), "grip": 1., "finger": Joint(side + " finger a")})
            setattr(self, side + "_gripper_scale", (0., .04))
            setattr(self, side + "_gripper", [[getattr(self, side)["finger"], 1., 0.], [Joint(side + " finger b"), -1., 0.]])
            setattr(self, side + "_entity_origion_pose", SimpleNamespace(p=np.array([x, -.65, .75])))
            setattr(self, side + "_entity", SimpleNamespace(
                get_qpos=lambda s=side: [*getattr(self, s)["real"], .008 + .032 * max(getattr(self, s)["grip"], self.held.get(s, 0.))],  # shut reads 0.008
                get_active_joints=lambda s=side, j=joint: [j] * 7 + [getattr(self, s)["finger"]]))
            setattr(self, side + "_mplib_planner", SimpleNamespace(TOPP=self.timed, planner=self.model(side)))
            setattr(self, f"get_{side}_tcp_pose", lambda s=side: self.tcp(s))
            setattr(self, f"get_{side}_arm_jointState", lambda s=side: [*getattr(self, s)["joints"], getattr(self, s)["grip"]])
            setattr(self, f"get_{side}_arm_real_jointState", lambda s=side: [*getattr(self, s)["real"], getattr(self, s)["grip"]])
        self.held, self.plans, self.sag, self.floor, self.reach = {}, 0, 0., 0., 9.

    @staticmethod
    def quat(R):
        x, y, z, w = Rotation.from_matrix(R).as_quat()
        return [w, x, y, z]

    @staticmethod
    def R(q):
        return Rotation.from_quat([q[1], q[2], q[3], q[0]]).as_matrix()

    def tcp(self, side):
        pose = getattr(self, side)["real"]
        return [*(np.array(pose[:3]) + .12 * self.R(pose[3:])[:, 0]), *pose[3:]]

    def _trans_from_gripper_to_endlink(self, pose, arm_tag=None):
        return SimpleNamespace(p=np.array(pose[:3]), q=np.array(pose[3:]))

    def timed(self, points, step):
        """Ten samples a segment: (times, positions, velocities, accelerations, duration), as mplib's TOPP returns."""
        self.plans += 1
        positions = np.array([a + (b - a) * (i + 1) / 10 for a, b in zip(points[:-1], points[1:]) for i in range(10)])
        return None, positions, np.zeros_like(positions), None, None

    def model(self, side):
        base = SimpleNamespace(inv=lambda: type("Inverse", (), {"__mul__": lambda self, pose: pose})())

        def solve(link, goal, q):
            quat = np.array(goal.q) * (1 if np.dot(goal.q, q[3:7]) >= 0 else -1)  # the same turn has two signs: stay on the nearer one
            found = (np.array(goal.p) + .12 * self.R(goal.q)[:, 0])[1] <= self.reach + 1e-9
            return np.array([*goal.p, *quat, q[7]]), found, None

        def touching(q):
            """The two grippers touch when both fingertip points are within 3 cm of x = 0; a shut gripper's fingers touch each other."""
            xs = {s: (np.array(q[:3]) + .12 * self.R(q[3:7])[:, 0])[0] if s == side else self.tcp(s)[0] for s in ("left", "right")}
            hits = [("left hand", "right hand")] if all(abs(x) < .03 for x in xs.values()) else []
            hits += [(s + " finger a", s + " finger b") for s in ("left", "right") if getattr(self, s)["grip"] < .05]
            return [SimpleNamespace(link_name1=a, link_name2=b) for a, b in hits]

        return SimpleNamespace(robot=SimpleNamespace(get_base_pose=lambda: base), move_group_link_id=0, move_group_joint_indices=range(7),
                               pinocchio_model=SimpleNamespace(compute_IK_CLIK=solve), check_for_self_collision=touching)

    def set_arm_joints(self, target, speed, side):
        getattr(self, side)["joints"] = list(target)
        getattr(self, side)["real"] = [target[0], target[1], max(target[2] - self.sag, self.floor), *target[3:]]  # the arm gives under its weight; a floor stops it

    def set_gripper(self, value, side):
        getattr(self, side)["grip"] = value


def pair(mirrored=False, **kw):
    robot = Pair(mirrored)
    views = {name: {"rgb": np.zeros((4, 6, 3), np.uint8), "cam2world_gl": np.array([[1., 0, 0, 0], [0, .6, -.8, 0], [0, .8, .6, 0], [0, 0, 0, 1]])}
             for name in ("head_camera", "left_camera", "right_camera")}
    task = SimpleNamespace(robot=robot, scene=SimpleNamespace(step=lambda: None), get_obs=lambda: {"observation": views})
    return TwoArms(task, **kw), robot


def test_the_card_names_both_arms_and_nothing_about_objects():
    arms, _ = pair()
    card = arms.describe()
    assert "left arm's base is at [-0.3, -0.65, 0.75]" in card and "the right one toward +y" in card
    assert "the left gripper tilts toward +y" in pair(mirrored=True)[0].describe()
    assert "'head' is fixed. It looks toward +y" in card and "'left_wrist' is on the left gripper" in card
    assert '"lx": 0.0' in card and '"rgrip": 0.0' in card and "lpitch in [0.0, 1.6]" in card
    state = arms.observe()["state"]
    assert set(state) == {s + a for s in "lr" for a in ("x", "y", "z", "yaw", "pitch", "grip", "open")}
    assert state["lpitch"] == 1.57 and state["lyaw"] == 0 and state["lgrip"] == -1 and state["lopen"] == 1
    source = (Path(__file__).resolve().parents[1] / "minirua/robots/robotwin.py").read_text()
    assert "check_success" not in source and "get_pose" not in source and "actor" not in source


def test_one_arm_moves_and_the_other_holds():
    arms, robot = pair()
    before = arms.observe()["state"]
    assert arms.act({"move": {"lx": -.2, "ly": -.05, "lz": .9}}) == "done"
    after = arms.observe()["state"]
    assert (after["lx"], after["ly"], after["lz"]) == (-.2, -.05, .9) and after["lpitch"] == 1.57
    assert all(after[k] == before[k] for k in before if k.startswith("r")) and robot.plans == 1


def test_both_arms_move_in_one_command_and_turn_as_asked():
    arms, _ = pair()
    assert arms.act({"move": {"lz": .95, "lpitch": 0, "rx": .2, "rpitch": .8, "ryaw": 1.}}) == "done"
    state = arms.observe()["state"]
    assert (state["lz"], state["lpitch"], state["rx"], state["rpitch"], state["ryaw"]) == (.95, 0, .2, .8, 1.)
    at, R = arms.tcp("left")
    assert np.allclose(R[:, 0], [0, 0, -1], atol=1e-6)  # pitch 0 points straight down
    at, R = arms.tcp("right")
    assert np.allclose(R[:, 0], Rotation.from_euler("z", 1.).apply([0, np.sin(.8), -np.cos(.8)]), atol=1e-6)
    assert arms.act({"move_by": {"lyaw": .5}}) == "done" and arms.observe()["state"]["lyaw"] == .5


def test_a_gripper_whose_fingers_axis_is_mirrored_starts_at_yaw_0_and_keeps_its_wrist():
    arms, robot = pair(mirrored=True)
    state, start = arms.observe()["state"], arms.tcp("left")[1]
    assert state["lyaw"] == 0 and state["lpitch"] == 1.57
    assert np.allclose(arms.facing("left", 0, np.pi / 2), start, atol=1e-6)  # the start pose is yaw 0 at its own pitch
    assert arms.act({"move": {"lz": .9}}) == "done" and np.allclose(arms.tcp("left")[1], start, atol=1e-3)
    assert arms.act({"move": {"lpitch": 0}}) == "done" and np.allclose(arms.tcp("left")[1][:, 0], [0, 0, -1], atol=1e-6)


def test_a_target_out_of_reach_is_refused_and_the_reply_says_how_far_the_line_goes():
    arms, robot = pair()
    robot.reach = 0.
    plans = robot.plans
    result = arms.act({"move": {"ry": .2, "rpitch": 0}})
    state = arms.observe()["state"]
    assert result.startswith("stalled: ry is -0.180, not 0.200") and (state["ry"], state["rpitch"]) == (-.18, 1.57) and robot.plans == plans
    assert "No straight path to that target for the right arm, so it did not move: a point on the way is out of its reach" in result
    far = json.loads(result[result.index("as far as ") + 10:result.rindex("}") + 1])
    assert set(far) == {"rx", "ry", "rz", "ryaw", "rpitch"} and -.02 < far["ry"] <= 0 and far["rx"] == .3 and 0 < far["rpitch"] < 1.57
    assert arms.act({"move": far}) == "done" and arms.act({"move": {"ry": -.1}}) == "done"
    robot.reach = -1.
    assert "as far as" not in arms.act({"move": {"ry": 0}})  # not even the first point of the line: nothing to offer


def test_yaw_turns_the_short_way_round():
    arms, robot = pair()
    assert arms.act({"move": {"lpitch": 0, "lyaw": 3.}}) == "done"
    steps = arms.steps
    assert arms.act({"move": {"lyaw": -3.1}}) == "done" and arms.steps - steps < 12  # 0.18 rad on, not 6.1 rad back


def test_an_arm_that_settles_short_is_sent_on_by_what_is_missing():
    arms, robot = pair()
    robot.sag = .006
    assert arms.act({"move": {"lz": .9}}) == "done"
    assert abs(arms.observe()["state"]["lz"] - .9) <= .001 and robot.plans == 2  # the plan, and one more aimed 6 mm higher


def test_an_arm_that_is_blocked_is_not_pushed_further():
    arms, robot = pair()
    robot.floor = 1.  # the end pose cannot go below 1.0: the fingertip point stops 5 cm above a target at 0.83
    assert arms.act({"move": {"lpitch": 0}}) == "done"
    plans = robot.plans
    result = arms.act({"move": {"lz": .83}})
    assert result.startswith("stalled: lz is 0.880, not 0.830") and "No straight path" not in result and robot.plans == plans + 1


def test_an_arm_held_back_far_from_where_its_joints_were_sent_stops_there_and_stops_pressing():
    arms, robot = pair()
    assert arms.act({"move": {"lpitch": 0}}) == "done"
    robot.floor = .9  # the end pose can come down 10 cm and no further
    result = arms.act({"move": {"lz": .62}})  # asks for 26 cm
    assert result.startswith("stalled: lz is 0.780, not 0.620") and "No straight path" not in result
    assert max(abs(a - b) for a, b in zip(robot.left["joints"], robot.left["real"])) < .16  # not still sent 26 cm below the floor
    assert arms.act({"move": {"lz": .95}}) == "done"


def test_a_move_that_would_run_the_robot_into_itself_is_refused_and_shut_fingers_are_not_that():
    arms, robot = pair()
    assert arms.act({"move": {"lx": -.01, "lpitch": 0}}) == "done"
    result = arms.act({"move": {"rx": .01, "rpitch": 0}})  # the left gripper is in the middle: the right one cannot come there too
    assert "for the right arm, so it did not move: on the way the robot would run into itself." in result
    assert .03 <= json.loads(result[result.index("as far as ") + 10:result.rindex("}") + 1])["rx"] < .05
    robot.right["joints"][0] = robot.right["real"][0] = .02  # however they came to touch, moving apart is not refused
    assert arms.act({"move": {"rx": .2}}) == "done"
    assert arms.act({"move": {"rgrip": 1}}) == "done" and arms.act({"move": {"rz": .9}}) == "done"  # shut on nothing, then lifted
    inner = robot.right_mplib_planner.planner
    assert [h.link_name1 for h in inner.check_for_self_collision(robot.right_entity.get_qpos())] == ["right finger a"]
    assert arms.contacts(inner, robot.right_entity.get_qpos()) == set()  # the planner's model has the fingers touching; that is not a contact


def test_an_arm_pushed_into_a_roll_the_axes_cannot_say_can_still_move():
    arms, robot = pair()
    rolled = robot.quat(robot.R(robot.left["real"][3:]) @ Rotation.from_euler("x", 1.3).as_matrix())  # about its own pointing line
    robot.left["joints"][3:] = robot.left["real"][3:] = rolled
    assert arms.act({"move": {"lz": .9}}) == "done"  # the first point of the line may be far in joint angles
    assert np.allclose(arms.tcp("left")[1], arms.facing("left", 0, np.pi / 2), atol=1e-3)


def test_the_gripper_closes_slowly_and_reports_what_it_holds():
    arms, robot = pair()
    robot.held["left"] = .5  # something half the gripper's width is between the left fingers
    steps = arms.steps
    assert arms.act({"move": {"lgrip": 1, "rgrip": 1}}) == "done" and arms.steps - steps >= 12
    state = arms.observe()["state"]
    assert (state["lgrip"], state["rgrip"], state["lopen"], state["ropen"]) == (1, 1, .5, 0)


def test_the_step_budget_ends_the_episode():
    arms, _ = pair(steps=20)
    assert arms.act({"wait": 1.}) == "done" and arms.act({"wait": 1.}) == "ended: the episode is over"


def test_the_episode_list_has_one_case_per_task_and_setting():
    from bench.robotwin import episodes
    listed = json.loads((Path(__file__).resolve().parents[1] / "bench/sets/robotwin100.json").read_text())
    assert len(listed) == 100 and all(e["instruction"] and isinstance(e["seed"], int) for e in listed)
    for suite in ("clean", "randomized"):
        cases = episodes(suite)
        assert len(cases) == 50 and list(cases) == sorted(cases) and all(len(v) == 1 for v in cases.values())


def test_a_task_counts_once_its_check_has_held_even_if_it_no_longer_does():
    from bench.robotwin import Episode
    arms, robot = pair()
    task = arms.task
    task.check_success = lambda: arms.pose()["lz"] < .92  # true only while the left gripper is low: a tap
    episode = Episode(task, arms, "tap")
    assert episode.score() == {"success": False, "at_end": False, "held_at": None, "ended": False, "steps": 0}
    assert arms.act({"move": {"lz": .9}}) == "done" and arms.act({"move": {"lz": 1.}}) == "done"
    score = episode.score()
    assert score["success"] is True and score["at_end"] is False and not arms.ended
    assert 0 < score["held_at"] < score["steps"]  # when it first held, for reading an episode afterwards
