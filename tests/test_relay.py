"""The relay for third-party agent CLIs against a fake Chat Completions server: no network."""
import json
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from bench.relay import Relay, restore, slim


def test_kimi_ids_come_back_and_other_ids_stay():
    body = restore({"messages": [{"role": "assistant", "tool_calls": [{"id": "functions_Bash_0"}, {"id": "call_abc_1"}]},
                                 {"role": "tool", "tool_call_id": "functions_Read_file_12"}, {"role": "user", "content": "hi"}]})
    assert [c["id"] for c in body["messages"][0]["tool_calls"]] == ["functions.Bash:0", "call_abc_1"]
    assert body["messages"][1]["tool_call_id"] == "functions.Read_file:12"


def test_adds_the_key_counts_tokens_and_passes_the_stream_through(tmp_path):
    seen = {}

    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            seen["auth"], seen["path"] = self.headers["Authorization"], self.path
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for chunk in ({"choices": [{"delta": {"content": "hel"}}]}, {"choices": [{"delta": {"content": "lo"}}]},
                          {"choices": [], "usage": {"prompt_tokens": 50, "completion_tokens": 7, "prompt_tokens_details": {"cached_tokens": 40}}}):
                self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
            self.wfile.write(b"data: [DONE]\n\n")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log = tmp_path / "usage.jsonl"
    relay = Relay(f"http://127.0.0.1:{server.server_address[1]}", "real-key", log)
    request = urllib.request.Request(f"http://127.0.0.1:{relay.port}/openai/v1/chat/completions", headers={"Authorization": "Bearer local"},
                                     data=json.dumps({"model": "m", "stream": True, "messages": [{"role": "tool", "tool_call_id": "functions_Bash_3"}]}).encode())
    text = urllib.request.urlopen(request, timeout=10).read().decode()
    relay.close(), server.shutdown()
    assert text.count("data: ") == 4 and '"content": "lo"' in text
    assert seen["auth"] == "Bearer real-key" and seen["path"] == "/openai/v1/chat/completions"
    assert seen["body"]["messages"][0]["tool_call_id"] == "functions.Bash:3" and seen["body"]["stream_options"] == {"include_usage": True}
    assert json.loads(log.read_text())["input"] == 50 and json.loads(log.read_text())["cached"] == 40


def test_images_travel_as_jpeg_and_the_older_half_gives_way_when_a_request_is_too_large():
    import base64, io, random
    from PIL import Image

    def png(seed):
        out = io.BytesIO()
        Image.frombytes("RGB", (64, 64), random.Random(seed).randbytes(64 * 64 * 3)).save(out, "PNG")  # noise, so that it does not compress
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()

    def body(n):
        return {"messages": [{"role": "user", "content": "go"}] + [
            {"role": "tool", "content": [{"type": "text", "text": f"image {i}"}, {"type": "image_url", "image_url": {"url": png(i)}}]} for i in range(n)]}

    seen, gone = {}, set()
    first = body(4)
    assert slim(first, 10 ** 6, seen, gone) == (4, 0)  # all fit: only the format changes
    assert all(m["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,") for m in first["messages"][1:])
    one = len(first["messages"][1]["content"][1]["image_url"]["url"])
    six = body(6)
    assert slim(six, int(4.5 * one) + 2000, seen, gone) == (6, 3)  # too large: the older half becomes a note, the newer half stays
    assert [m["content"][1]["type"] for m in six["messages"][1:]] == ["text"] * 3 + ["image_url"] * 3
    again = body(7)
    assert slim(again, int(4.5 * one) + 2000, seen, gone) == (7, 3)  # what was given up stays given up; nothing more has to go
    assert again["messages"][1]["content"][1]["text"].startswith("[an earlier image")
