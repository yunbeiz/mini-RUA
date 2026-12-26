"""LIBERO episodes for mini-RUA: choosing the task, resetting, scoring, and all ground truth.

    episode = make("libero_10", task=0, init=0)      .robot  .instruction  .hints  .score()  .close()

The agent only ever gets episode.robot (minirua/robots/libero.py: images and proprioception) and the
instruction, never anything the simulator knows about the scene. Nothing in this repository reads
object poses, not even for later analysis: the one thing taken from the simulator is the benchmark's
own verdict on the state the agent leaves behind, as a person watching a real robot would give it.
The episode ends when the agent says finish or a budget runs out; stop_at_success=True restores the
standard LIBERO convention of stopping at the first success.

LIBERO_SOURCE_ROOT selects a fork with the same API (LIBERO-PRO, LIBERO-Plus); pair it with its own
LIBERO_CONFIG_PATH and run one fork per process. LIBERO_MAX_CASES names a LIBERO-MAX manifest or a JSON
list of its cases (with LIBERO-MAX's src on PYTHONPATH). Suite "libero_max" takes the task number as an
index into that list and builds the case with LIBERO-MAX's own loader, on either of its substrates
(LIBERO-Plus or LIBERO-PRO: one process per substrate, each with its own source root and config).
With any other suite, the case whose suite and task_index match adds its change.
"""
import json
import os
import sys
from pathlib import Path

NOTE = "The episode does not end by itself: it is judged on what you leave behind when you finish."


def done(problem):
    """What this task's own file counts as done, as a few sentences added to its instruction: one per
    kind of condition in the goal, with LIBERO's rule for that kind (libero/envs/predicates and
    object_states). It names no object or fixture, because a fork may have reworded the instruction on
    purpose, and it gives no position: a patch of table is described by its size and by how far it
    lies from where the thing it is named after starts, both read from the task file."""
    regions, said = problem.get("regions") or {}, []

    def say(text):
        said.append(text) if text not in said else None

    for kind, *names in problem.get("goal_state") or []:
        place = regions.get(names[-1])
        part = names[-1][len(str(place.get("target"))) + 1:].removesuffix("_region").replace("_", " ") if place else ""
        if kind == "on" and place and place.get("ranges"):
            x0, y0, x1, y1 = place["ranges"][0]
            other, _, side = part.rpartition(" ")
            start = (regions.get(f"{place['target']}_{other.replace(' ', '_')}_init_region") or {}).get("ranges")
            where = ""
            if start:
                dx, dy = (x0 + x1 - start[0][0] - start[0][2]) / 2, (y0 + y1 - start[0][1] - start[0][3]) / 2
                away = " and ".join(f"{abs(d) * 100:.0f} cm in {'+-'[d < 0]}{axis}" for d, axis in ((dx, "x"), (dy, "y")) if abs(d) >= .005)
                where = f", centred {away} from where that other thing's centre starts" if away else ""
            say(f"What goes on the table beside another thing must rest with its centre inside a {(x1 - x0) * 100:.0f} cm "
                f"by {(y1 - y0) * 100:.0f} cm patch of table (that other thing's '{side}' region){where}.")
        elif kind == "on" and place:
            say(f"What goes on a part of something larger must rest there with its centre inside that part (its '{part}' region).")
        elif kind == "on":
            say("What goes on another object must rest on it with the two centres within 3 cm of each other.")
        elif kind == "in":
            say(f"What goes inside something must rest in it with its centre inside that space (its '{part}' region).")
        elif kind in ("close", "open", "turnon", "turnoff"):
            say({"close": "What has to be closed must end fully closed.", "open": "What has to be opened must end open.",
                 "turnon": "What has to be turned on must be on at the end.",
                 "turnoff": "What has to be turned off must be off at the end."}[kind])
    return "Done means: " + " ".join(said) if said else ""


