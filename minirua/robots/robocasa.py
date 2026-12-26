"""RoboCasa's PandaOmron, a Panda arm on a wheeled base, as a mini-RUA robot: images and proprioception.

Runs inside RoboCasa's own Python environment (robosuite 1.5). This file reads only the robot's own
observations. Tasks, scoring and ground truth are in bench/robocasa.py.
"""
import math

import numpy as np

from ..kit import Kit
from .libero import png, rotation

ARM, BASE = ("x", "y", "z", "yaw"), ("base_x", "base_y", "base_yaw")
CARD = (
    "Robot: a Franka Panda arm with a parallel gripper on a wheeled base, in a kitchen, at 20 control steps per second.\n"
    "Frame: metres and radians in the world frame, +z up, from the robot's own odometry.\n"
    "Cameras: {cameras}\n"
    "State: x, y, z of the gripper and its yaw about +z; grip, the last gripper command (-1 open, 1 closed); width, "
    "the measured opening in metres; base_x, base_y, and base_yaw, the direction the base faces as an angle from +x. "
    "Nothing in the state describes the kitchen or the objects: find them in the images.\n"
    "Motion: a move of x, y, z, yaw or grip moves the arm while the base stands still. The arm reaches roughly "
    "0.3 to 0.8 m ahead of the base. A move of base_x, base_y or base_yaw drives the base and the arm rides along, "
    "so afterwards the gripper is somewhere else: read the state again. Send arm and base in separate commands. "
    "The base faces along (cos(base_yaw), sin(base_yaw)) in the world frame, and the base cameras look that way. "
    "A move is done once it is within 1 cm (3 cm for the base) with the fingers settled, and stalled when it stops short.")
VIEWS = {"left": "on the base, looking ahead from its left side.", "right": "on the base, looking ahead from its right side.",
         "wrist": "on the gripper, looking along the fingers."}


