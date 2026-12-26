"""RoboTwin 2.0's two-arm robot (SAPIEN) as one mini-RUA robot: camera images and proprioception, nothing else.

Runs inside RoboTwin's own Python environment. The two arms are one robot with two sets of axes, lx ... lgrip and
rx ... rgrip, so a move may send one arm or both together. A move is a straight line in those axes from where the
arm is, solved point by point with the inverse kinematics of RoboTwin's own mplib planner, timed by that planner
and played back at the simulator's 250 Hz. The planner's own paths are not used: its screw planner steps open-loop
and calls a target it cannot reach a success, and its collision test covers the table and whatever else is in the
scene, so it refused the low grasps a task needs (fingertips at the table) and every move of one arm while the
other rested on the table. What is tested here is the robot against itself (an arm folded into its own links or
into the other arm), in the planner's model of the robot; the simulator stops an arm that runs into anything else.
When a point on the line has no solution or runs the robot into itself, the arm stays where it is, and the move
reports "stalled" and the furthest point on the line it could go to. An arm
that comes to rest a little short of its target (the joint drives give under its weight) is sent on by what is
missing, at most twice and never by more than 2 cm; an arm that rests further away than that is blocked, and is
left there. This file reads nothing about the objects in the scene. Tasks and scoring are in bench/robotwin.py.
"""
import json
import math

import numpy as np

from ..kit import Kit
from .libero import png
from .robosuite import aim, axis

ARMS = {"l": "left", "r": "right"}
DOWN = np.array([0., 0., -1.])
CARD = (
    "Robot: {name}: two arms with two-finger grippers, side by side on one base, simulated in RoboTwin 2.0 at about "
    "17 control steps per second. Axes that start with l belong to the left arm, with r to the right arm. A move may "
    "name axes of one arm or of both; both arms then move at the same time.\n"
    "Frame: metres and radians in the world frame, +z up. {base}\n"
    "Cameras: {cameras}\n"
    "State, for each arm: x, y, z of the point between the fingertips; yaw, how far the gripper is turned about +z "
    "from where it started; pitch, how far it is tilted up from pointing straight down (0 is straight down, 1.57 is "
    "level; at yaw 0 the left gripper tilts toward {ltilt} and the right one toward {rtilt}, and yaw turns that "
    "with it); grip, the last gripper command (-1 open, 1 closed); open, how far the fingers really are open, from "
    "0 (shut on nothing) to 1 (fully open), so a value that stays above 0 after closing means something is between "
    "them. "
    "Nothing in the state describes the objects: find them in the images.\n"
    "Motion: a move takes the gripper of each arm it names along a straight line to its target. It is done once the "
    "gripper is within 1 cm with the fingers settled, and stalled when no straight path exists or the arm stops short.\n"
    "Reach: an arm reaches further from its base with the gripper tilted (pitch toward 1.57) than pointing straight "
    "down, and only a little past x = 0 onto the other arm's side. A move to a point it cannot reach is refused, and "
    "the reply says how far along the line it could go.")


def matrix(quat_wxyz):
    from scipy.spatial.transform import Rotation
    w, x, y, z = quat_wxyz
    return Rotation.from_quat([x, y, z, w]).as_matrix()


def turn(axis_, angle):
    from scipy.spatial.transform import Rotation
    return Rotation.from_rotvec(np.asarray(axis_, dtype=float) * angle).as_matrix()


