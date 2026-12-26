"""OpenAI and every server that speaks Chat Completions: OpenRouter, vLLM, Ollama, LM Studio, ...
A self-hosted model needs only its address: OpenAICompat("qwen3-vl", base_url="http://localhost:8000/v1")."""
import os

from . import Http, b64


def to_openai(messages, system, image=lambda png: ("png", b64(png))):
    """Our messages as Chat Completions messages."""
    out = [{"role": "system", "content": system}] if system else []
    for m in messages:
        if m["role"] == "assistant":
            out.append({"role": "assistant", "content": "\n".join(p for p in m["content"] if isinstance(p, str))})
        else:
            out.append({"role": "user", "content": [
                {"type": "text", "text": p} if isinstance(p, str) else
                {"type": "image_url", "image_url": {"url": "data:image/%s;base64,%s" % image(p[1])}}
                for p in m["content"]]})
    return out


class OpenAICompat(Http):
    key_name, needs_key = "OPENAI_API_KEY", False

    def __init__(self, model, *, base_url=None, max_tokens=None, **options):
        super().__init__(model, max_tokens=max_tokens, **options)
        self.base = (base_url or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        if "api.openai.com" in self.base and not self.key:  # only OpenAI itself is known to need one; a server you host may not
            raise RuntimeError(f"set {self.key_name}, or pass key=...")
        if not max_tokens and "api.openai.com" not in self.base and "gpt" not in model:
            self.max_tokens = 4096  # a self-hosted model may have a small window; pass max_tokens for one that thinks at length

    def request(self, messages, system):
        # OpenAI's own models want max_completion_tokens wherever they are served; most other servers know max_tokens.
        limit = "max_completion_tokens" if "api.openai.com" in self.base or "gpt" in self.model else "max_tokens"
        body = {"model": self.model, "messages": to_openai(messages, system, self.image), limit: self.max_tokens}
        if self.effort:
            body["reasoning_effort"] = self.effort
        return self.base + "/chat/completions", {"Authorization": f"Bearer {self.key}"} if self.key else {}, body

    def parse(self, data):
        u, choice = data.get("usage") or {}, data["choices"][0]
        return choice["message"].get("content") or "", {
            "input": u.get("prompt_tokens", 0), "output": u.get("completion_tokens", 0),
            "cached": (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0, "written": 0,
            "reasoning": (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0) or 0,
            "stop": choice.get("finish_reason")}
