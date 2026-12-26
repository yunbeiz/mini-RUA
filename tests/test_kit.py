from minirua.kit import Kit
from minirua.toy import Toy


class Slider(Kit):
    """One axis, with a wall at 0.5."""
    axes = {"x": (-1, 1), "grip": (0, 1)}
    card = "A slider."
    timeout = 30

    def __init__(self):
        self.x, self.grip, self.steps, self.alive = 0., 0., 0, True

    def pose(self):
        return {"x": self.x, "grip": self.grip}

    def drive(self, goal):
        self.steps += 1
        self.x = min(0.5, self.x + max(-0.1, min(0.1, goal["x"] - self.x)))
        self.grip = goal["grip"]
        return self.alive


def test_moves_take_any_subset_of_axes_and_keep_the_rest():
    s = Slider()
    assert s.act({"move": {"x": 0.3, "grip": 1}}) == "done"
    assert s.act({"move": {"x": -0.2}}) == "done"
    assert (round(s.x, 3), s.grip) == (-0.2, 1)  # grip kept its last target
    assert s.act({"move_by": {"x": 0.25}}) == "done" and round(s.x, 3) == 0.05
    assert s.observe() == {"images": {}, "state": {"x": 0.05, "grip": 1}}


def test_rejections_move_nothing():
    s = Slider()
    for bad in ({"move": {"x": 2}}, {"move": {"q": 0.1}}, {"move": {"x": "far"}}, {"move": {"x": float("nan")}},
                {"move": 3}, {"jump": 1}, {"move": {"x": 0.1}, "wait": 1}, {}, {"wait": 60}, {"look": "top"}):
        assert s.act(bad).startswith("rejected: "), bad
    assert s.steps == 0
    assert s.act({"move": {"x": 2}}) == "rejected: x=2.000 is outside [-1, 1]"
    assert "unknown axis 'q'; the axes are x, grip" in s.act({"move": {"q": 0.1}})


def test_stall_says_where_the_robot_stopped_and_drops_the_goal():
    s = Slider()
    assert s.act({"move": {"x": 0.9}}) == "stalled: x is 0.500, not 0.900 (blocked or out of reach)"
    assert s.steps == 5 + 10  # gave up ten steps after it stopped moving
    assert s.act({"move": {"grip": 1}}) == "done" and s.x == 0.5  # the unreachable goal is not chased again
    s, s.patience = Slider(), None
    assert s.act({"move": {"x": 0.9}}).startswith("stalled") and s.steps == 30  # waited for the timeout


def test_done_is_about_the_axes_the_command_named():
    s = Slider()
    s.act({"move": {"x": 0.9}})  # stalls at the wall
    s.x = 0.47  # the arm springs back a little once it stops pushing
    drive = s.drive
    s.drive = lambda goal: drive({**goal, "x": 0.47})
    assert s.act({"move": {"grip": 1}}) == "done"  # x is held as well as it can be, but only grip was asked for


def test_wait_ended_and_pace():
    s = Slider()
    assert s.act({"wait": 0.5}) == "done" and s.steps == 10
    s.alive = False
    assert s.act({"move": {"x": 0.2}}) == "ended: the episode is over"
    s = Slider()
    s.pace, s.dt = True, 0.01
    import time
    t0 = time.monotonic()
    s.act({"move": {"x": 0.5}})
    assert time.monotonic() - t0 >= 0.04


def test_describe_lists_commands_and_look_only_when_possible():
    text = Slider().describe()
    assert text.startswith("A slider.\nCommands:") and '{"move": {"x": 0.0, "grip": 0.0}}' in text
    assert "look" not in text and "Limits: x in [-1, 1], grip in [0, 1]." in text
    assert '{"look": {"CAMERA": [u, v]}}' in Toy().describe()


def test_look_adds_one_image_to_the_next_observation_only():
    toy = Toy()
    assert toy.act({"look": {"top": [77, 192]}}) == "done"  # the red block, zoomed in
    first, second = toy.observe()["images"], toy.observe()["images"]
    assert list(first) == ["top", "top_look"] and list(second) == ["top"]
    assert first["top_look"] != first["top"] and first["top_look"].startswith(b"\x89PNG")
    assert toy.act({"look": {"side": [1, 1]}}) == "rejected: the only camera is 'top'"
    assert toy.act({"look": "top"}).startswith("rejected")  # a close-up needs a pixel to centre on

