"""RoboCasa episodes for mini-RUA: the task, the reset, and the benchmark's verdict on the final state.

    python -m bench.check --env robocasa --suite atomic --task 0 --python /path/to/robocasa/venv/bin/python
    python -m bench.run --env robocasa --suite atomic --tasks 0-9 --python ... --model bedrock/gpt-6-astra --out runs/casa

RoboCasa needs robosuite 1.5, so it runs in its own Python environment and the runner reaches it
through the bridge (--python). A task is an index into its suite's list or a RoboCasa task name; init is the seed.
"""
SUITES = {
    # the ten of the first run (2026-12-21)
    "atomic": ["CloseDrawer", "OpenDrawer", "CloseCabinet", "OpenCabinet", "CloseMicrowave", "OpenMicrowave",
               "CoffeeSetupMug", "CoffeeServeMug", "PickPlaceCabinetToCounter", "NavigateKitchen"],
    # every single-stage task of RoboCasa 1.0.1 (robocasa.utils.dataset_registry.ATOMIC_TASK_DATASETS), by name
    "atomic65": """AdjustToasterOvenTemperature AdjustWaterTemperature CheesyBread CloseBlenderLid CloseCabinet CloseDishwasher
        CloseDrawer CloseElectricKettleLid CloseFridge CloseFridgeDrawer CloseMicrowave CloseOven CloseStandMixerHead
        CloseToasterOvenDoor CoffeeServeMug CoffeeSetupMug LowerHeat MakeIcedCoffee NavigateKitchen OpenBlenderLid OpenCabinet
        OpenDishwasher OpenDrawer OpenElectricKettleLid OpenFridge OpenFridgeDrawer OpenMicrowave OpenOven OpenStandMixerHead
        OpenToasterOvenDoor PackDessert PickPlaceCabinetToCounter PickPlaceCounterToBlender PickPlaceCounterToCabinet
        PickPlaceCounterToDrawer PickPlaceCounterToMicrowave PickPlaceCounterToOven PickPlaceCounterToSink
        PickPlaceCounterToStandMixer PickPlaceCounterToStove PickPlaceCounterToToasterOven PickPlaceDrawerToCounter
        PickPlaceFridgeDrawerToShelf PickPlaceFridgeShelfToDrawer PickPlaceMicrowaveToCounter PickPlaceSinkToCounter
        PickPlaceStoveToCounter PickPlaceToasterOvenToCounter PickPlaceToasterToCounter PreheatOven SlideDishwasherRack
        SlideOvenRack SlideToasterOvenRack StartCoffeeMachine TurnOffMicrowave TurnOffSinkFaucet TurnOffStove TurnOnBlender
        TurnOnElectricKettle TurnOnMicrowave TurnOnSinkFaucet TurnOnStove TurnOnToaster TurnOnToasterOven TurnSinkSpout""".split()}
NOTE = "The episode does not end by itself: it is judged on what you leave behind when you finish."
SCORING = "Scoring: a door or drawer counts as open or closed only when it is nearly all the way. " + NOTE


class Episode:
    condition = "rgb+proprio"

    def __init__(self, env, robot, instruction, hints=NOTE):
        self.env, self.robot, self.instruction, self.hints = env, robot, instruction, hints

    def score(self):
        """For the runner only, once the episode is over: the benchmark's verdict on the final state."""
        return {"success": bool(self.env._check_success()), "ended": self.robot.ended, "steps": self.robot.steps}

    def close(self):
        self.env.close()


def make(suite="atomic", task=0, init=0, *, size=768, steps=900, split="target", pace=True, stop_at_success=False,
         rule="none", **robot):
    """rule is what every agent is told about scoring: "none" is the task's own sentence, "general" adds a line on
    how far a door or drawer has to go. Either way the agent is told that the episode does not end by itself."""
    from robocasa.utils.env_utils import create_env
    from minirua.robots.robocasa import PandaOmron
    cameras = robot.pop("cameras", None) or {"left": "robot0_agentview_left", "right": "robot0_agentview_right",
                                             "wrist": "robot0_eye_in_hand"}
    env = create_env(env_name=SUITES[suite][task] if isinstance(task, int) else task, split=split, seed=init,
                     render_onscreen=False, camera_names=list(cameras.values()), camera_heights=size, camera_widths=size)
    obs = env.reset()
    words = " ".join(str(env.get_ep_meta().get("lang", "")).split())
    panda = PandaOmron(env, obs, cameras=cameras, steps=steps + 10, pace=False, **robot)
    panda.act({"wait": 0.5})  # let things settle; not counted
    panda.steps, panda.max_steps, panda.pace = 0, steps, pace
    panda.finished = (lambda: bool(env._check_success())) if stop_at_success else None
    assert rule in ("none", "general"), rule
    return Episode(env, panda, words or str(task), SCORING if rule == "general" else NOTE)
