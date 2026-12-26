"""Interruptible setpoint loop for simulators. Call all methods on one owner thread."""
import math
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from loop import decode, prompt, recent, said


class Live:
    def __init__(self, robot, model, *, lease=.6, max_age=2., budget=12, ticks=80, clock=monotonic):
        if not all(math.isfinite(v) and v > 0 for v in (lease, max_age)):
            raise ValueError("Use finite positive durations in seconds")
        if type(budget) is not int or budget < 1:
            raise ValueError("Use a positive request budget")
        self.robot, self.model, self.clock = robot, model, clock
        self.axes = list(robot.axes)
        if not self.axes or len(set(self.axes)) != len(self.axes) or not all(
                isinstance(k, str) and k for k in self.axes):
            raise ValueError("Declare unique, nonempty axis names")
        self.limits = getattr(robot, "limits", None)
        self.lease, self.max_age, self.budget, self.ticks = lease, max_age, budget, ticks
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.pending = {}
        self.generation = self.calls = self.dropped = self.paths = 0
        self.previous = self.goal = None
        self.note, self.queue, self.asked, self.latency, self.events = "", [], None, None, []
        self.finishing = False
        self._start([])

    def steer(self, goal=None):
        """Revoke the old path locally, even if its SDK call is still running."""
        self.generation += 1
        self.previous = self.goal if goal else None
        self.goal, self.note, self.queue, self.asked, self.events = goal, "", [], None, []
        self.finishing = False
        self._start([])
        self.robot.hold()
        for job in self.pending:
            job.cancel()  # best effort only; generation is the actual guard

    def _start(self, plan):
        self.plan, self.index, self.spent, self.stalled = plan, 0, 0, False
        self.paths += 1

    def _resume(self, plan):
        """A path planned from an older snapshot may repeat targets reached since. Skip that prefix
        when it matches, in order, every target reached after some point of the current path."""
        same, done = getattr(self.robot, "same", None), self.plan[:self.index]
        for start in range(len(done) if same else 0):
            k = len(done) - start
            if k < len(plan) and all(same(a, b) for a, b in zip(plan, done[start:])):
                return plan[k:]
        return plan

    @property
    def target(self):
        return self.plan[self.index] if self.index < len(self.plan) and not self.stalled else None

    @property
    def thinking(self):
        return any(g == self.generation and not job.done()
                   for job, (g, _) in self.pending.items())

    def due(self):
        """Ask when idle, or once per path when the time left is about one model latency, so the
        reply lands as the path ends. Robots without eta() are asked as soon as a path starts."""
        if self.target is None:
            return not self.queue
        if self.queue or self.asked == self.paths:
            return False
        eta = getattr(self.robot, "eta", None)
        return eta is None or self.latency is None or eta(self.plan[self.index:]) <= self.latency

    def status(self):
        n, k = len(self.plan), self.index + 1
        return ("none" if not n else f"stalled at target {k} of {n}" if self.stalled else
                f"done ({n} targets)" if self.index >= n else f"at target {k} of {n}")

    def progress(self):
        text = self.status()
        if self.target is not None:
            text = f"moving to target {self.index + 1} of {len(self.plan)}: {dict(zip(self.axes, self.target))}"
        return text + (f"; then {len(self.queue)} queued targets" if self.queue else "")

    def tick(self):
        """Sample, accept at most one current reply, request again, advance at most once."""
        try:
            return self._tick()
        except Exception:
            self.steer()
            raise

    def _tick(self):
        sampled = self.clock()
        state, cameras = self.robot.observe()
        for job, (generation, sent) in list(self.pending.items()):
            if generation != self.generation:
                if job.done():
                    del self.pending[job]
                    self.dropped += 1
                continue
            now = self.clock()
            if now - sent >= self.max_age:
                self.steer()
                return "expired"
            if not job.done():
                continue
            del self.pending[job]
            self.latency = now - sent if self.latency is None else .7 * self.latency + .3 * (now - sent)
            reply = job.result()
            kind, plan, note = decode(reply, self.axes, self.limits)
            self.note = self.note if note is None else note
            if kind in ("path", "next"):
                self.events.append(said(reply))
            if kind == "finish":
                # Decided from a snapshot taken mid-path: let the path and its queue run out first.
                self.finishing = True
            elif kind == "path" or (kind == "next" and self.target is None):
                if self.target is not None:
                    self.events.append(f"result: previous path replaced {self.status()}")
                self._start(self._resume(plan) if kind == "path" and self.target is not None else plan)
                self.queue = []
            elif kind == "next":
                self.queue = plan
            self.deadline = min(now + self.lease, sent + self.max_age)

        if self.finishing and self.target is None and not self.queue:
            self.steer()
            return "finished"
        if not self.goal:
            return "idle"
        # At most one request per generation. Reserve a second slot for redirection.
        busy = any(g == self.generation for g, _ in self.pending.values())
        if self.due() and not busy and not self.finishing and self.calls < self.budget and len(self.pending) < 2:
            memory = (f"Previous goal for context: {self.previous}\n{recent(self.events)}"
                      f"Your last note: {self.note or '-'}\nCurrent path: {self.progress()}\n")
            if self.target is not None:
                memory += ('The robot keeps executing this path while you think and should be finishing it '
                           'when your reply arrives. So that it does not stop and wait, reply {"next":[...]} '
                           'with the targets that should follow it. Reply {"keep":true} only if what comes next '
                           'depends on how this path turns out. Send "path" only to correct what the robot is '
                           'doing now; a new path restarts from its first target.\n')
            job = self.pool.submit(self.model, prompt(self.goal, self.robot, state, memory),
                                   list(cameras.items()))
            self.pending[job] = self.generation, sampled
            self.calls += 1
            self.asked, busy = self.paths, True

        target = self.target
        if target is not None:
            if self.clock() < self.deadline:
                ended = self.robot.step(list(target))
                if type(ended) is not bool:
                    raise TypeError("step must return bool")
                if ended:
                    self.steer()
                    return "ended"
                self.spent += 1
                reached = getattr(self.robot, "reached", None)
                if reached and reached(target):
                    self.index, self.spent = self.index + 1, 0
                    if self.index >= len(self.plan):
                        self.events.append(f"result: {self.status()}")
                        if self.queue:
                            self._start(self.queue)
                            self.queue = []
                elif reached and self.spent >= self.ticks:
                    self.stalled = True
                    self.events.append(f"result: {self.status()}" + ("; queued path dropped" if self.queue else ""))
                    self.queue = []  # never run a plan made for a success that did not happen
                    self.finishing = False  # nor finish on it: ask again
                    self.robot.hold()
                return "step"
            self.events.append(f"result: no fresh reply within the lease, stopped {self.status()}")
            self.plan, self.queue = [], []
            self.robot.hold()
        if not busy and self.calls >= self.budget:
            self.steer()
            return "budget"
        return "waiting"

    def close(self):
        try:
            self.steer()
        finally:
            self.pool.shutdown(wait=False, cancel_futures=True)