# The same rules for every task at once: used when a task file cannot be read. The same for every agent.
SCORING = ("Scoring: this benchmark checks where the centre of each thing ends up. A thing is on another movable "
           "object, such as a plate or a bowl, only when it rests on it with their centres within 3 cm of each "
           "other. A thing is in a container, or on a part of something larger (a burner, a shelf, the top of a "
           "cabinet, the patch of table beside something), when it rests there with its centre inside that part. "
           "The episode does not end by itself: it is judged on what you leave behind when you finish.")


def late(core):
    """LIBERO-Plus's sensor-noise tasks corrupt the front image inside every simulator step, in Python. Its zoom,
    fog and glass blurs take 1 to 20 s an image at 768 px, so the simulator runs 20 to 400 times slower than the
    robot and the wall clock, not the robot's time, ends the episode. Nobody sees the images between two
    observations: this switches the per-step corruption off and returns a function that gives one observation
    the same treatment, with Plus's own step code."""
    from types import SimpleNamespace
    level, core.noise = core.noise, 0

    def spoil(obs):
        still = SimpleNamespace(step=lambda action: (dict(obs), 0., False, {}))
        return type(core).step(SimpleNamespace(noise=level, env=still), None)[0]
    return spoil


class Changes:
    """LIBERO-MAX: the case's one change, applied when the gripper first comes near its trigger object
    (every case of LIBERO-MAX Lite uses an on_proximity trigger). Uses LIBERO-MAX's own backend and runtime."""

    def __init__(self, env, case, warmup, apply=True, late=None):
        from libero_max.libero_backend import LiberoMujocoBackend
        from libero_max.runtime import InterventionRuntime
        self._env, self.trigger, self.warmup, self.steps = env, case["scenario"]["trigger"], warmup, 0
        self.case, self.apply, self.late = case.get("case_id"), apply, late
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
        if self.runtime.applied:  # with late, the case's own image change also waits until the image is read
            return (obs if self.late else self.backend.transform_observation(obs)), reward, done, info
        if self.apply and not done and self.steps > self.warmup:
            name = self.trigger["value"]
            distance = self.backend.distance_to_entity(obs, name)
            if distance <= self.trigger["distance_m"] and self.runtime.maybe_apply(TriggerContext(
                    step=self.steps - self.warmup, max_steps=10 ** 6, events=frozenset({f"proximity:{name}"}))):
                self.log.append({"step": self.steps - self.warmup, "change": self.runtime.scenario["change_type"],
                                 "distance_m": round(float(distance), 3)})
                obs = self.plain() if self.late else self.backend.refresh_observation()
        return obs, reward, done, info

    def plain(self):
        self.backend.transform_observation = lambda obs: obs
        try:
            return self.backend.refresh_observation()
        finally:
            del self.backend.transform_observation

    def treat(self, obs):
        """With late: Plus's corruption, then the case's own, in the order the two ran in every step."""
        obs = self.late(obs)
        return self.backend.transform_observation(obs) if self.runtime.applied else obs


class Episode:
    condition = "rgb+proprio"

    def __init__(self, env, robot, words, goal="", hints=NOTE):
        self.env, self.robot, self.words, self.goal, self.hints = env, robot, words, goal, hints
        self.instruction = f"{words}. {goal}" if goal else words  # the same for every agent

    def score(self):
        """For the runner only, once the episode is over: the benchmark's verdict on the final state."""
        out = {"success": bool(self.env.env._check_success()), "ended": self.robot.ended, "steps": self.robot.steps}
        if isinstance(getattr(self.env, "log", None), list):  # LIBERO-MAX: which case, and when its change happened
            out["changes"], out["case"] = self.env.log, self.env.case
        return out

    def close(self):
        self.env.close()


