"""RoboTwin 2.0's two-arm tasks for mini-RUA: the task, the reset, and the benchmark's verdict on the final state.

    ROBOTWIN_ROOT=/path/to/RoboTwin python -m bench.run --env robotwin --suite clean --tasks 0-49 --inits 0 \
        --python /path/to/robotwin/venv/bin/python --model bedrock/gpt-6-astra --out runs/twin steps=2500

The suite is RoboTwin's setting, "clean" or "randomized" (its demo_clean and demo_randomized configurations). The
task is an index into the setting's 50 task names in alphabetical order, or a task name. Episodes come from
bench/sets/robotwin100.json: for each task and setting one seed on which RoboTwin's scripted expert succeeded, with
the instruction RoboTwin's own templates give for that episode. A task and init outside that list runs with seed =
init and the task's general description.

RoboTwin's expert plans with cuRobo, which is not needed here: the agent's moves use RoboTwin's mplib planner, so
cuRobo's imports are replaced by empty stand-ins and the robot is given its mplib planners only. A step is 15
physics steps at 250 Hz (0.06 s), RoboTwin's own frame interval. Images are RoboTwin's ray-traced cameras at their
640x480 profile. The agent gets images and proprioception; check_success() is read by the runner only.

Scoring follows RoboTwin's own evaluation: its check is read after every step, and a task counts once the check has
held (tapping a bell can only be seen while it happens). The episode still ends only when the agent says finish or a
budget runs out; score() also says whether the check holds on the state left behind (`at_end`).
"""
import importlib
import json
import os
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = {"clean": "demo_clean", "randomized": "demo_randomized"}
NOTE = "The episode does not end by itself: it is judged on what you leave behind when you finish."


def episodes(suite):
    """{task name: [{"seed", "instruction"}, ...]} for one setting, tasks in alphabetical order."""
    listed = json.loads((ROOT / "bench/sets/robotwin100.json").read_text())
    names = sorted({e["task"] for e in listed if e["suite"] == suite})
    return {name: [e for e in listed if e["suite"] == suite and e["task"] == name] for name in names}


def without_curobo():
    """Empty stand-ins for the cuRobo names RoboTwin imports when its modules load."""
    names = {"curobo": {}, "curobo.types": {}, "curobo.types.math": {"Pose": object},
             "curobo.types.robot": {"JointState": object}, "curobo.wrap": {}, "curobo.wrap.reacher": {},
             "curobo.wrap.reacher.motion_gen": dict.fromkeys(("MotionGen", "MotionGenConfig", "MotionGenPlanConfig", "PoseCostMetric"), object),
             "curobo.util": {"logger": types.SimpleNamespace(setup_logger=lambda *a, **k: None)}}
    for name, attrs in names.items():
        if name not in sys.modules:
            sys.modules[name] = types.ModuleType(name)
            sys.modules[name].__dict__.update(attrs)


def arguments(root, name, suite, large):
    """What RoboTwin's own launcher passes to setup_demo for this task and setting, with nothing saved to disk."""
    import yaml
    config = root / "env_cfg/task_config"
    args = yaml.safe_load((config / f"{SETTINGS[suite]}.yml").read_text())
    bodies, sizes = (yaml.safe_load((config / f).read_text()) for f in ("_embodiment_config.yml", "_camera_config.yml"))
    if large:
        args["camera"].update({k: "Large_" + v for k, v in args["camera"].items() if k.endswith("_type") and not v.startswith("Large_")})
    head, body = sizes[args["camera"]["head_camera_type"]], args["embodiment"]
    files = [bodies[b]["file_path"] for b in body[:2]] if len(body) == 3 else [bodies[body[0]]["file_path"]] * 2
    args.update(task_name=name, task_config=SETTINGS[suite], head_camera_h=head["h"], head_camera_w=head["w"],
                left_robot_file=files[0], right_robot_file=files[1], dual_arm_embodied=len(body) == 1, render_freq=0,
                eval_mode=True, eval_video_log=False, save_data=False, collect_data=False,
                data_type={**(args.get("data_type") or {}), "rgb": True, "endpose": True, "qpos": True})
    if len(body) == 3:
        args["embodiment_dis"] = body[2]
    for side, path in zip(("left", "right"), files):
        args[side + "_embodiment_config"] = {**yaml.safe_load((Path(path if os.path.isabs(path) else root / path) / "config.yml").read_text()),
                                             "planner": "mplib_screw"}
    return args, " + ".join(dict.fromkeys(body[:2] if len(body) == 3 else body[:1]))


