"""robosuite's own table-top tasks with any of its arms, for mini-RUA: the task, the reset, and the benchmark's
verdict on the final state.

    python -m bench.check --env robosuite --suite UR5e --task 0 --python /path/to/robosuite/venv/bin/python
    python -m bench.run --env robosuite --suite Sawyer --tasks 0-3 --inits 0-2 --python ... --model bedrock/gpt-6-astra --out runs/arms

The suite is the arm: any fixed-base arm with a two-finger gripper that robosuite 1.5 has (Panda, UR5e, Kinova3,
Sawyer, IIWA, ...). The task is an index into TASKS, and init is the seed. robosuite's tasks come without a
sentence, so the sentences below are ours: each says what the task's own success check asks for, and every agent
gets the same one. The simulator is built without object observations (use_object_obs=False).
"""
TASKS = [
    ("Lift", "Pick up the red cube and hold it about 10 cm above the table."),
    ("Stack", "Stack the red cube on top of the green cube and let go of it."),
    ("PickPlaceCan", "Pick up the red can, put it into the compartment that shows a faint grey can, and take the gripper away."),
    ("NutAssemblySquare", "Fit the square nut over the square peg and take the gripper away."),
]
NOTE = "The episode does not end by itself: it is judged on what you leave behind when you finish."


class Episode:
    condition = "rgb+proprio"

    def __init__(self, env, robot, instruction, hints=NOTE):
        self.env, self.robot, self.instruction, self.hints = env, robot, instruction, hints

    def score(self):
        """For the runner only, once the episode is over: the benchmark's verdict on the final state."""
        return {"success": bool(self.env._check_success()), "ended": self.robot.ended, "steps": self.robot.steps}

    def close(self):
        self.env.close()


def make(suite="Panda", task=0, init=0, *, size=768, steps=900, pace=True, stop_at_success=False, **robot):
    import robosuite
    from robosuite.controllers import load_composite_controller_config
    from minirua.robots.robosuite import Arm
    name, words = TASKS[task]
    views = {"front": "agentview", "wide": "frontview", "wrist": "robot0_eye_in_hand"}
    cameras = robot.pop("cameras", None) or views
    if isinstance(cameras, str):  # cameras=front+wrist picks some of the three by name
        cameras = {name: views[name] for name in cameras.split("+")}
    env = robosuite.make(name, robots=suite, controller_configs=load_composite_controller_config(robot=suite),
                         has_renderer=False, has_offscreen_renderer=True, use_camera_obs=True, use_object_obs=False,
                         camera_names=list(cameras.values()), camera_heights=size, camera_widths=size, control_freq=20,
                         horizon=steps + 100, ignore_done=True, seed=init)
    obs = env.reset()
    arm = Arm(env, obs, cameras=cameras, steps=steps + 10, pace=False, **robot)
    arm.act({"wait": 0.5})  # let things settle; not counted
    arm.steps, arm.max_steps, arm.pace = 0, steps, pace
    arm.finished = (lambda: bool(env._check_success())) if stop_at_success else None
    return Episode(env, arm, words)