def make(suite="libero_10", task=0, init=0, *, size=448, steps=1000, settle=10, cameras=None, pace=True,
         stop_at_success=False, rule="none", change=True, **robot):
    """One episode, built exactly like the standard evaluation: fixed init state, then settle.
    cameras maps names to simulator cameras. pace runs the simulator in real time, so wall-clock
    numbers mean something. rule is what every agent is told about scoring: "none" is the instruction
    as the benchmark wrote it, "general" adds the benchmark's scoring rule as a hint, "task" adds to
    the instruction what this task's own file counts as done. change=False runs a LIBERO-MAX case without
    its change (the benchmark's control arm). Other keywords go to the Panda adapter (timeout, patience, fingers, speed)."""
    import torch
    from minirua.robots.libero import Panda
    if os.environ.get("LIBERO_SOURCE_ROOT"):
        sys.path.insert(0, os.environ["LIBERO_SOURCE_ROOT"])
    from libero.libero import benchmark, get_libero_path
    from libero.libero.envs import OffScreenRenderEnv
    case = None
    if os.environ.get("LIBERO_MAX_CASES"):
        cases = json.loads(Path(os.environ["LIBERO_MAX_CASES"]).read_text())
        cases = cases["cases"] if isinstance(cases, dict) else cases
        case = cases[task] if suite == "libero_max" else next(
            c for c in cases if c["task_suite_name"] == suite and c["task_index"] == task)
    load = torch.load  # LIBERO's own init files hold numpy arrays, which weights_only refuses
    torch.load = lambda *args, **kw: load(*args, **{**kw, "weights_only": False})
    try:
        if suite == "libero_max":  # the case names its own task, substrate files and init state
            from libero_max.substrate import load_case_task
            spec, states = load_case_task(case, benchmark)
            init_state = states[case["init_state_index"]]
        else:
            tasks = benchmark.get_benchmark_dict()[suite]()
            spec = tasks.get_task(task)
            init_state = tasks.get_task_init_states(task)[init]  # forks map perturbed tasks to their files
    finally:
        torch.load = load
    bddl = Path(get_libero_path("bddl_files")) / spec.problem_folder / spec.bddl_file
    custom = {"camera_names": list(cameras.values())} if cameras else {}  # LIBERO's default: agentview and wrist
    for attempt in range(5):
        env = OffScreenRenderEnv(bddl_file_name=str(bddl), camera_heights=size, camera_widths=size,
                                 horizon=steps + settle + 50, **custom)
        spoil = late(env) if getattr(env, "noise", 0) else None
        if case:  # built as LIBERO-MAX's own runners build it, with their guards against unstable camera buffers
            from libero_max.env_factory import (RenderStabilityError, disable_single_episode_hard_reset,
                                                install_stable_camera_render, prime_offscreen_renderer)
            from libero_max.pro_runtime import wrap_case_env
            disable_single_episode_hard_reset(env)
            install_stable_camera_render(env)
        env.seed(0)
        env.reset()
        if not case:
            obs = env.set_init_state(init_state)
            break
        env = Changes(wrap_case_env(env, case), case, warmup=settle, apply=change, late=spoil)  # PRO gets its own wrapper
        obs = env.set_init_state(init_state, spec.language)
        try:
            prime_offscreen_renderer(env)  # two identical, smooth renders of the still scene, or build it again
            break
        except RenderStabilityError:
            env.close()
            if attempt == 4:
                raise
    for _ in range(settle):  # let objects come to rest, as in the usual LIBERO evaluation
        obs, _, _, _ = env.step([0.] * 6 + [-1.])
    # PRO rewrites the instruction inside the BDDL; Plus file names carry perturbation suffixes.
    instruction = spec.language
    problem = getattr(env.env, "parsed_problem", None) or {}
    words = problem.get("language_instruction")
    if os.environ.get("LIBERO_SOURCE_ROOT") and words:
        text = " ".join(str(w) for w in words) if isinstance(words, (list, tuple)) else str(words)
        instruction = " ".join(text.split())
    if isinstance(robot.get("shrink"), str):  # from the command line: shrink=wrist:448,front:640
        robot["shrink"] = {k: int(v) for k, v in (pair.split(":") for pair in robot["shrink"].split(","))}
    treat = (env.treat if case else spoil) if spoil else None
    panda = Panda(env, obs, cameras=cameras, steps=steps, pace=pace, stop_on_done=stop_at_success, late=treat, **robot)
    assert rule in ("none", "general", "task"), rule
    return Episode(env, panda, instruction, done(problem) if rule == "task" else "", SCORING if rule == "general" else NOTE)
