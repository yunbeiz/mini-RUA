"""Model adapters. A model is anything with chat(messages, system) -> str, where a message is
{"role": "user" | "assistant", "content": [text | (name, png bytes), ...]}.

    select("bedrock/opus-5.5", effort="low")              AWS_BEARER_TOKEN_BEDROCK
    select("openai/gpt-6-astra")                          OPENAI_API_KEY
    select("openai/qwen3-vl@http://localhost:8000/v1")    any Chat Completions server: vLLM, Ollama, OpenRouter, ...
    select("anthropic/claude-opus-5-5")                   ANTHROPIC_API_KEY
    select("gemini/gemini-3-pro")                         GEMINI_API_KEY
    select("litellm/<a model name LiteLLM accepts>")      pip install litellm

The adapters here need only `requests`. Each keeps `log`, one entry per call with latency, tokens and
cost, and `spent`, the cost so far in USD, which the loop's budget reads.
"""
import json
import os
import re
import time
from base64 import b64encode
from functools import lru_cache

from ..agent import trim

# USD per million tokens: (input, cached input, output). List prices, checked 2026-12-20 and 2026-12-24.
# A cache write costs 1.25 times the input price for Claude and the input price for the others (Http.write).
PRICES = {"claude-opus-5-5": (4.0, 0.2, 20.0), "claude-opus-5-6": (4.0, 0.2, 20.0),
          "claude-sonnet-5-5": (2.0, 0.1, 10.0), "claude-sonnet-5-6": (2.0, 0.1, 10.0),
          "claude-haiku-5-5": (0.1, 0.01, 0.5),  # for a prompt up to 100K tokens; five times this above
          "claude-fable-5-2": (8.0, 0.2, 40.0),
          "gpt-6.1-sol": (2.0, 0.1, 10.0), "gpt-6.2-sol": (2.0, 0.1, 10.0), "gpt-6.1-terra": (1.0, 0.05, 5.0),
          "gpt-6-astra": (10.0, 1.0, 50.0), "gpt-6.2-astra": (8.0, 0.4, 40.0),
          # Kimi: Moonshot's own list, a cache hit at a sixth of the input price (Bedrock reports no cached tokens
          # for it, so nothing is discounted there). Grok: xAI's list is 2.0 / 0.5 / 6.0; this is the 10% dearer
          # US-region price. Qwen3-VL 235B, Gemma, Pixtral: no cached-input price found (Alibaba's context cache
          # covers qwen3-vl-plus and -flash). Grok's, Nova's and Pixtral's are from third-party listings of Bedrock's.
          "kimi-k2.5": (0.6, 0.1, 3.0), "grok-4.7": (2.2, 0.55, 6.6), "qwen3-vl-235b": (0.53, 0.53, 2.66),
          "gemma-3-27b": (0.23, 0.23, 0.38), "nova-pro": (0.8, 0.2, 3.2), "pixtral-large": (2.0, 2.0, 6.0)}


def b64(png):
    return b64encode(png).decode("ascii")


@lru_cache(maxsize=256)
def jpeg(png, quality):
    """The same picture as JPEG, a sixth of the bytes: for a provider that caps the size of a request."""
    from io import BytesIO
    from PIL import Image
    out = BytesIO()
    Image.open(BytesIO(png)).convert("RGB").save(out, "JPEG", quality=quality)
    return out.getvalue()


class TooLarge(RuntimeError):
    """The provider refused a request as more than it takes: bytes, images or tokens."""