class PandaOmron(Kit):
    axes = {"x": (-20, 20), "y": (-20, 20), "z": (0, 2.5), "yaw": (-3.15, 3.15), "grip": (-1, 1),
            "base_x": (-20, 20), "base_y": (-20, 20), "base_yaw": (-3.15, 3.15)}
    timeout = 200

    def __init__(self, env, obs, *, cameras=None, speed=0.25, steps=900, finished=None, pace=False, lean=0.1, patient=False):
        """cameras maps the names the model sees to simulator cameras. finished(), if given, ends the
        episode when the benchmark says so; a real robot has no such signal, so it is off by default.
        patient=True keeps pushing wherever the arm has stopped short of its target (more exact; moves that
        are blocked take longer to give up; the README has results under both rules). This file never looks
        at the scene itself."""
        self.env, self.obs, self.speed, self.max_steps, self.finished = env, obs, speed, steps, finished
        self.cameras = cameras or {"left": "robot0_agentview_left", "right": "robot0_agentview_right",
                                   "wrist": "robot0_eye_in_hand"}
        self.pace, self.lean, self.patient, self.push = pace, lean, patient, np.zeros(3)
        controller = env.robots[0].composite_controller
        self.parts, self.size = dict(controller._action_split_indexes), int(controller.action_limits[0].shape[0])
        self.setpoint = np.array(obs["robot0_eef_pos"], dtype=float)
        self.grip, self.settled, self.steps, self.ended = -1., 99, 0, False
        views = " ".join(f"'{name}' is {VIEWS.get(name, 'the simulator camera ' + camera + '.')}"
                         for name, camera in self.cameras.items())
        self.card = CARD.format(cameras=views) + ('\nExtra command:\n  {"drive": {"forward": 0.2, "left": 0.0, "turn": 0.0}}'
                                                  "  drives the base relative to where it faces: metres, and radians "
                                                  "counter-clockwise")

    def pose(self):
        o = self.obs
        heading = lambda quat: math.atan2(*rotation(quat)[1::-1, 0])
        x, y, z = (float(v) for v in o["robot0_eef_pos"])
        return {"x": x, "y": y, "z": z, "yaw": heading(o["robot0_eef_quat"]), "grip": self.grip,
                "base_x": float(o["robot0_base_pos"][0]), "base_y": float(o["robot0_base_pos"][1]),
                "base_yaw": heading(o["robot0_base_quat"])}

    def state(self):
        q = self.obs["robot0_gripper_qpos"]
        return {**{k: round(v, 3) for k, v in self.pose().items()}, "width": round(float(q[0] - q[1]), 3)}

    def images(self):
        return {name: png(self.obs[camera + "_image"][::-1]) for name, camera in self.cameras.items()}

    def view(self, name, at=None):
        """The camera at twice the usual resolution, or that image cropped around pixel `at` (a 2x zoom)."""
        n = self.obs[self.cameras[name] + "_image"].shape[0]
        frame = self.env.sim.render(camera_name=self.cameras[name], width=2 * n, height=2 * n)[::-1]
        if at is not None:
            u, v = (min(max(int(2 * c) - n // 2, 0), n) for c in at)
            frame = frame[v:v + n, u:u + n]
        return png(frame)

    def same(self, axis, a, b):
        if axis.endswith("yaw"):
            return abs(math.remainder(a - b, 2 * math.pi)) < 0.05
        return abs(a - b) <= (0.03 if axis.startswith("base") else self.tolerance)

    def reached(self, goal, axes):
        return super().reached(goal, axes) and self.settled >= 10

    def idle(self, before, now):
        return self.settled >= 10 and all(abs(now[k] - before[k]) < (1e-3 if k.endswith("yaw") else 2e-4) for k in now)

    def act(self, command):
        if set(command) != {"drive"}:
            arg = next(iter(command.values()), None)
            if isinstance(arg, dict) and not set(arg) & set(BASE) and getattr(self, "target", None):
                self.target.update({k: v for k, v in self.pose().items() if k in BASE})  # an arm command: the base stays put
            return super().act(command)
        try:  # a relative base move, written as the absolute one it amounts to
            forward, left, turn = (float(command["drive"].get(k, 0.)) for k in ("forward", "left", "turn"))
        except (AttributeError, TypeError, ValueError):
            return 'rejected: drive takes {"forward": metres, "left": metres, "turn": radians}'
        now = self.pose()
        c, s = math.cos(now["base_yaw"]), math.sin(now["base_yaw"])
        return super().act({"move": {"base_x": now["base_x"] + forward * c - left * s,
                                     "base_y": now["base_y"] + forward * s + left * c,
                                     "base_yaw": math.remainder(now["base_yaw"] + turn, 2 * math.pi)}})

    def drive(self, goal):
        if self.ended:
            return False
        o, now, action = self.obs, self.pose(), np.zeros(self.size)
        facing = rotation(o["robot0_base_quat"])
        grip = 1. if goal["grip"] > 0 else -1.
        self.settled = self.settled + 1 if grip == self.grip else 0
        self.grip = action[self.parts["right_gripper"][0]] = grip
        off = np.array([goal["base_x"] - now["base_x"], goal["base_y"] - now["base_y"], 0.])
        turn = math.remainder(goal["base_yaw"] - now["base_yaw"], 2 * math.pi)
        if np.linalg.norm(off) > 0.025 or abs(turn) > 0.04:  # drive the base; the arm rides along
            ahead = facing.T @ off
            start = self.parts["base"][0]
            action[start:start + 3] = np.clip([ahead[0] / 0.08, ahead[1] / 0.08, turn / 0.12], -1, 1)
            action[-1] = 1.
            goal.update({k: now[k] for k in ARM})  # the gripper's old target is no longer where it was
            self.setpoint, self.push = np.array(o["robot0_eef_pos"], dtype=float), np.zeros(3)
        else:  # move the arm: a setpoint slides toward the target, the controller chases it in the base frame
            gap = np.array([goal["x"], goal["y"], goal["z"]]) - self.setpoint
            stride, dist = self.speed * self.dt, np.linalg.norm(gap)
            self.setpoint = self.setpoint + (gap if dist <= stride else gap * stride / dist)
            pos = np.array(o["robot0_eef_pos"], dtype=float)
            error = self.setpoint - pos
            if self.lean and self.patient:  # lean into whatever is left where the arm has stopped: exact, slow to give up
                still = np.linalg.norm(pos - getattr(self, "was", pos)) < 0.0005
                self.push = self.push * .8 if dist > stride else np.clip(self.push + self.lean * error, -.03, .03) if still else self.push
            elif self.lean:  # lean only into the last 2 cm: a move that is blocked further out stalls and is reported at once
                near = dist <= stride and np.linalg.norm(error) < 0.02
                self.push = np.clip(self.push + self.lean * error, -.03, .03) if near else self.push * .8
            self.was = pos
            start = self.parts["right"][0]
            action[start:start + 3] = np.clip(facing.T @ (error + self.push) / 0.05, -1, 1)
            action[start + 5] = np.clip(math.remainder(goal["yaw"] - now["yaw"], 2 * math.pi) / 0.5, -.4, .4)
            action[-1] = -1.
        self.obs = self.env.step(action)[0]
        self.steps += 1
        self.ended = bool(self.finished and self.finished()) or self.steps >= self.max_steps
        return not self.ended

    def stop(self):
        super().stop()
        self.setpoint, self.push = np.array(self.obs["robot0_eef_pos"], dtype=float), np.zeros(3)
