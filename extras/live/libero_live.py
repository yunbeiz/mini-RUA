"""LIBERO Panda adapter for loop.run and Live: absolute gripper targets, a bounded local tracker.

Needs a working LIBERO install, NumPy, SciPy and Pillow. The model sees simulator ground truth
(object boxes, joint values, goal regions) plus two camera images. No perception model is involved.
"""
import io
import math
from collections.abc import Mapping
from pathlib import Path

import numpy as np

DOWN = np.diag([1., -1., -1.])  # gripper pointing down; at yaw 0 the fingers close along world y
DESCRIPTION = (
    "Simulated Franka Panda arm in LIBERO, 20 control steps per second. World frame in metres, +z up. "
    "The robot base is at {base}; +x points away from the robot across the table. The 'front' camera faces "
    "the robot from across the table: in its image +y is right and -y is left, and 'left'/'right' in tasks "
    "use that view. The 'wrist' camera looks down from the gripper. A target is an absolute pose of the "
    "point between the fingertips: x, y, z, yaw, grip. The gripper always points straight down; yaw is in "
    "radians about +z (0 closes the fingers along y, 1.57 along x). grip -1 opens, +1 closes; the maximum "
    "opening is 8 cm. A local controller moves toward the current target at up to about {speed} m/s and "
    "goes on to the next target once within 1 cm with the fingers settled; it gives up on a target after "
    "4 s, for example when blocked. State gives the gripper pose and finger width (closed but wider than "
    "1 cm means something is held), each object's world-axis bounding box (center, size) and yaw, "
    "articulated parts (joint value q, its range, the part's position) and named regions used by goals. "
    "Tips: open first, approach from about 10 cm above, grasp near the middle of the object's height but "
    "at least 1.5 cm above its bottom with the fingers across its narrow side, close in a separate target "
    "at the same pose, and lift at least 10 cm before moving sideways. To place, hover above the "
    "destination, lower until the object is about 2 cm above the surface, open, then lift. Close drawers "
    "and doors by pushing their front with the gripper closed.")


def png(frame):
    from PIL import Image
    buf = io.BytesIO()
    # MuJoCo returns rows bottom-up. Flip rows only; flipping columns too would mirror left and right.
    Image.fromarray(np.ascontiguousarray(frame[::-1])).save(buf, format="PNG", compress_level=1)
    return buf.getvalue()


class Cameras(Mapping):
    """Encode a camera to PNG only when a request actually reads it."""

    def __init__(self, frames):
        self.frames, self.encoded = frames, {}

    def __getitem__(self, label):
        if label not in self.encoded:
            self.encoded[label] = png(self.frames[label])
        return self.encoded[label]

    def __iter__(self):
        return iter(self.frames)

    def __len__(self):
        return len(self.frames)


def rotation(quat_xyzw):
    from scipy.spatial.transform import Rotation
    return Rotation.from_quat(quat_xyzw).as_matrix()


def yaw_of(R):
    m = R @ DOWN
    return math.atan2(m[1, 0], m[0, 0])


def r3(v):
    return [round(float(x), 3) for x in v]


