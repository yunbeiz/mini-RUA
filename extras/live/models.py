"""Optional model adapters. A model is just a callable taking (text, labelled_pngs) and returning text."""
import json
import os
import time
from base64 import b64encode
from urllib.parse import quote

# USD per million tokens: (input, cached input, output). List prices, checked 2026-12-20.
PRICES = {"claude-opus-5-5": (4.0, 0.2, 20.0), "claude-sonnet-5-5": (2.0, 0.1, 10.0),
          "gpt-6.1-sol": (2.0, 0.1, 10.0), "gpt-6-astra": (10.0, 1.0, 50.0)}
BEDROCK = {"opus-5.5": "us.anthropic.claude-opus-5-5", "sonnet-5.5": "us.anthropic.claude-sonnet-5-5",
           "gpt-6.1-sol": "us.openai.gpt-6.1-sol", "gpt-6-astra": "us.openai.gpt-6-astra"}


def openai_model(name, client=None):
    if client is None:
        from openai import OpenAI
        client = OpenAI(max_retries=0, timeout=60)

    def call(prompt, images):
        blocks = []
        for label, png in images:
            data = b64encode(png).decode("ascii")
            blocks.extend([{"type": "input_text", "text": "Camera " + label},
                           {"type": "input_image", "image_url": "data:image/png;base64," + data}])
        blocks.append({"type": "input_text", "text": prompt})
        return client.responses.create(
            model=name, store=False, input=[{"role": "user", "content": blocks}]
        ).output_text
    return call


def claude_model(name, client=None):
    if client is None:
        from anthropic import Anthropic
        client = Anthropic(max_retries=0, timeout=60)

    def call(prompt, images):
        blocks = []
        for label, png in images:
            blocks.extend([{"type": "text", "text": "Camera " + label},
                           {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                       "data": b64encode(png).decode("ascii")}}])
        blocks.append({"type": "text", "text": prompt})
        msg = client.messages.create(model=name, max_tokens=2048,
                                     messages=[{"role": "user", "content": blocks}])
        return "".join(block.text for block in msg.content if block.type == "text")
    return call