class Episode:
    condition = "rgb+proprio"

    def __init__(self, task, robot, instruction, hints=NOTE, stop=False):
        self.task, self.robot, self.instruction, self.hints, self.stop, self.held = task, robot, instruction, hints, stop, None
        robot.finished = self.watch

    def watch(self):
        """For the runner only, after every step: has RoboTwin's check held yet? Ends the episode only if asked to."""
        if self.held is None and self.task.check_success():
            self.held = self.robot.steps  # the control step after which it first held
        return self.stop and self.held is not None

    def score(self):
        """For the runner only, once the episode is over: RoboTwin's verdict, and whether it holds on the final state."""
        now = bool(self.task.check_success())
        return {"success": self.held is not None or now, "at_end": now, "held_at": self.held, "ended": self.robot.ended, "steps": self.robot.steps}

    def close(self):
        try:
            self.task.close_env()
        except Exception:  # RoboTwin's own close can fail after an aborted setup
            pass


def make(suite="clean", task=0, init=0, *, steps=2500, pace=True, stop_at_success=False, large=True, device="cuda:0", **robot):
    """device is the GPU SAPIEN renders on, counted among the visible ones (CUDA_VISIBLE_DEVICES)."""
    from minirua.robots.robotwin import TwoArms
    root = Path(os.environ["ROBOTWIN_ROOT"]).resolve()
    listed = episodes(suite)
    name = list(listed)[task] if isinstance(task, int) else task
    case = listed[name][init] if name in listed and init < len(listed[name]) else None
    os.environ.setdefault("SAPIEN_NO_DISPLAY", "1")
    os.chdir(root)  # RoboTwin loads its assets by relative path
    sys.path[:0] = [p for p in (str(ROOT), str(root)) if p not in sys.path]
    without_curobo()
    import sapien
    from sapien.wrapper import engine
    if device:  # RoboTwin's setup would let SAPIEN pick a GPU by itself: make its scene on the one asked for

        def create_scene(self, config=None):
            if config is not None:
                sapien.physx.set_scene_config(config)
            return sapien.Scene([sapien.physx.PhysxCpuSystem(), sapien.render.RenderSystem(device)])
        engine.Engine.create_scene, sapien.SapienRenderer = create_scene, type("Renderer", (), {})  # the latter is only for a viewer
    planner, body = importlib.import_module("envs.robot.planner"), importlib.import_module("envs.robot.robot")

    def set_planner(self, scene=None):  # RoboTwin's set_planner with its mplib planners only
        self.communication_flag = False
        for side in ("left", "right"):
            setattr(self, side + "_mplib_planner", planner.MplibPlanner(
                getattr(self, side + "_urdf_path"), getattr(self, side + "_srdf_path"), getattr(self, side + "_move_group"),
                getattr(self, side + "_entity_origion_pose"), getattr(self, side + "_entity"), getattr(self, side + "_planner_type"), scene))
            setattr(self, side + "_planner", getattr(self, side + "_mplib_planner"))
    body.Robot.set_planner = set_planner
    args, robot_name = arguments(root, name, suite, large)
    made = getattr(importlib.import_module(f"envs.{name}"), name)()
    made.setup_demo(now_ep_num=0, seed=case["seed"] if case else init, is_test=True, **args)
    arms = TwoArms(made, steps=steps + 10, pace=False, name=robot_name, **robot)
    arms.act({"wait": 0.5})  # let things settle; not counted
    arms.steps, arms.max_steps, arms.pace = 0, steps, pace
    words = case["instruction"] if case else json.loads((root / f"description/task_instruction/{name}.json").read_text())["full_description"]
    return Episode(made, arms, " ".join(str(words).split()), stop=stop_at_success)
