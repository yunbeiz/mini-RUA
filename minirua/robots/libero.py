"""LIBERO's Franka Panda as a mini-RUA robot: camera images and proprioception, nothing else.

Runs inside LIBERO's own Python environment (NumPy, SciPy, Pillow). This file reads nothing about
the objects in the scene. Tasks, resets, scoring and all ground truth are in bench/libero.py.
"""
import io
import math

import numpy as np

from ..kit import Kit

DOWN = np.diag([1., -1., -1.])  # gripper pointing down; at yaw 0 the fingers close along world y
CARD = (
    "Robot: a Franka Panda arm with a parallel gripper on a fixed base, simulated in LIBERO at 20 control steps "
    "per second. The gripper always points straight down and opens to 8 cm.\n"
    "Frame: metres and radians in the world frame, +z up. The robot base is at {base}; +x points away from the "
    "robot, across the table.\n"
    "Cameras: {cameras}\n"
    "State: x, y, z of the point between the fingertips; yaw about +z (0 closes the fingers along y, 1.57 along x; "
    "a half turn is the same grasp); grip, the last gripper command (-1 open, 1 closed); width, the measured opening "
    "in metres. Nothing in the state describes the objects: find them in the images.\n"
    "Motion: a move slides the gripper toward its target at up to {speed} m/s. It is done once the gripper is within "
    "1 cm with the fingers settled, and stalled when it stops short, at the latest after {seconds:g} s.")
TILT = ("\nTilt: roll and pitch, in radians, lean the gripper away from straight down (both 0). At yaw 0, pitch > 0 "
        "points the fingertips down and toward -x, and roll > 0 down and toward +y; yaw turns that with it. x, y, z "
        "stay the point between the fingertips, so leaning swings the hand around that point. A leaning hand is no "
        "longer the same after a half turn.")
CLOCK = ("\nTime: this task has {budget:g} s of robot motion in all. The state's `left` is what remains, in seconds; "
         "when it reaches 0 the episode is over, finished or not.")
VIEWS = {"front": "fixed, facing the robot from across the table: the robot is at the back of its image, +x comes "
                  "toward the viewer, +y is to the right and -y to the left. 'Left' and 'right' in a task mean left "
                  "and right in this image.",
         "wrist": "on the gripper, looking down and a little ahead: the two fingertips are at the bottom edge of "
                  "its image, the spot under the gripper is at the bottom centre between them, and things higher "
                  "up in the image lie further toward +x. That is at yaw 0, where its left is +y; the view turns "
                  "with yaw."}
def png(frame, size=None):
    from PIL import Image
    image, buf = Image.fromarray(np.ascontiguousarray(frame)), io.BytesIO()
    if size and size < image.width:
        image = image.resize((size, size), Image.LANCZOS)
    image.save(buf, format="PNG", compress_level=1)
    return buf.getvalue()


def rotation(quat_xyzw):
    from scipy.spatial.transform import Rotation
    return Rotation.from_quat(quat_xyzw).as_matrix()


def yaw_of(R):
    m = R @ DOWN
    return math.atan2(m[1, 0], m[0, 0])


