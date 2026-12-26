"""A local relay between a third-party agent CLI and a Chat Completions endpoint, for the CLI baselines.

    relay = Relay("https://bedrock-runtime.us-west-2.amazonaws.com", key, log="usage.jsonl")
    base_url = f"http://127.0.0.1:{relay.port}/openai/v1"        # give this to the CLI, with any key

It adds the real key, so the CLI's sandbox never holds it, and writes each call's token usage to a file, so every
CLI is counted the same way. It also undoes two mismatches between these CLIs and Bedrock. Kimi's models name their
tool calls `functions.Name:N` and only parse the next call when the earlier ones keep those names, while Kimi Code
CLI sends them back as `functions_Name_N`; the relay restores the punctuation. And with `limit`, it keeps requests
under the size Bedrock accepts for Kimi and Qwen models (about 4 MB, which is five 768 px camera images as PNG):
images travel as JPEG, and when a request is still too large the older half of its images give way to a note.
"""
import base64
import hashlib
import io
import json
import re
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def restore(body):
    """Kimi's own ids for tool calls, where a client has replaced their punctuation."""
    def native(i):
        m = re.fullmatch(r"functions_(.+)_(\d+)", i or "")
        return f"functions.{m[1]}:{m[2]}" if m else i
    for message in body.get("messages") or []:
        for call in message.get("tool_calls") or []:
            call["id"] = native(call.get("id"))
        if message.get("role") == "tool":
            message["tool_call_id"] = native(message.get("tool_call_id"))
    return body


def slim(body, limit, seen, gone):
    """Images as JPEG; while the request is larger than `limit` bytes, the older half of its images become a note.
    `seen` (PNG -> JPEG) and `gone` (images given up) persist between calls, so one image always travels the same way."""
    from PIL import Image
    parts = [p for m in body.get("messages") or [] if isinstance(m.get("content"), list)
             for p in m["content"] if isinstance(p, dict) and p.get("type") == "image_url"]
    for p in parts:
        url = p["image_url"]["url"]
        mark = hashlib.md5(url.encode()).hexdigest()
        if url.startswith("data:image/png;base64,") and mark not in seen:
            out = io.BytesIO()
            Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGB").save(out, "JPEG", quality=85)
            seen[mark] = "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
        p["image_url"]["url"], p["mark"] = seen.get(mark, url), mark
    kept = [p for p in parts if p["mark"] not in gone]
    while kept and sum(len(p["image_url"]["url"]) for p in kept) + len(json.dumps(body)) - sum(len(p["image_url"]["url"]) for p in parts) > limit:
        gone.update(p["mark"] for p in kept[:(len(kept) + 1) // 2])
        kept = kept[(len(kept) + 1) // 2:]
    for p in parts:
        mark = p.pop("mark")
        if mark in gone:
            p.clear()
            p.update(type="text", text="[an earlier image, no longer kept]")
    return len(parts), len(parts) - len(kept)


class Relay:
    def __init__(self, upstream, key, log=None, limit=None):
        lock, seen, gone = threading.Lock(), {}, set()

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def body(self):
                if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
                    data = b""
                    while size := int(self.rfile.readline().split(b";")[0] or b"0", 16):
                        data += self.rfile.read(size)
                        self.rfile.readline()
                    return data
                return self.rfile.read(int(self.headers.get("Content-Length") or 0))

            def forward(self, data=None):
                images = None
                if data:
                    body = restore(json.loads(data))
                    if body.get("stream"):
                        body.setdefault("stream_options", {})["include_usage"] = True
                    if limit:
                        with lock:
                            images = slim(body, limit, seen, gone)
                    data = json.dumps(body).encode()
                request = urllib.request.Request(upstream + self.path, data=data, method=self.command, headers={
                    "Authorization": f"Bearer {key}", "Content-Type": "application/json", "Accept-Encoding": "identity"})
                try:
                    response = urllib.request.urlopen(request, timeout=900)
                except urllib.error.HTTPError as err:
                    response = err
                self.send_response(response.status if hasattr(response, "status") else response.code)
                self.send_header("Content-Type", response.headers.get("Content-Type") or "application/json")
                self.send_header("Connection", "close")
                self.end_headers()
                usage, t0, said = None, time.time(), b""
                for line in response:  # passes a stream through as it arrives
                    self.wfile.write(line)
                    self.wfile.flush()
                    said = said or line
                    text = line[6:] if line.startswith(b"data: ") else line
                    if b'"usage"' in text:
                        try:
                            usage = json.loads(text).get("usage") or usage
                        except ValueError:
                            pass
                if log and data:
                    with lock, open(log, "a") as f:
                        u = usage or {}
                        status = getattr(response, "status", None)
                        note = {"bytes": len(data), **({"images": images[0], "images_dropped": images[1]} if images else {}),
                                **({"error": said[:300].decode(errors="replace")} if status != 200 else {})}
                        f.write(json.dumps({"seconds": round(time.time() - t0, 2), "status": status,
                                            "input": u.get("prompt_tokens", 0), "output": u.get("completion_tokens", 0),
                                            "cached": (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0), **note}) + "\n")

            def do_POST(self):
                self.forward(self.body())

            def do_GET(self):
                self.forward()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()


if __name__ == "__main__":  # python -m bench.relay <upstream> <key file> <log>: a relay to try a CLI by hand
    import sys
    relay = Relay(sys.argv[1], open(sys.argv[2]).read().split("\n")[0].split()[-1], sys.argv[3])
    print(relay.port, flush=True)
    threading.Event().wait()
