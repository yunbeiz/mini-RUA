import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import Mock
from demo import Stage, TwinRails, scripted
from loop import decode, follow, rethink, run
from models import openai_model, claude_model


class TestLoop(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "trace"

    def test_same_loop_two_robots(self):
        for cls in Stage, TwinRails:
            robot = cls()
            self.assertEqual(run("home", scripted, robot, self.path / cls.__name__), "environment_ended")
            self.assertTrue(all(x == 0 for x in robot.position))

    def test_axis_order(self):
        self.assertEqual(decode('{"move":{"y":0.7,"x":-1}}', Stage.axes), ("path", [[-1, .7]], None))

    def test_reject_malformed_and_nonfinite(self):
        for v in ('[]', '{}', '{"finish":1}', '{"move":{"x":true,"y":0}}',
                  '{"move":{"x":2,"y":0}}', '{"move":{"x":NaN,"y":0}}',
                  '{"move":{"x":1,"y":1,"z":0}}', '{"move":{"x":1}}'):
            with self.assertRaises(ValueError):
                decode(v, Stage.axes)

    def test_bad_then_finish(self):
        m = Mock(side_effect=["bad", '{"finish":true}'])
        robot = Stage()
        self.assertEqual(run("home", m, robot, self.path), "model_finished")
        self.assertEqual(tuple(robot.position), robot.start)
        self.assertIn("Earlier: you sent bad\nEarlier: result: rejected: Expected one JSON object", m.call_args[0][0])

    def test_unknown_move_never_retried(self):
        robot = Stage()
        robot.step = Mock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            run("home", scripted, robot, self.path)
        robot.step.assert_called_once()
        self.assertEqual((self.path/"000/status.txt").read_text(), "unconfirmed")

    def test_rethink_has_no_control_channel(self):
        robot = TwinRails()
        m = Mock(side_effect=scripted)
        self.assertEqual(run("home", m, robot, self.path, turns=1), "turn_limit")
        pos = robot.position[:]
        replay = Mock(return_value='{"move":{"left":0,"right":0,"lift":0}}')
        self.assertEqual(rethink(self.path/"000", replay), [[0, 0, 0]])
        self.assertEqual(m.call_args, replay.call_args)
        self.assertEqual(robot.position, pos)
        with self.assertRaises(FileExistsError):
            run("home", m, robot, self.path)

    def test_provider_blocks_with_mock_clients(self):
        client = Mock()
        client.responses.create.return_value = Box(output_text="gpt")
        client.messages.create.return_value = Box(content=[Box(type="text", text="opus")])
        self.assertEqual(openai_model("x", client)("q", [("front", b"abc")]), "gpt")
        self.assertEqual(claude_model("y", client)("q", [("front", b"abc")]), "opus")
        a = client.responses.create.call_args.kwargs["input"][0]["content"]
        b = client.messages.create.call_args.kwargs["messages"][0]["content"]
        self.assertEqual(a[1]["image_url"], "data:image/png;base64,YWJj")
        self.assertEqual(b[1]["source"]["data"], "YWJj")
        self.assertEqual(a[0]["text"], b[0]["text"])

    def test_bedrock_routes_usage_and_cost(self):
        from models import Bedrock
        sent = []

        def post(url, headers, data, timeout):
            sent.append((url, json.loads(data)))
            if "openai" in url:
                body = {"output": [{"content": [{"type": "output_text", "text": "gpt"}]}], "status": "completed",
                        "usage": {"input_tokens": 1000, "output_tokens": 50,
                                  "input_tokens_details": {"cached_tokens": 400},
                                  "output_tokens_details": {"reasoning_tokens": 20}}}
            else:
                body = {"output": {"message": {"content": [{"text": "opus"}]}}, "stopReason": "end_turn",
                        "usage": {"inputTokens": 1000, "outputTokens": 100}}
            return Box(status_code=200, ok=True, json=lambda: body)

        claude = Bedrock("us.anthropic.claude-opus-5-5", key="secret", post=post)
        self.assertEqual(claude("q", [("front", b"abc")]), "opus")
        url, body = sent[-1]
        self.assertTrue(url.endswith("/model/us.anthropic.claude-opus-5-5/converse"))
        self.assertEqual(body["messages"][0]["content"],
                         [{"text": "Camera front"}, {"image": {"format": "png", "source": {"bytes": "YWJj"}}},
                          {"text": "q"}])
        self.assertAlmostEqual(claude.log[-1]["cost"], (1000 * 4 + 100 * 20) / 1e6)
        gpt = Bedrock("us.openai.gpt-6.1-sol", key="secret", post=post)
        self.assertEqual(gpt.chat([{"role": "user", "content": ["hi"]}], system="be brief"), "gpt")
        url, body = sent[-1]
        self.assertTrue(url.endswith("/openai/v1/responses"))
        self.assertEqual((body["instructions"], body["reasoning"], body["store"]), ("be brief", {"effort": "low"}, False))
        self.assertAlmostEqual(gpt.log[-1]["cost"], (600 * 2 + 400 * .1 + 50 * 10) / 1e6)
        cached = Bedrock("us.anthropic.claude-opus-5-5", key="secret", post=post, cache=True)
        cached.chat([{"role": "user", "content": ["a"]}, {"role": "assistant", "content": ["b"]},
                     {"role": "user", "content": ["c"]}], system="s")
        body = sent[-1][1]
        self.assertEqual(body["system"][-1], {"cachePoint": {"type": "default"}})
        self.assertEqual(body["messages"][1]["content"][-1], {"cachePoint": {"type": "default"}})
        self.assertEqual(len(body["messages"][2]["content"]), 1)  # the newest message is not cached
        bad = Bedrock("us.openai.gpt-6.1-sol", key="secret", retries=0,
                      post=lambda *a, **k: Box(status_code=403, ok=False, json=lambda: {"message": "no secret"}))
        with self.assertRaises(RuntimeError) as err:
            bad("q", [])
        self.assertNotIn("secret", str(err.exception))
        self.assertIn("error", bad.log[-1])

    def test_paths_keep_notes_and_limits(self):
        axes, lim = ("x", "y"), {"x": (0, 2)}
        self.assertEqual(decode('Sure! ```json\n{"path":[{"x":2,"y":0},{"x":0,"y":-1}],"note":"n"}\n```', axes, lim),
                         ("path", [[2, 0], [0, -1]], "n"))
        self.assertEqual(decode('{"next":[{"x":1,"y":0}]}', axes, lim), ("next", [[1, 0]], None))
        self.assertEqual(decode('{"keep":true,"note":"wait"}', axes), ("keep", [], "wait"))
        self.assertEqual(decode('{"finish":true}', axes), ("finish", [], None))
        self.assertEqual(len(decode('{"keep":true,"note":"%s"}' % ("a" * 400), axes)[2]), 300)
        for v in ('{"move":{"x":-0.5,"y":0}}', '{"path":[]}', '{"path":[%s]}' % ",".join(['{"x":1,"y":0}'] * 6),
                  '{"keep":1}', '{"keep":true,"move":{"x":1,"y":0}}', '{"finish":true,"note":3}',
                  '{"next":[]}', '{"path":[{"x":1,"y":0}],"next":[{"x":1,"y":0}]}'):
            with self.assertRaises(ValueError):
                decode(v, axes, lim)

    def test_follow_visits_targets_in_order(self):
        from live_demo import Table
        table = Table()
        seen = []
        table.step = lambda t, step=table.step: seen.append(tuple(t)) or step(t)
        self.assertEqual(follow(table, [[.05, 0], [0, .05]]), "done (2 targets)")
        self.assertEqual(table.position, {"x": 0, "y": .05})
        self.assertEqual(seen, [(.05, 0)] * 2 + [(0, .05)] * 2)
        self.assertEqual(follow(table, [[1, 1]], ticks=3), "stalled at target 1 of 1")

    def test_libero_tracker(self):
        try:
            import numpy as np
            import PIL.Image
            import scipy
        except ImportError:
            self.skipTest("Optional adapter test needs NumPy, SciPy and Pillow")
        from libero_live import Panda
        o = {"robot0_eef_pos": np.zeros(3), "robot0_eef_quat": np.array([1., 0, 0, 0]),
             "robot0_gripper_qpos": np.array([.04, -.04]), "robot0_gripper_qvel": np.zeros(2),
             "agentview_image": np.zeros((4, 4, 3), dtype=np.uint8),
             "robot0_eye_in_hand_image": np.zeros((4, 4, 3), dtype=np.uint8)}
        env = Mock()
        env.step.return_value = o, 0, False, {}
        scene = Box(base=[-.5, 0, .4], state=lambda: ({"cup": {"center": [0, 0, 0]}}, {"plate_region": [1, 0, 0]}))
        arm = Panda(env, o, scene=scene, steps=2)
        state, cams = arm.observe()
        self.assertEqual(state["gripper"], {"at": [0, 0, 0], "yaw": 0, "width": .08, "command": "open"})
        self.assertEqual(state["regions"], {"plate_region": [1, 0, 0]})
        self.assertEqual(list(cams), ["front", "wrist"])
        self.assertTrue(cams["front"].startswith(b"\x89PNG"))
        self.assertFalse(arm.step([.003, -1, 0, 0, -1]))
        action = env.step.call_args[0][0]
        np.testing.assert_allclose(action, [.00075, -.25, 0, 0, 0, 0, -1], atol=1e-5)  # 1.25 cm stride toward -y
        arm.hold()
        np.testing.assert_allclose(arm.setpoint, 0)  # hold revokes the setpoint's lead
        self.assertTrue(arm.reached([0, 0, .005, 0, -1]))  # within 1 cm, fingers long settled
        self.assertTrue(arm.reached([0, 0, 0, 3.1, -1]))  # a half turn is the same grasp
        self.assertFalse(arm.reached([0, 0, .02, 0, -1]))
        self.assertFalse(arm.reached([0, 0, 0, .5, -1]))
        self.assertTrue(arm.step([0, 0, 0, 1.2, 1]))  # step budget reached
        turn = env.step.call_args[0][0][3:6]
        np.testing.assert_allclose(turn, [0, 0, .4], atol=1e-9)  # 1.2 rad about +z, clipped
        self.assertFalse(arm.reached([0, 0, 0, 0, 1]))  # fingers just started closing
        self.assertEqual(arm.eta([[0, 0, .25, 0, 1]]), float("inf"))  # fingers still closing
        arm.settled = 8
        self.assertAlmostEqual(arm.eta([[0, 0, .25, 0, 1], [0, 0, .5, 0, 1]]), 1 + .15 + 1 + .15)
        self.assertEqual(arm.eta([[0, 0, .25, 0, 1], [0, 0, .25, 0, -1]]), float("inf"))  # a release ahead
        self.assertTrue(arm.same([0, 0, 0, 1.5, 1], [.01, 0, 0, -1.6, .5]))
        self.assertFalse(arm.same([0, 0, 0, 0, 1], [0, 0, 0, 0, -1]))


if __name__ == "__main__":
    unittest.main()
