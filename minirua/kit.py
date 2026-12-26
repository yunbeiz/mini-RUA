"""Optional reference kit: three robot-specific functions become the recommended command set.

A subclass says what `axes` it has, writes its `card`, and supplies pose(), drive() and images().
The kit adds absolute and relative moves over any subset of axes, limits, stall detection, wait
and look, and writes the command list into describe(). Adapters may add commands of their own.
"""
import math
import time


class Kit:
    axes = {}         # {name: (low, high)} in the units the card states, e.g. {"x": (-0.5, 0.5), "grip": (0, 1)}
    card = ""         # the robot in words: body, frame, units, cameras, what the state means, tips
    dt = 0.05         # seconds of robot time one drive() step takes
    pace = False      # sleep so that a step also takes dt of real time (simulators that run faster)
    tolerance = 0.01  # default same(): an axis within this of its goal has arrived
    timeout = 80      # steps one move may take before it counts as stalled
    patience = 10     # stop early after this many steps without motion; None waits for the timeout
    view = None       # view(camera, at) -> png: a close-up of that camera around pixel `at` of its usual image

    def pose(self):
        """{axis: value now}. An axis without a sensor returns its last command."""
        raise NotImplementedError

    def drive(self, goal):
        """One control step toward {axis: value}. Returns False once the robot takes no more commands."""
        raise NotImplementedError

    def images(self):
        """{camera: png bytes}, however many cameras the robot has."""
        return {}

    def state(self):
        return {k: round(v, 3) for k, v in self.pose().items()}

    def same(self, axis, a, b):
        """Whether two values of one axis count as the same. Override for an axis that wraps around."""
        return abs(a - b) <= self.tolerance

    def reached(self, goal, axes):
        """Whether the axes a command named have arrived. The other axes are held, not waited for."""
        now = self.pose()
        return all(self.same(k, now[k], goal[k]) for k in axes)

    def idle(self, before, now):
        """Whether the robot stood still during the last step. Override if pose() does not show all motion."""
        return all(abs(now[k] - before[k]) <= 1e-4 * (high - low) for k, (low, high) in self.axes.items())

    # The Robot interface.

    def describe(self):
        target = "{" + ", ".join(f'"{k}": 0.0' for k in self.axes) + "}"
        lines = [self.card, "Commands:",
                 f'  {{"move": {target}}}  absolute target; send any subset of the axes, the others keep theirs',
                 f'  {{"move_by": {{"{next(iter(self.axes))}": 0.05}}}}  the same axes, relative to the current pose',
                 '  {"wait": 1.0}  let seconds pass, at most 10; only useful when something else is moving']
        if self.view:
            lines.append('  {"look": {"CAMERA": [u, v]}}  no motion; the next observation adds a 2x close-up of '
                         'that camera around pixel u, v of its usual image')
        limits = ", ".join(f"{k} in [{low}, {high}]" for k, (low, high) in self.axes.items())
        return "\n".join(lines + [f"Limits: {limits}.", 'Results: "done"; "stalled: ..." when the robot stopped '
                                  'short of the target; "rejected: ..." when the command was invalid and nothing moved.'])

    def observe(self):
        return {"images": {**self.images(), **self.__dict__.pop("looked", {})}, "state": self.state()}

    def act(self, command):
        try:
            (name, arg), = command.items() if len(command) == 1 else [(None, None)]
            if name == "move" or name == "move_by":
                return self.track(self.resolve(arg, relative=name == "move_by"), list(arg))
            if name == "wait" and 0 <= arg <= 10:
                return self.track(self.resolve({}), steps=math.ceil(arg / self.dt))
            if name == "look" and self.view and isinstance(arg, dict):
                (camera, at), = arg.items()
                self.looked = {f"{camera}_look": self.view(camera, [float(at[0]), float(at[1])])}
                return "done"
            return "rejected: send one command per JSON object, with the arguments described"
        except (AttributeError, KeyError, StopIteration, TypeError, ValueError) as err:
            return f"rejected: {err}"

    def stop(self):
        self.target = None  # the next move starts from where the robot is

    # Moves.

    def resolve(self, arg, relative=False):
        """The last target, or the current pose, updated with the axes a command names."""
        now = self.pose()
        goal = dict(getattr(self, "target", None) or now)
        for axis, value in arg.items():
            if axis not in self.axes:
                raise ValueError(f"unknown axis {axis!r}; the axes are {', '.join(self.axes)}")
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"{axis} must be a finite number")
            goal[axis] = now[axis] + value if relative else value
            low, high = self.axes[axis]
            if not low <= goal[axis] <= high:
                raise ValueError(f"{axis}={goal[axis]:.3f} is outside [{low}, {high}]")
        return goal

    def track(self, goal, axes=(), steps=None):
        """Drive toward goal until the named axes arrive; or, to wait, for a fixed number of steps."""
        self.target = goal
        idle, before, due = 0, self.pose(), time.monotonic()
        for _ in range(self.timeout if steps is None else steps):
            if not self.drive(goal):
                return "ended: the episode is over"
            if self.pace:
                due += self.dt
                time.sleep(max(0., due - time.monotonic()))
            if steps is None and self.reached(goal, axes):
                return "done"
            now = self.pose()
            idle, before = idle + 1 if self.idle(before, now) else 0, now
            if steps is None and self.patience and idle >= self.patience:
                break
        if steps is not None:
            return "done"
        self.target = None  # do not keep pushing toward a goal the robot could not reach
        now = self.pose()
        short = [f"{k} is {now[k]:.3f}, not {goal[k]:.3f}" for k in axes if not self.same(k, now[k], goal[k])]
        return "stalled: " + (", ".join(short) + " (blocked or out of reach)" if short else "the robot did not settle")
