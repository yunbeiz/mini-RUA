"""Control the clock and deliver requests out of order without sleeping."""
from concurrent.futures import Future
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch
from live import Live
from live_demo import Rail, Table

RED = '{"move":{"x":0.9}}'
BLUE = '{"move":{"x":-0.8}}'


class TestLive(TestCase):
    def setUp(self):
        self.now = 0.
        self.rail = Rail()
        self.rail.hold = Mock()
        self.asks = []

        def submit(model, prompt, images):
            job = Future()
            job.set_running_or_notify_cancel()
            self.asks.append((job, prompt, images))
            return job

        with patch("live.ThreadPoolExecutor") as pool:
            pool.return_value.submit.side_effect = submit
            self.a = Live(self.rail, None, clock=lambda: self.now)
        self.addCleanup(self.a.close)
        self.a.steer("red")
        self.assertEqual(self.a.tick(), "waiting")

    def answer(self, data, index=-1):
        self.asks[index][0].set_result(data)
        return self.a.tick()

    def test_late_red_after_blue(self):
        self.assertEqual(self.answer(RED), "step")
        self.assertTrue(self.a.thinking)
        self.a.steer("blue")
        self.rail.hold.assert_called()
        self.assertEqual(self.a.tick(), "waiting")
        self.assertEqual(self.rail.position["x"], .025)
        self.assertIn("Previous goal for context: red", self.asks[-1][1])
        self.assertEqual(self.answer(BLUE), "step")
        self.assertEqual(self.rail.position["x"], 0.)
        self.assertEqual(self.answer(RED, 1), "step")
        self.assertLess(self.rail.position["x"], 0.)
        self.assertEqual(self.a.dropped, 1)

    def test_stop_before_completed_reply_is_consumed(self):
        self.asks[0][0].set_result(RED)
        self.a.steer()
        self.assertEqual(self.a.tick(), "idle")
        self.assertEqual(self.rail.position["x"], 0)
        self.assertEqual(self.a.calls, 1)
        self.assertEqual(self.a.dropped, 1)

    def test_no_backlog_on_rapid_redirects(self):
        for k in range(30):
            self.a.steer(str(k))
            self.a.tick()
        self.assertEqual(self.a.calls, 2)
        self.asks[0][0].set_exception(TimeoutError())
        self.a.tick()
        self.assertEqual(self.a.calls, 3)
        self.assertTrue(self.asks[-1][1].startswith("Task: 29\n"))
        self.assertEqual(self.rail.frames, 32)

    def test_lease_expires_while_next_request_pending(self):
        self.answer(RED)
        self.rail.hold.reset_mock()
        self.now = .6
        self.assertEqual(self.a.tick(), "waiting")
        self.rail.hold.assert_called_once()
        self.assertEqual(self.rail.position["x"], .025)
        self.assertEqual(self.answer(BLUE), "step")

    def test_request_timeout(self):
        self.now = 2.
        self.assertEqual(self.a.tick(), "expired")
        self.assertEqual(self.answer(RED), "idle")
        self.assertEqual(self.rail.position["x"], 0.)

    def test_stale_result_cannot_move(self):
        self.now = 2.01
        self.assertEqual(self.answer(RED), "expired")
        self.assertIsNone(self.a.goal)
        self.assertEqual(self.rail.position["x"], 0.)

    def test_newest_state_and_labelled_image(self):
        self.rail.observe = lambda: ({"fresh": 17}, {"wrist": b"png"})
        self.a.tick()
        self.assertEqual(self.a.calls, 1)
        self.answer(RED)
        self.assertIn('"fresh": 17', self.asks[-1][1])
        self.assertEqual(self.asks[-1][2], [("wrist", b"png")])

    def test_bad_answer_revokes_motion(self):
        self.answer(RED)
        with self.assertRaises(ValueError):
            self.answer('{"move":{"x":2}}')
        self.assertIsNone(self.a.target)
        self.assertEqual(self.a.tick(), "idle")

    def test_step_error_never_replayed(self):
        self.rail.step = Mock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            self.answer(RED)
        self.assertEqual(self.answer(RED), "idle")
        self.rail.step.assert_called_once()

    def test_finish(self):
        self.assertEqual(self.answer('{"finish":true}'), "finished")
        self.assertEqual(self.a.tick(), "idle")

    def test_finish_lets_the_running_path_end(self):
        self.assertEqual(self.answer('{"path":[{"x":0.05},{"x":0}]}'), "step")
        self.assertEqual(self.answer('{"finish":true}'), "step")  # e.g. a release that is still under way
        calls, result = self.a.calls, "step"
        while result == "step":
            result = self.a.tick()
        self.assertEqual((result, self.rail.position["x"], self.a.calls), ("finished", 0, calls))

    def test_stall_cancels_finish(self):
        self.a.ticks = 2
        self.answer(RED)
        self.assertEqual(self.answer('{"finish":true}'), "step")  # the path stalls on this tick
        self.assertEqual(self.a.tick(), "waiting")  # so the model is asked again instead
        self.assertIn("stalled at target 1 of 1", self.asks[-1][1])

    def test_terminal(self):
        self.rail.step = Mock(return_value=True)
        self.assertEqual(self.answer(RED), "ended")
        self.assertEqual(self.answer(RED), "idle")

    def test_path_progress_and_note(self):
        self.assertEqual(self.answer('{"path":[{"x":0.05},{"x":0}],"note":"out and back"}'), "step")
        self.assertIn("Your last note: out and back", self.asks[-1][1])  # look-ahead request at once
        self.assertIn("Current path: moving to target 1 of 2: {'x': 0.05}", self.asks[-1][1])
        self.assertEqual(self.a.tick(), "step")
        self.assertEqual((self.rail.position["x"], self.a.index), (.05, 1))
        self.assertEqual(self.answer('{"keep":true}'), "step")  # keep must not restart the path
        self.assertEqual(self.a.calls, 2)  # and nothing changed, so nobody asks again yet
        self.assertEqual(self.a.tick(), "step")
        self.assertEqual((self.rail.position["x"], self.a.progress()), (0, "done (2 targets)"))
        self.assertEqual(self.a.tick(), "waiting")  # the path finished: ask what comes next
        self.assertEqual(self.a.calls, 3)
        self.assertIn("Current path: done (2 targets)", self.asks[-1][1])
        self.assertIn('Earlier: you sent {"path":[{"x":0.05},{"x":0}],"note":"out and back"}\n'
                      'Earlier: result: done (2 targets)\n', self.asks[-1][1])
        self.assertEqual(self.a.note, "out and back")

    def test_next_runs_without_waiting_for_a_reply(self):
        self.answer('{"path":[{"x":0.1}]}')
        self.assertEqual(self.answer('{"next":[{"x":0}]}'), "step")  # queued while still moving
        self.assertEqual(self.a.progress(), "moving to target 1 of 1: {'x': 0.1}; then 1 queued targets")
        calls = self.a.calls
        self.a.tick()
        self.a.tick()  # reaches 0.1 and starts the queued path at once
        self.assertEqual(self.a.progress(), "moving to target 1 of 1: {'x': 0}")
        self.assertEqual(self.a.tick(), "step")
        self.assertEqual(self.rail.position["x"], .075)  # heading back without waiting for a reply
        self.assertEqual(self.a.calls, calls + 1)  # one request, because a new path started
        self.assertIn("moving to target 1 of 1: {'x': 0}", self.asks[-1][1])

    def test_stale_restatement_skips_reached_targets(self):
        self.answer('{"path":[{"x":0.025},{"x":0.05},{"x":0.5}]}')  # reaches 0.025 at once
        self.a.tick()  # reaches 0.05
        self.assertEqual(self.a.index, 2)
        # A reply planned before the robot got there restates the first two targets.
        self.assertEqual(self.answer('{"path":[{"x":0.025},{"x":0.05},{"x":0.4}]}'), "step")
        self.assertEqual((self.a.plan, self.rail.position["x"]), ([[.4]], .075))
        # Nothing of the current path has been reached yet, so nothing is skipped.
        self.assertEqual(self.answer('{"path":[{"x":0.025},{"x":0.3}]}'), "step")
        self.assertEqual(self.a.plan, [[.025], [.3]])

    def test_lookahead_waits_until_eta_matches_latency(self):
        self.rail.eta = Mock(return_value=5.)
        self.now = 1.5  # the first reply took 1.5 s
        self.assertEqual(self.answer(RED), "step")
        self.assertEqual(self.a.calls, 1)  # 5 s of motion left: too early to ask
        self.rail.eta.return_value = 1.
        self.assertEqual(self.a.tick(), "step")
        self.assertEqual(self.a.calls, 2)
        self.assertIn("should be finishing it when your reply arrives", self.asks[-1][1])
        self.a.tick()
        self.assertEqual(self.a.calls, 2)  # one look-ahead per path

    def test_stall_drops_queued_plan(self):
        self.a.ticks = 3
        self.answer(RED)
        self.answer('{"next":[{"x":0}]}')
        self.assertEqual(self.a.tick(), "step")  # third step on one target: stalled, queue dropped
        self.assertEqual(self.a.progress(), "stalled at target 1 of 1")
        self.assertEqual(self.a.tick(), "waiting")
        self.assertIn("stalled at target 1 of 1", self.asks[-1][1])
        self.assertIn("Earlier: result: stalled at target 1 of 1; queued path dropped", self.asks[-1][1])

    def test_keep_renews_lease(self):
        self.answer(RED)
        self.now = .5
        self.assertEqual(self.answer('{"keep":true}'), "step")
        self.now = .9  # past the first lease, inside the renewed one
        self.assertEqual(self.a.tick(), "step")
        self.now = 1.2
        self.assertEqual(self.a.tick(), "waiting")

    def test_stall_stops_motion(self):
        self.a.ticks = 2
        self.answer(RED)
        self.assertEqual(self.a.tick(), "step")
        self.rail.hold.assert_called()
        self.assertEqual(self.a.tick(), "waiting")
        self.assertEqual(self.a.progress(), "stalled at target 1 of 1")
        self.assertEqual(self.rail.position["x"], .05)

    def test_budget(self):
        self.a.budget = 1
        self.assertEqual(self.answer(RED), "step")
        self.now = .65
        self.assertEqual(self.a.tick(), "budget")
        self.assertEqual(self.a.calls, 1)


class ThreadTest(TestCase):
    def test_direct_model_worker_cannot_block_steering(self):
        started, release = Event(), Event()

        def model(prompt, images):
            if prompt.startswith("Task: red"):
                started.set()
                release.wait(3)
            return '{"move":{"x":-0.8,"y":-0.5}}'

        table = Table()
        live = Live(table, model)
        try:
            live.steer("red")
            live.tick()
            self.assertTrue(started.wait(2))
            live.steer("blue")
            live.tick()
            self.assertEqual(len(live.pending), 2)
            list(live.pending)[-1].result(timeout=2)
            self.assertEqual(live.tick(), "step")
            self.assertEqual(table.position, {"x": -.025, "y": -.025})
        finally:
            release.set()
            live.close()