class Scene:
    """Ground truth the model may read: object boxes and yaw, articulated parts, named goal regions."""

    def __init__(self, env):
        import mujoco
        m, self.d = env.sim.model._model, env.sim.data._data
        name = lambda kind, i: mujoco.mj_id2name(m, kind, i)

        def under(b, root):
            while b not in (0, root):
                b = m.body_parentid[b]
            return b == root

        def points(g):
            """Geom-frame points whose hull is the geom: mesh hull vertices, else box corners."""
            if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
                from scipy.spatial import ConvexHull
                v = m.mesh_vert[m.mesh_vertadr[m.geom_dataid[g]]:][:m.mesh_vertnum[m.geom_dataid[g]]]
                try:
                    return v[ConvexHull(v).vertices]
                except Exception:
                    return v
            corners = np.array(np.meshgrid([-1, 1], [-1, 1], [-1, 1])).T.reshape(-1, 3)
            return m.geom_aabb[g, :3] + corners * m.geom_aabb[g, 3:]

        self.objects = {}
        for label, obj in {**env.objects_dict, **env.fixtures_dict}.items():
            root = m.body(obj.root_body).id
            bodies = {b for b in range(m.nbody) if under(b, root)}
            geoms = [g for g in range(m.ngeom) if m.geom_bodyid[g] in bodies]
            meshes = [g for g in geoms if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH]
            local = [(g, points(g)) for g in meshes or geoms]  # meshes are the true shape when present
            gid = np.concatenate([np.full(len(p), g) for g, p in local])
            pts = np.concatenate([p for _, p in local])
            parts = [(name(mujoco.mjtObj.mjOBJ_JOINT, j), m.jnt_qposadr[j], r3(m.jnt_range[j]), m.jnt_bodyid[j])
                     for j in range(m.njnt) if m.jnt_bodyid[j] in bodies and m.jnt_type[j] in (2, 3)]
            self.objects[label] = root, (gid, pts), parts
        self.regions = [(n, s) for s in range(m.nsite) if (n := name(mujoco.mjtObj.mjOBJ_SITE, s))
                        and n.endswith("region") and not n.endswith("init_region")]
        self.base = r3(self.d.xpos[m.body("robot0_base").id])

    def state(self):
        d, out = self.d, {}
        for label, (root, (gid, pts), parts) in self.objects.items():
            world = d.geom_xpos[gid] + np.einsum("nij,nj->ni", d.geom_xmat[gid].reshape(-1, 3, 3), pts)
            lo, hi = world.min(0), world.max(0)
            if np.linalg.norm((lo + hi) / 2 - self.base) > 3:
                continue  # parked off-world, as LIBERO-MAX does with objects that appear later
            body = d.xmat[root].reshape(3, 3)
            item = {"center": r3((lo + hi) / 2), "size": r3(hi - lo),
                    "yaw": round(math.atan2(body[1, 0], body[0, 0]), 2)}
            if parts:
                item["parts"] = {j: {"q": round(float(d.qpos[adr]), 3), "range": rng, "at": r3(d.xpos[b])}
                                 for j, adr, rng, b in parts}
            out[label] = item
        return out, {n: r3(d.site_xpos[s]) for n, s in self.regions}