class TwoArms(Kit):
    dt, timeout = 0.06, 150  # one control step is 15 physics steps at 250 Hz; a move may take 9 s

    def __init__(self, task, *, cameras=None, steps=2500, finished=None, pace=False, name="an AgileX Aloha"):
        """task is a RoboTwin task after setup_demo(). cameras maps the names the model sees to RoboTwin's cameras.
        finished(), if given, ends the episode when the benchmark says so; off by default, as on a real robot."""
        self.task, self.robot, self.max_steps, self.finished, self.pace = task, task.robot, steps, finished, pace
        self.cameras = cameras or {"head": "head_camera", "left_wrist": "left_camera", "right_wrist": "right_camera"}
        self.steps, self.ended = 0, False
        self.hold = {arm: list(self.joints(arm)) for arm in ARMS.values()}  # the joint targets each arm is held at
        self.fingers = dict.fromkeys(ARMS.values(), 1.)  # commanded opening on RoboTwin's scale: 0 shut, 1 open
        self.settled, self.goals = dict.fromkeys(ARMS.values(), 99), dict.fromkeys(ARMS.values())
        self.paths, self.at, self.fixes = dict.fromkeys(ARMS.values()), dict.fromkeys(ARMS.values(), 0), dict.fromkeys(ARMS.values(), 0)
        self.calm, self.aim, self.refused, self.far = dict.fromkeys(ARMS.values(), 9), {}, {}, {}
        self.tips = [{j[0].get_child_link().get_name() for j in getattr(self.robot, arm + "_gripper")} for arm in ARMS.values()]  # each gripper's finger links
        self.home = {arm: np.array(getattr(self.robot, arm + "_entity").get_qpos(), dtype=float) for arm in ARMS.values()}
        self.ends = {arm: [self.reading(arm, value) for value in (0., 1.)] for arm in ARMS.values()}  # shut, then open again
        self.was = {arm: (self.tcp(arm)[0], self.opening(arm)) for arm in ARMS.values()}
        self.frames, self.lean = {}, {}
        for arm in ARMS.values():
            self.frames[arm], self.lean[arm] = self.frame(arm)
        limits = {"x": (-0.8, 0.8), "y": (-0.6, 0.6), "z": (0.6, 1.5), "yaw": (-3.15, 3.15), "pitch": (0., 1.6), "grip": (-1., 1.)}
        self.axes = {k + a: limit for k in ARMS for a, limit in limits.items()}
        seen = task.get_obs()["observation"]
        views = " ".join(
            f"'{name}' is on the {camera.split('_')[0]} gripper and looks along it, past the fingertips; its view moves with that arm."
            if camera.split("_")[0] in ARMS.values() else
            f"'{name}' is {aim(np.asarray(seen[camera]['cam2world_gl'], dtype=float)[:3, :3], False)}"
            for name, camera in self.cameras.items())
        left, right = ([round(float(v), 3) for v in getattr(self.robot, arm + "_entity_origion_pose").p] for arm in ARMS.values())
        base = f"Both arms stand on a base at {left}." if left == right else f"The left arm's base is at {left}, the right arm's at {right}."
        tilt = {arm: axis(self.lean[arm] * np.cross(self.frames[arm][:, 1], DOWN)) for arm in ARMS.values()}
        self.card = CARD.format(name=name, cameras=views, base=base, ltilt=tilt["left"], rtilt=tilt["right"])

    # What the adapter reads from the robot: its own joints and gripper poses.

    def tcp(self, arm):
        """The point between the fingertips and the gripper's frame there (columns: where it points, the line the
        fingers close along, their cross product)."""
        pose = getattr(self.robot, f"get_{arm}_tcp_pose")()
        return np.array(pose[:3], dtype=float), matrix(pose[3:])

    def joints(self, arm, real=False):
        return getattr(self.robot, f"get_{arm}_arm_{'real_' if real else ''}jointState")()[:-1]

    def finger(self, arm):
        entity = getattr(self.robot, arm + "_entity")
        return float(entity.get_qpos()[entity.get_active_joints().index(getattr(self.robot, arm + "_gripper")[0][0])])

    def reading(self, arm, value, steps=40):
        """What the finger joint reads once the empty gripper has been sent to `value` (0 shut, 1 open) and has had
        time to get there: the two ends of this gripper's travel, taken before the episode starts."""
        self.fingers[arm] = value
        for _ in range(15 * steps):
            for side in ARMS.values():
                self.robot.set_arm_joints(self.hold[side], [0.] * len(self.hold[side]), side)
                self.robot.set_gripper(self.fingers[side], side)
            self.task.scene.step()
        return self.finger(arm)

    def opening(self, arm):
        shut, wide = self.ends[arm]
        return float(np.clip((self.finger(arm) - shut) / (wide - shut), 0, 1))

    def frame(self, arm):
        """The frame this arm's yaw and pitch are counted from: pointing straight down, fingers closing along the
        level line they close along now. Also the sense of pitch: +1 or -1, so that pitch > 0 tilts the gripper
        the way it points now."""
        at, R = self.tcp(arm)
        y = R[:, 1] - R[:, 1] @ DOWN * DOWN
        y = y / np.linalg.norm(y) if np.linalg.norm(y) > 1e-3 else np.array([1., 0., 0.])
        ahead = R[:2, 0] if np.linalg.norm(R[:2, 0]) > 0.05 else at[:2] - np.asarray(getattr(self.robot, arm + "_entity_origion_pose").p)[:2]
        return np.stack([DOWN, y, np.cross(DOWN, y)], axis=1), -1. if np.cross(y, DOWN)[:2] @ ahead < 0 else 1.

    def facing(self, arm, yaw, pitch):
        base = self.frames[arm]
        return turn([0, 0, 1], yaw) @ turn(base[:, 1], self.lean[arm] * pitch) @ base

    def pose(self):
        out = {}
        for k, arm in ARMS.items():
            at, R = self.tcp(arm)
            y, line = self.frames[arm][:, 1], R[:, 1]
            out.update({k + "x": float(at[0]), k + "y": float(at[1]), k + "z": float(at[2]),
                        k + "yaw": math.atan2(y[0] * line[1] - y[1] * line[0], y[0] * line[0] + y[1] * line[1]),
                        k + "pitch": math.atan2(math.hypot(R[0, 0], R[1, 0]), -R[2, 0]), k + "grip": 1 - 2 * self.fingers[arm]})
        return out

    def state(self):
        state = {k: round(v, 2 if k[1:] in ("yaw", "pitch") else 3) for k, v in self.pose().items()}
        return {**state, **{k + "open": round(self.opening(arm), 2) for k, arm in ARMS.items()}}

    def same(self, axis_, a, b):
        if axis_[1:] in ("yaw", "pitch"):
            return abs((a - b + math.pi) % (2 * math.pi) - math.pi) <= 0.05
        if axis_[1:] == "grip":  # the command has arrived and the fingers have stopped; when opening, they are open
            arm = ARMS[axis_[0]]
            return abs(a - b) <= 0.01 and self.settled[arm] >= 3 and (b > 0 or self.opening(arm) > 0.97)
        return abs(a - b) <= self.tolerance

    def reached(self, goal, axes):
        """Done only once every arm the command moves has played its path and come to rest."""
        return all(self.rested(ARMS[a[0]]) for a in axes if a[1:] != "grip") and super().reached(goal, axes)

    def act(self, command):
        self.refused = {}
        result = super().act(command)
        for arm, (why, far) in sorted(self.refused.items()) if result.startswith("stalled") else ():
            k = arm[0]
            result += (f" No straight path to that target for the {arm} arm, so it did not move: " + why
                       + (f" On that line it can get as far as {json.dumps({k + a: v for a, v in zip(('x', 'y', 'z', 'yaw', 'pitch'), far)})}." if far else ""))
        return result

    def images(self):
        seen = self.task.get_obs()["observation"]
        return {name: png(np.ascontiguousarray(seen[camera]["rgb"]).astype(np.uint8)) for name, camera in self.cameras.items()}

    # Moves.

    def path(self, arm, x, y, z, yaw, pitch):
        """A straight line in the model's axes from where this arm is to the target, about a centimetre a point,
        each point solved from the one before with the planner's inverse kinematics: (positions, velocities) at
        250 Hz. None when a point has no solution near the last one, or puts two parts of the robot in contact that
        are not in contact now; self.far[arm] is then why, and the last point that was fine (None if there was
        none). Only the first point may be far from the arm's joint angles now: an arm that something has pushed
        into a pose the axes cannot say (rolled about its own line) first gets back onto them. Nothing here knows
        of the table or the objects: the simulator stops an arm that runs into them, and the move reports it."""
        from scipy.spatial.transform import Rotation
        robot, k, planner = self.robot, arm[0], getattr(self.robot, arm + "_mplib_planner")
        inner, now = planner.planner, self.pose()  # mplib's own planner inside RoboTwin's
        start, goal = np.array([now[k + a] for a in ("x", "y", "z", "yaw", "pitch")]), np.array([x, y, z, yaw, pitch], dtype=float)
        goal[3] = start[3] + (goal[3] - start[3] + math.pi) % (2 * math.pi) - math.pi  # turn the short way round
        n = max(1, math.ceil(max(np.linalg.norm(goal[:3] - start[:3]) / 0.01, *np.abs(goal[3:] - start[3:]) / 0.05)))
        q, base, joints = np.array(getattr(robot, arm + "_entity").get_qpos(), dtype=float), inner.robot.get_base_pose().inv(), list(inner.move_group_joint_indices)
        touching, points, far = self.contacts(inner, q), [q[joints]], None
        for i in range(1, n + 1):
            at = start + (goal - start) * i / n
            R = self.facing(arm, at[3], at[4])
            qx, qy, qz, qw = Rotation.from_matrix(R).as_quat()
            end = [*(at[:3] - 0.12 * R[:, 0]), qw, qx, qy, qz]  # RoboTwin's end pose sits 12 cm behind the fingertip point
            for seed in (q, self.home[arm])[:2 if i == 1 else 1]:  # the first point may also be solved from the pose the arm started the episode in
                new, found, _ = inner.pinocchio_model.compute_IK_CLIK(inner.move_group_link_id, base * robot._trans_from_gripper_to_endlink(end, arm_tag=arm), seed)
                new = np.array(new, dtype=float)
                if found and (i == 1 or np.abs(new[joints] - q[joints]).max() <= 0.5):
                    break
            else:
                self.far[arm] = ("a point on the way is out of its reach at that yaw and pitch.", far)
                return None
            if self.contacts(inner, new) - touching:
                self.far[arm] = ("on the way the robot would run into itself.", far)
                return None
            q, far = new, [round(float(v), 3) for v in at]
            points.append(q[joints])
        _, positions, velocities, _, _ = planner.TOPP(np.vstack(points), 1 / 250)
        return np.asarray(positions), np.asarray(velocities)

    def contacts(self, inner, q):
        """The pairs of the robot's own parts that touch at these joint angles in the planner's model of the robot,
        which has the simulator's shapes. Two fingers of one gripper do not count: they meet whenever it shuts."""
        pairs = {frozenset((hit.link_name1, hit.link_name2)) for hit in inner.check_for_self_collision(q)}
        return {pair for pair in pairs if not any(pair <= tips for tips in self.tips)}

    def near(self, arm, want):
        """Whether this arm is already where a target wants it, so that holding it is all there is to do."""
        now, k = self.pose(), arm[0]
        return (np.linalg.norm([now[k + a] - v for a, v in zip("xyz", want[:3])]) < 0.003
                and all(self.same(k + a, now[k + a], v) for a, v in zip(("yaw", "pitch"), want[3:])))

    def played(self, arm):
        return self.paths[arm] is None or self.at[arm] >= len(self.paths[arm][0])

    def missing(self, arm):
        return np.array(self.goals[arm][:3]) - self.tcp(arm)[0]

    def short(self, arm):
        """Whether this arm has come to rest a little short of its target: the kind of miss that sending it on mends."""
        return self.fixes[arm] < 2 and 0.004 < np.linalg.norm(self.missing(arm)) <= 0.02

    def rested(self, arm):
        """This arm has played its path, stands still, and no further correction is due."""
        return self.paths[arm] is None or (self.played(arm) and self.calm[arm] >= 2 and not self.short(arm))

    def drive(self, goal):
        if self.ended:
            return False
        robot = self.robot
        for k, arm in ARMS.items():
            want = tuple(goal[k + a] for a in ("x", "y", "z", "yaw", "pitch"))
            off = max(abs(a - b) for a, b in zip(self.hold[arm], self.joints(arm, real=True)))
            if want != self.goals[arm]:  # a new target for this arm: plan once, from where the arm really is
                self.goals[arm], self.at[arm], self.fixes[arm], self.aim[arm] = want, 0, 0, np.array(want[:3])
                close = self.near(arm, want)
                self.paths[arm] = None if close else self.path(arm, *want)
                real = self.joints(arm, real=True)
                if self.paths[arm] is None and max(abs(a - b) for a, b in zip(self.hold[arm], real)) > 0.05:
                    self.hold[arm] = list(real)  # it was pressing toward a target it could not reach: let go of that
                if self.paths[arm] is None and not close:
                    self.refused[arm] = self.far[arm]
            elif self.paths[arm] is not None and off > 0.15:  # far from where its joints were sent (in free motion 0.03 at most):
                self.hold[arm], self.paths[arm] = list(self.joints(arm, real=True)), None  # something holds it back. Stop here and stop pressing.
            elif self.paths[arm] is not None and self.played(arm) and self.calm[arm] >= 2 and self.short(arm):
                past = self.aim[arm] + self.missing(arm) - want[:3]  # at rest and a little short: aim past the target by what is missing
                self.fixes[arm], self.aim[arm] = self.fixes[arm] + 1, want[:3] + past * min(1., 0.02 / np.linalg.norm(past))
                again = self.path(arm, *self.aim[arm], *want[3:])
                self.paths[arm], self.at[arm], self.fixes[arm] = (again, 0, self.fixes[arm]) if again else (self.paths[arm], self.at[arm], 2)
            step = float(np.clip((0. if goal[k + "grip"] > 0 else 1.) - self.fingers[arm], -1 / 12, 1 / 12))
            self.fingers[arm] += step
            self.settled[arm] = self.settled[arm] + 1 if step == 0 and abs(self.opening(arm) - self.was[arm][1]) < 0.003 else 0
        for _ in range(15):
            for arm in ARMS.values():
                path, speed = self.paths[arm], [0.] * len(self.hold[arm])
                if path is not None and self.at[arm] < len(path[0]):
                    self.hold[arm], speed = list(path[0][self.at[arm]]), list(path[1][self.at[arm]])
                    self.at[arm] += 1
                robot.set_arm_joints(self.hold[arm], speed, arm)
                robot.set_gripper(self.fingers[arm], arm)
            self.task.scene.step()
        for arm in ARMS.values():
            at, gap = self.tcp(arm)[0], self.opening(arm)
            self.calm[arm], self.was[arm] = self.calm[arm] + 1 if np.linalg.norm(at - self.was[arm][0]) < 0.0002 else 0, (at, gap)
        self.steps += 1
        self.ended = bool(self.finished and self.finished()) or self.steps >= self.max_steps
        return not self.ended