class Http:
    """Shared by the adapters: one POST per call, retries, the log and the running cost.
    A subclass writes request(messages, system) -> (url, headers, body) and
    parse(data) -> (text, usage), with usage counting input (cached and written included), output,
    cached, written and reasoning tokens."""
    key_name = ""      # environment variable holding the key
    needs_key = True   # a local server may need none
    write = 1.0        # price of a cache write relative to fresh input
    room = 16384       # output tokens a reply may use. Hidden thinking counts, and a reply cut there comes back empty
    fits = None        # turns that may keep their images, set once the provider has refused a request as too large

    def __init__(self, model, *, key=None, effort=None, max_tokens=None, cache=True, price=None, extra=None,
                 retries=3, timeout=120, post=None, jpeg=90):
        self.model, self.effort, self.max_tokens, self.cache, self.jpeg = model, effort, max_tokens or self.room, cache, jpeg
        self.key = key or os.environ.get(self.key_name, "")
        if not self.key and self.needs_key:
            raise RuntimeError(f"set {self.key_name}, or pass key=...")
        self.price = price or next((p for name, p in PRICES.items()
                                    if name.replace(".", "-") in model.replace(".", "-")), None)
        self.extra, self.retries, self.timeout = extra or {}, retries, timeout
        self.log, self.spent = [], 0.
        if post is None:
            import requests
            post = requests.post
        self.post = post

    def image(self, png):
        """("png" or "jpeg", base64) for one camera image: as JPEG of quality jpeg (default 90, so that the images of
        many turns fit a provider's request limit), or as it came with jpeg=None."""
        return ("jpeg", b64(jpeg(png, self.jpeg))) if self.jpeg else ("png", b64(png))

    def chat(self, messages, system=None):
        """One reply. No caller needs to know a provider's limits. A reply cap above the model's own is lowered to the
        limit the refusal names (halved if it names none). A request refused as too large goes again with the images
        of fewer turns, at most two thirds as many as were refused. Later calls keep to both."""
        while True:
            sent = trim(messages, self.fits) if self.fits else messages
            try:
                return self.call(sent, system)
            except TooLarge as err:
                text = str(err).partition(": ")[2].replace(",", "")  # without "HTTP 400: "
                if re.search(r"max\w*[ _]?((completion|output|new)[ _])?tokens", text, re.I) and self.max_tokens > 1024:
                    named = [n for n in map(int, re.findall(r"\d+", text)) if 256 <= n < self.max_tokens]
                    self.max_tokens = max(named) if named else self.max_tokens // 2
                    continue
                seen = sum(m["role"] == "user" and any(isinstance(part, tuple) for part in m["content"]) for m in sent)
                if seen < 2:
                    raise
                self.fits = max(1, seen // 3)  # trim keeps fits to 2 * fits - 1 turns, so the cached prefix changes rarely

    def call(self, messages, system=None):
        url, headers, body = self.request(messages, system)
        body.update(self.extra)
        entry = {"start": time.time(), "retries": 0}
        for attempt in range(self.retries + 1):
            t0 = time.monotonic()
            try:
                r = self.post(url, headers={"Content-Type": "application/json", **headers},
                              data=json.dumps(body), timeout=self.timeout)
                if r.status_code in (429, 500, 502, 503, 504, 529) and attempt < self.retries:
                    raise RuntimeError(f"HTTP {r.status_code}")
                data = r.json()
            except Exception as err:  # transport error or a status worth retrying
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
            message = str(data.get("message") or data.get("error") or data)[:300]
            entry["error"] = f"HTTP {r.status_code}: " + (message.replace(self.key, "[key]") if self.key else message)
            self.log.append(entry)
            large = r.status_code in (400, 413) and re.search(
                "too large|too long|too many|exceed|maximum|max_tokens|context (length|window)", message, re.I)
            raise (TooLarge if large else RuntimeError)(entry["error"])
        text, usage = self.parse(data)
        entry.update(usage, cost=self.cost(usage), text=text[:4000])
        self.spent += entry["cost"] or 0.
        self.log.append(entry)
        return text

    def cost(self, usage):
        """USD for one call, or None when the model's price is unknown."""
        if self.price is None:
            return None
        cached, written = usage.get("cached", 0), usage.get("written", 0)
        fresh = usage.get("input", 0) - cached - written
        return (fresh * self.price[0] + written * self.price[0] * self.write + cached * self.price[1]
                + usage.get("output", 0) * self.price[2]) / 1e6


class Escalate:
    """Think harder only after trouble: the model's own effort normally, `high` for the call right
    after a command stalled or was rejected."""

    def __init__(self, model, high="high"):
        self.model, self.normal, self.high = model, model.effort, high

    def chat(self, messages, system=None):
        news = messages[-1]["content"][0].split("\nState:")[0]
        self.model.effort = self.high if "stalled:" in news or "rejected:" in news else self.normal
        return self.model.chat(messages, system)

    def __getattr__(self, name):  # log, spent and the rest are the model's
        return getattr(self.model, name)


def select(spec, **options):
    """"provider/model" or "provider/model@base_url" -> a model. Options go to the adapter."""
    provider, _, name = spec.partition("/")
    name, _, base = name.partition("@")
    if not name or provider not in ("bedrock", "openai", "anthropic", "gemini", "litellm"):
        raise ValueError("choose bedrock/MODEL, openai/MODEL[@BASE_URL], anthropic/MODEL, gemini/MODEL or litellm/MODEL")
    if base:
        options["base_url"] = base
    if provider == "bedrock":
        from .bedrock import Bedrock as adapter
    elif provider == "openai":
        from .openai_compat import OpenAICompat as adapter
    elif provider == "anthropic":
        from .anthropic import Anthropic as adapter
    elif provider == "gemini":
        from .gemini import Gemini as adapter
    else:
        from .litellm import LiteLLM as adapter
    return adapter(name, **options)