class Panda:
    axes = ("x", "y", "z", "yaw", "grip")
    limits = {"x": (-1, 1), "y": (-1, 1), "z": (0, 2), "yaw": (-1.6, 1.6), "grip": (-1, 1)}

    def __init__(self, env, obs, *, scene=None, speed=0.25, steps=1000):
        self.env, self.obs, self.speed, self.max_steps = env, obs, speed, steps
        self.scene = Scene(env.env) if scene is None else scene
        self.setpoint = np.array(obs["robot0_eef_pos"], dtype=float)
        self.grip, self.settled, self.steps, self.success = -1., 99, 0, False
        self.description = DESCRIPTION.format(base=self.scene.base, speed=speed)

    def observe(self):
        o = self.obs
        R, q = rotation(o["robot0_eef_quat"]), o["robot0_gripper_qpos"]
        objects, regions = self.scene.state()
        gripper = {"at": r3(o["robot0_eef_pos"]), "yaw": round(yaw_of(R), 2),
                   "width": round(float(q[0] - q[1]), 3), "command": "close" if self.grip > 0 else "open"}
        cameras = Cameras({"front": o["agentview_image"], "wrist": o["robot0_eye_in_hand_image"]})
        return {"gripper": gripper, "objects": objects, "regions": regions}, cameras

    def _goal(self, yaw, R):
        # The hand is symmetric under a half turn, so rotate the short way round.
        now = yaw_of(R)
        yaw = min((yaw + k * math.pi for k in (-1, 0, 1)), key=lambda a: abs(math.remainder(a - now, 2 * math.pi)))
        c, s = math.cos(yaw), math.sin(yaw)
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ DOWN

    def step(self, target):
        from scipy.spatial.transform import Rotation
        x, y, z, yaw, grip = target
        o = self.obs
        R = rotation(o["robot0_eef_quat"])
        # A setpoint slides toward the target at the set speed; the OSC delta chases the setpoint.
        gap = np.array([x, y, z]) - self.setpoint
        stride, dist = self.speed / 20, np.linalg.norm(gap)
        self.setpoint = self.setpoint + (gap if dist <= stride else gap * stride / dist)
        move = np.clip((self.setpoint - o["robot0_eef_pos"]) / 0.05, -1, 1)
        turn = np.clip(Rotation.from_matrix(self._goal(yaw, R) @ R.T).as_rotvec() / 0.5, -.4, .4)
        g = 1. if grip > 0 else -1.
        self.settled = self.settled + 1 if g == self.grip else 0
        self.grip = g
        self.obs, _, done, _ = self.env.step(np.r_[move, turn, g])
        self.steps += 1
        self.success = self.success or bool(done)
        return bool(done) or self.steps >= self.max_steps

    def hold(self):
        """Revoke outstanding motion: the setpoint snaps back to where the gripper is."""
        self.setpoint = np.array(self.obs["robot0_eef_pos"], dtype=float)

    def eta(self, plan):
        """Rough seconds of motion left. Infinite while a grasp or release is still ahead or still
        settling: its outcome is unknown, so Live waits to ask until the model can see it."""
        at, grip, t = np.array(self.obs["robot0_eef_pos"]), self.grip, 0.
        if self.settled < 8:
            return math.inf
        for x, y, z, _, g in plan:
            if (g > 0) != (grip > 0):
                return math.inf
            t += np.linalg.norm(np.array([x, y, z]) - at) / self.speed + .15
            at = np.array([x, y, z])
        return t

    def same(self, a, b):
        """Two targets that would produce the same motion."""
        return (np.linalg.norm(np.subtract(a[:3], b[:3])) < 0.015 and (a[4] > 0) == (b[4] > 0)
                and abs(math.remainder(a[3] - b[3], math.pi)) < 0.1)

    def reached(self, target):
        x, y, z, yaw, _ = target
        o = self.obs
        R = rotation(o["robot0_eef_quat"])
        near = np.linalg.norm(np.array([x, y, z]) - o["robot0_eef_pos"]) < 0.01
        aligned = abs(math.remainder(yaw_of(R) - yaw, math.pi)) < 0.06
        still = self.settled >= 8 and np.abs(o["robot0_gripper_qvel"]).max() < 0.02
        return bool(near and aligned and still)


class Changes:
    """LIBERO-MAX: the case's one change, applied when the gripper first comes near its trigger object
    (all LIBERO-10 cases use on_proximity triggers). Uses LIBERO-MAX's own backend and runtime."""

    def __init__(self, env, case, warmup):
        from libero_max.libero_backend import LiberoMujocoBackend
        from libero_max.runtime import InterventionRuntime
        self._env, self.trigger, self.warmup, self.steps = env, case["scenario"]["trigger"], warmup, 0
        if self.trigger["type"] != "on_proximity":
            raise ValueError("only on_proximity triggers are supported")
        self.backend = LiberoMujocoBackend(env)
        self.runtime, self.log = InterventionRuntime(case["scenario"], self.backend), []

    def __getattr__(self, name):
        return getattr(self._env, name)  # so .env and .sim are LIBERO's own

    def set_init_state(self, state, instruction):
        self._env.set_init_state(state)
        self.runtime.reset(instruction)
        self.runtime.apply_setup()  # e.g. park an obstacle off-world until it is inserted
        return self.backend.refresh_observation()

    def step(self, action):
        from libero_max.runtime import TriggerContext
        obs, reward, done, info = self._env.step(action)
        self.steps += 1
        if self.runtime.applied:
            return self.backend.transform_observation(obs), reward, done, info
        if not done and self.steps > self.warmup:
            name = self.trigger["value"]
            distance = self.backend.distance_to_entity(obs, name)
            if distance <= self.trigger["distance_m"] and self.runtime.maybe_apply(TriggerContext(
                    step=self.steps - self.warmup, max_steps=10 ** 6, events=frozenset({f"proximity:{name}"}))):
                self.log.append({"step": self.steps - self.warmup, "change": self.runtime.scenario["change_type"],
                                 "distance_m": round(float(distance), 3)})
                obs = self.backend.refresh_observation()
        return obs, reward, done, info