class Panda(Kit):
    axes = {"x": (-1, 1), "y": (-1, 1), "z": (0, 2), "yaw": (-3.15, 3.15), "grip": (-1, 1)}

    def __init__(self, env, obs, *, cameras=None, base=None, speed=0.25, steps=1000, stop_on_done=False,
                 pace=False, timeout=80, patience=10, fingers=20, lean=0.1, shrink=None, tilt=False, clock=False,
                 late=None):
        """cameras maps the names the model sees to simulator cameras; any number works. shrink, like
        {"wrist": 448}, sends a camera's image smaller than it is rendered, which costs fewer tokens.
        stop_on_done ends the episode when the simulator says the task is done, as the standard LIBERO
        evaluation does; a real robot has no such signal, so by default only the step budget ends it.
        A move gives up after `patience` steps without motion, and the fingers count
        as settled after `fingers` steps even if they still tremble on what they hold. `lean` is an
        integral gain that removes the centimetre or two the arm otherwise stops short near the edge
        of its reach. With all three None the adapter moves exactly as in the 2026-12 runs.
        tilt=True adds the axes roll and pitch: the simulator's controller takes any orientation, and
        without them this adapter holds the gripper straight down. clock=True tells the model how
        much of the episode's robot time is left, in the card and in every state. late, if given, is
        applied once to each observation whose images are read: for a simulator whose per-image work
        (sensor noise) is too slow to run in every step and is needed only on the images that are seen."""
        self.late, self.treated = late, None
        self.env, self.obs, self.speed, self.max_steps, self.stop_on_done = env, obs, speed, steps, stop_on_done
        self.cameras = cameras or {"front": "agentview", "wrist": "robot0_eye_in_hand"}
        self.pace, self.timeout, self.patience, self.fingers = pace, timeout, patience, fingers
        self.lean, self.push, self.shrink = lean, np.zeros(3), shrink or {}
        self.setpoint = np.array(obs["robot0_eef_pos"], dtype=float)
        self.grip, self.settled, self.steps, self.ended, self.turn, self.clock = -1., 99, 0, False, math.pi, clock
        if tilt:
            self.axes = {**self.axes, "roll": (-1.2, 1.2), "pitch": (-1.2, 1.2)}
        if base is None:
            sim = env.env.sim
            base = sim.data._data.xpos[sim.model._model.body("robot0_base").id]
        views = " ".join(f"'{name}' is {VIEWS.get(name, 'the simulator camera ' + camera + '.')}"
                         for name, camera in self.cameras.items())
        self.card = CARD.format(base=[round(float(v), 3) for v in base], cameras=views, speed=speed,
                                seconds=timeout * self.dt) + (TILT if tilt else "") + (
                                    CLOCK.format(budget=steps * self.dt) if clock else "")

    def pose(self):
        (x, y, z), R = (float(v) for v in self.obs["robot0_eef_pos"]), rotation(self.obs["robot0_eef_quat"])
        if "roll" not in self.axes:
            return {"x": x, "y": y, "z": z, "yaw": yaw_of(R), "grip": self.grip}
        from scipy.spatial.transform import Rotation
        yaw, pitch, roll = (float(v) for v in Rotation.from_matrix(R @ DOWN).as_euler("ZYX"))  # DOWN undoes itself
        return {"x": x, "y": y, "z": z, "yaw": yaw, "grip": self.grip, "roll": roll, "pitch": pitch}

    def state(self):
        q = self.obs["robot0_gripper_qpos"]
        state = {k: round(v, 3 if k in ("x", "y", "z", "grip") else 2) for k, v in self.pose().items()}
        left = {"left": round((self.max_steps - self.steps) * self.dt)} if self.clock else {}
        return {**state, "width": round(float(q[0] - q[1]), 3), **left}

    def images(self):
        if self.late and self.treated is not self.obs:
            self.obs = self.treated = self.late(self.obs)
        # MuJoCo returns rows bottom-up. Flip rows only; flipping columns too would mirror left and right.
        return {name: png(self.obs[camera + "_image"][::-1], self.shrink.get(name))
                for name, camera in self.cameras.items()}

    def view(self, name, at=None):
        """The camera at twice the usual resolution, or that image cropped around pixel `at` (a 2x zoom)."""
        n = self.obs[self.cameras[name] + "_image"].shape[0]
        frame = self.env.env.sim.render(camera_name=self.cameras[name], width=2 * n, height=2 * n)[::-1]
        if at is not None:
            u, v = (min(max(int(2 * c) - n // 2, 0), n) for c in at)
            frame = frame[v:v + n, u:u + n]
        return png(frame)

    def facing(self, goal, R):
        from scipy.spatial.transform import Rotation
        yaw, roll, pitch = goal["yaw"], goal.get("roll", 0.), goal.get("pitch", 0.)
        upright = abs(roll) < 0.02 and abs(pitch) < 0.02
        self.turn = math.pi if upright else 2 * math.pi
        if upright:  # pointing straight down the hand is symmetric under a half turn: rotate the short way round
            now = yaw_of(R)
            yaw = min((yaw + k * math.pi for k in (-1, 0, 1)), key=lambda a: abs(math.remainder(a - now, 2 * math.pi)))
        return Rotation.from_euler("ZYX", [yaw, pitch, roll]).as_matrix() @ DOWN

    def drive(self, goal):
        if self.ended:
            return False
        from scipy.spatial.transform import Rotation
        o, R = self.obs, rotation(self.obs["robot0_eef_quat"])
        # A setpoint slides toward the target at the set speed; the OSC delta chases the setpoint.
        gap = np.array([goal["x"], goal["y"], goal["z"]]) - self.setpoint
        stride, dist = self.speed * self.dt, np.linalg.norm(gap)
        self.setpoint = self.setpoint + (gap if dist <= stride else gap * stride / dist)
        error = self.setpoint - o["robot0_eef_pos"]
        if self.lean:  # once the setpoint has arrived, lean into whatever error remains; forget it on the way
            self.push = np.clip(self.push + self.lean * error, -.03, .03) if dist <= stride else self.push * .8
        move = np.clip((error + self.push) / 0.05, -1, 1)
        turn = np.clip(Rotation.from_matrix(self.facing(goal, R) @ R.T).as_rotvec() / 0.5, -.4, .4)
        grip = 1. if goal["grip"] > 0 else -1.
        self.settled = self.settled + 1 if grip == self.grip else 0
        self.grip = grip
        self.obs, _, done, _ = self.env.step(np.r_[move, turn, grip])
        self.steps += 1
        self.ended = (self.stop_on_done and bool(done)) or self.steps >= self.max_steps
        return not self.ended

    def same(self, axis, a, b):
        if axis in ("roll", "pitch"):
            return abs(a - b) < 0.06
        return abs(math.remainder(a - b, self.turn)) < 0.06 if axis == "yaw" else abs(a - b) <= self.tolerance

    def still(self):
        quiet = np.abs(self.obs["robot0_gripper_qvel"]).max() < 0.02
        return self.settled >= 8 and bool(quiet or (self.fingers and self.settled >= self.fingers))

    def reached(self, goal, axes):
        now = self.pose()
        near = math.sqrt(sum((goal[k] - now[k]) ** 2 for k in "xyz" if k in axes)) < 0.01
        return near and all(self.same(k, now[k], goal[k]) for k in ("yaw", "roll", "pitch") if k in axes) and self.still()

    def idle(self, before, now):
        return super().idle(before, now) and self.still()

    def stop(self):
        super().stop()
        self.setpoint = np.array(self.obs["robot0_eef_pos"], dtype=float)  # revoke the setpoint's lead