class Bedrock:
    """Amazon Bedrock with a bearer API key: Converse for Claude, Responses for OpenAI models.

    chat(messages, system) takes [{"role", "content": [str | (label, png_bytes), ...]}] and logs
    latency and token usage per call in self.log. Calling the object is the one-turn model interface.
    """

    def __init__(self, model_id, *, max_tokens=2048, effort="low", region=None, key=None, retries=3,
                 timeout=120, post=None, cache=False):
        self.model_id, self.max_tokens, self.effort, self.retries = model_id, max_tokens, effort, retries
        self.cache = cache  # Claude: mark the system prompt and the history before the newest message
        self.key = key or os.environ["AWS_BEARER_TOKEN_BEDROCK"]
        self.region = region or os.environ.get("AWS_REGION", "us-west-2")
        self.openai = ".openai." in model_id or model_id.startswith("openai.")
        self.timeout, self.log = timeout, []
        if post is None:
            import requests
            post = requests.post
        self.post = post

    def __call__(self, prompt, images):
        named = [part for label, png in images for part in ("Camera " + label, (label, png))]
        return self.chat([{"role": "user", "content": [*named, prompt]}])

    def _payload(self, messages, system):
        def png(data):
            return b64encode(data).decode("ascii")
        if self.openai:
            items = [{"role": m["role"], "content": [
                ({"type": "input_text" if m["role"] == "user" else "output_text", "text": part}
                 if isinstance(part, str) else
                 {"type": "input_image", "image_url": "data:image/png;base64," + png(part[1])})
                for part in m["content"]]} for m in messages]
            body = {"model": self.model_id, "input": items, "max_output_tokens": self.max_tokens,
                    "store": False, "reasoning": {"effort": self.effort}}
            if system:
                body["instructions"] = system
            return f"https://bedrock-runtime.{self.region}.amazonaws.com/openai/v1/responses", body
        items = [{"role": m["role"], "content": [
            {"text": part} if isinstance(part, str) else
            {"image": {"format": "png", "source": {"bytes": png(part[1])}}}
            for part in m["content"]]} for m in messages]
        if self.cache and len(items) > 1:  # everything before the newest message repeats next turn
            items[-2]["content"].append({"cachePoint": {"type": "default"}})
        body = {"messages": items, "inferenceConfig": {"maxTokens": self.max_tokens}}
        if self.effort and "anthropic" in self.model_id:  # Claude 5.5 always thinks adaptively; this caps it
            body["additionalModelRequestFields"] = {"output_config": {"effort": self.effort}}
        if system:
            body["system"] = [{"text": system}] + ([{"cachePoint": {"type": "default"}}] if self.cache else [])
        url = f"https://bedrock-runtime.{self.region}.amazonaws.com/model/{quote(self.model_id, safe='')}/converse"
        return url, body

    def chat(self, messages, system=None):
        url, body = self._payload(messages, system)
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        entry = {"start": time.time(), "retries": 0}
        for attempt in range(self.retries + 1):
            t0 = time.monotonic()
            try:
                r = self.post(url, headers=headers, data=json.dumps(body), timeout=self.timeout)
                if r.status_code in (429, 500, 502, 503, 504) and attempt < self.retries:
                    raise RuntimeError(f"HTTP {r.status_code}")
                data = r.json()
            except Exception as err:  # transport error or retryable status
                if attempt == self.retries:
                    entry.update(latency=time.monotonic() - t0, error=str(err)[:300])
                    self.log.append(entry)
                    raise
                entry["retries"] += 1
                time.sleep(2 ** attempt)
                continue
            entry["latency"] = time.monotonic() - t0
            break
        if not r.ok:
            msg = str(data.get("message") or data.get("error") or data)[:300].replace(self.key, "[key]")
            entry.update(error=f"HTTP {r.status_code}: {msg}")
            self.log.append(entry)
            raise RuntimeError(entry["error"])
        if self.openai:
            u = data.get("usage") or {}
            text = "".join(c.get("text", "") for item in data.get("output", [])
                           for c in item.get("content") or [] if c.get("type") == "output_text")
            entry.update(input=u.get("input_tokens", 0), output=u.get("output_tokens", 0),
                         cached=(u.get("input_tokens_details") or {}).get("cached_tokens", 0),
                         written=(u.get("input_tokens_details") or {}).get("cache_write_tokens", 0),
                         reasoning=(u.get("output_tokens_details") or {}).get("reasoning_tokens", 0),
                         stop=data.get("status"))
        else:
            u = data.get("usage") or {}
            text = "".join(c.get("text", "") for c in data.get("output", {}).get("message", {}).get("content", []))
            entry.update(input=u.get("inputTokens", 0) + u.get("cacheReadInputTokens", 0) + u.get("cacheWriteInputTokens", 0),
                         output=u.get("outputTokens", 0), cached=u.get("cacheReadInputTokens", 0),
                         written=u.get("cacheWriteInputTokens", 0),
                         reasoning=0, stop=data.get("stopReason"))
        entry["cost"] = cost(self.model_id, entry)
        entry["text"] = text[:4000]
        self.log.append(entry)
        return text


def cost(model_id, entry):
    """USD for one logged call, or None when the price is unknown."""
    price = next((p for name, p in PRICES.items() if name.replace(".", "-") in model_id.replace(".", "-")), None)
    if price is None:
        return None
    cached, written = entry.get("cached", 0), entry.get("written", 0)
    fresh = entry.get("input", 0) - cached - written
    write = 1.25 if "anthropic" in model_id else 1.  # Claude bills cache writes at 1.25x input; OpenAI at 1x
    return (fresh * price[0] + written * price[0] * write + cached * price[1] + entry.get("output", 0) * price[2]) / 1e6


def select(spec):
    provider, sep, name = spec.partition("/")
    if not sep or not name or provider not in ("openai", "anthropic", "bedrock"):
        raise ValueError("Choose openai/MODEL_ID, anthropic/MODEL_ID or bedrock/MODEL")
    if provider == "bedrock":
        return Bedrock(BEDROCK.get(name, name))
    return (openai_model if provider == "openai" else claude_model)(name)