def make(suite_name, task_id, init_id, *, size=224, steps=1000, settle=10):
    """Build one LIBERO episode exactly like the standard evaluation: fixed init state, then settle.
    LIBERO_SOURCE_ROOT selects a fork with the same API (LIBERO-PRO, LIBERO-Plus); pair it with its
    own LIBERO_CONFIG_PATH. Run one fork per process. LIBERO_MAX_CASES names a JSON list of LIBERO-MAX
    cases (with LIBERO-MAX's src on PYTHONPATH); the case whose task_index is task_id adds its change."""
    import json
    import os
    import sys
    import torch
    if os.environ.get("LIBERO_SOURCE_ROOT"):
        sys.path.insert(0, os.environ["LIBERO_SOURCE_ROOT"])
    from libero.libero import benchmark, get_libero_path
    from libero.libero.envs import OffScreenRenderEnv
    suite = benchmark.get_benchmark_dict()[suite_name]()
    task = suite.get_task(task_id)
    load = torch.load  # LIBERO's own init files hold numpy arrays, which weights_only refuses
    torch.load = lambda *args, **kw: load(*args, **{**kw, "weights_only": False})
    try:
        init_state = suite.get_task_init_states(task_id)[init_id]  # forks map perturbed tasks to their files
    finally:
        torch.load = load
    bddl = Path(get_libero_path("bddl_files")) / task.problem_folder / task.bddl_file
    env = OffScreenRenderEnv(bddl_file_name=str(bddl), camera_heights=size, camera_widths=size,
                             horizon=steps + settle + 50)
    env.seed(0)
    env.reset()
    if os.environ.get("LIBERO_MAX_CASES"):
        case = next(c for c in json.loads(Path(os.environ["LIBERO_MAX_CASES"]).read_text())
                    if c["task_suite_name"] == suite_name and c["task_index"] == task_id)
        env = Changes(env, case, warmup=settle)
        obs = env.set_init_state(init_state, task.language)
    else:
        obs = env.set_init_state(init_state)
    for _ in range(settle):  # let objects come to rest, as in the usual LIBERO evaluation
        obs, _, _, _ = env.step([0.] * 6 + [-1.])
    # PRO rewrites the instruction inside the BDDL; Plus file names carry perturbation suffixes.
    words = (getattr(env.env, "parsed_problem", None) or {}).get("language_instruction")
    if os.environ.get("LIBERO_SOURCE_ROOT") and words:
        text = " ".join(str(w) for w in words) if isinstance(words, (list, tuple)) else str(words)
        task = task._replace(language=" ".join(text.split()))
    return env, task, Panda(env, obs, steps=steps)


if __name__ == "__main__":
    import argparse
    import json
    p = argparse.ArgumentParser(description="Print what the model would see for one LIBERO episode.")
    p.add_argument("--suite", default="libero_10")
    p.add_argument("--task", type=int, default=0)
    p.add_argument("--init", type=int, default=0)
    a = p.parse_args()
    env, task, arm = make(a.suite, a.task, a.init)
    try:
        state, cams = arm.observe()
        print(task.language, json.dumps(state, indent=1), {k: len(v) for k, v in cams.items()}, sep="\n")
    finally:
        env.close()
