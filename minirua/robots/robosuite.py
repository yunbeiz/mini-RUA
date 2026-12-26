"""Any fixed-base arm of robosuite 1.5 (Panda, UR5e, Kinova3, Sawyer, IIWA, ...) as a mini-RUA robot: camera images
and proprioception, nothing else.

Runs inside robosuite's own Python environment. The tracker is the LIBERO Panda's. What differs from arm to arm is
read from the robot itself: where its base is, how its fingers close, where its cameras look. This file reads
nothing about the objects in the scene. Tasks and scoring are in bench/robosuite.py.
"""
import math

import numpy as np

from .libero import DOWN, Panda, png, rotation

CARD = (
    "Robot: a {name} arm with a two-finger gripper on a fixed base, simulated in robosuite at 20 control steps per "
    "second. The gripper always points straight down; its fingertip pads are {open:.0f} cm apart when open.\n"
    "Frame: metres and radians in the world frame, +z up. The robot base is at {base}.\n"
    "Cameras: {cameras}\n"
    "State: x, y, z of the point between the fingertips; yaw about +z (0 closes the fingers along {zero}, 1.57 along "
    "{quarter}; a half turn is the same grasp); grip, the last gripper command (-1 open, 1 closed); width, the measured "
    "distance between the fingertip pads in metres. Nothing in the state describes the objects: find them in the images.\n"
    "Motion: a move slides the gripper toward its target at up to {speed} m/s. It is done once the gripper is within "
    "1 cm with the fingers settled, and stalled when it stops short, at the latest after {seconds:g} s.")


def axis(v):
    """The horizontal world axis a direction is closest to, as the card writes it: '+x', '-y', ..."""
    k = int(np.argmax(np.abs(v[:2])))
    return ("+" if v[k] > 0 else "-") + "xy"[k]


def aim(R, held):
    """Where a camera looks, in words, from its own mounting (the columns of R: its right, its up, backward)."""
    right, up, back = R[:, 0], R[:, 1], R[:, 2]
    if held:
        return (f"on the gripper, looking down past the fingertips. As the episode starts, up in its image is {axis(up)} "
                f"and right is {axis(right)}; the view turns with yaw.")
    return (f"fixed. It looks toward {axis(-back)} and down at the table: {axis(back)} comes toward the viewer and "
            f"{axis(right)} is to the right in its image.")


class Arm(Panda):
    def __init__(self, env, obs, *, cameras=None, speed=0.25, steps=1000, finished=None, pace=False, timeout=80,
                 patience=10, fingers=20, lean=0.1):
        """cameras maps the names the model sees to simulator cameras; any number works. finished(), if given, ends
        the episode when the benchmark says so; a real robot has no such signal, so it is off by default."""
        self.env, self.obs, self.speed, self.max_steps, self.finished = env, obs, speed, steps, finished
        self.cameras = cameras or {"front": "agentview", "wide": "frontview", "wrist": "robot0_eye_in_hand"}
        self.pace, self.timeout, self.patience, self.fingers = pace, timeout, patience, fingers
        self.lean, self.push, self.shrink, self.late, self.treated, self.clock = lean, np.zeros(3), {}, None, None, False
        for _ in range(fingers):  # some grippers start half open: open them before they are measured
            self.obs = obs = env.step(np.r_[np.zeros(6), -1.])[0]
        self.setpoint = np.array(obs["robot0_eef_pos"], dtype=float)
        self.grip, self.settled, self.steps, self.ended, self.turn = -1., 99, 0, False, math.pi
        robot, sim = env.robots[0], env.sim
        gripper = robot.gripper["right"] if isinstance(robot.gripper, dict) else robot.gripper
        self.pads = [sim.model.geom_name2id(gripper.important_geoms[side][0]) for side in ("left_fingerpad", "right_fingerpad")]
        part = robot.part_controllers["right"]  # its deltas are read in the base frame or in the world frame
        self.frame = np.array(robot.base_ori, dtype=float).reshape(3, 3) if part.input_ref_frame == "base" else np.eye(3)
        line = DOWN @ rotation(obs["robot0_eef_quat"]).T @ self.span()  # the line between the pads, as it lies at yaw 0
        views = " ".join(f"'{name}' is {aim(np.array(sim.data.get_camera_xmat(camera)).reshape(3, 3), 'hand' in camera)}"
                         for name, camera in self.cameras.items())
        self.card = CARD.format(name=robot.name, open=100 * np.linalg.norm(line), cameras=views, speed=speed,
                                base=[round(float(v), 3) for v in robot.base_pos], seconds=timeout * self.dt,
                                zero=axis(line)[1], quarter=axis(line[[1, 0, 2]])[1])

    def span(self):
        left, right = (np.array(self.env.sim.data.geom_xpos[i], dtype=float) for i in self.pads)
        return right - left

    def state(self):
        state = {k: round(v, 3 if k in ("x", "y", "z", "grip") else 2) for k, v in self.pose().items()}
        return {**state, "width": round(float(np.linalg.norm(self.span())), 3)}

    def view(self, name, at=None):
        """The camera at twice the usual resolution, or that image cropped around pixel `at` (a 2x zoom)."""
        n = self.obs[self.cameras[name] + "_image"].shape[0]
        frame = self.env.sim.render(camera_name=self.cameras[name], width=2 * n, height=2 * n)[::-1]
        if at is not None:
            u, v = (min(max(int(2 * c) - n // 2, 0), n) for c in at)
            frame = frame[v:v + n, u:u + n]
        return png(frame)

    def drive(self, goal):
        if self.ended:
            return False
        from scipy.spatial.transform import Rotation
        o, R = self.obs, rotation(self.obs["robot0_eef_quat"])
        # As in the LIBERO adapter: a setpoint slides toward the target, and the controller's delta chases it.
        gap = np.array([goal["x"], goal["y"], goal["z"]]) - self.setpoint
        stride, dist = self.speed * self.dt, np.linalg.norm(gap)
        self.setpoint = self.setpoint + (gap if dist <= stride else gap * stride / dist)
        pos = np.array(o["robot0_eef_pos"], dtype=float)
        error = self.setpoint - pos
        if self.lean:  # lean into the error left where the arm has stopped short; nothing builds up while it is still catching up
            still = np.linalg.norm(pos - getattr(self, "was", pos)) < 0.0005
            self.push = self.push * .8 if dist > stride else np.clip(self.push + self.lean * error, -.03, .03) if still else self.push
        self.was = pos
        move = np.clip(self.frame.T @ (error + self.push) / 0.05, -1, 1)
        turn = np.clip(self.frame.T @ Rotation.from_matrix(self.facing(goal, R) @ R.T).as_rotvec() / 0.5, -.4, .4)
        grip = 1. if goal["grip"] > 0 else -1.
        self.settled = self.settled + 1 if grip == self.grip else 0
        self.grip = grip
        self.obs = self.env.step(np.r_[move, turn, grip])[0]
        self.steps += 1
        self.ended = bool(self.finished and self.finished()) or self.steps >= self.max_steps
        return not self.ended
