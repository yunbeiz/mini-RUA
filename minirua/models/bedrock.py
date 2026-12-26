"""Amazon Bedrock with a bearer API key: the Responses route for OpenAI models, Converse for Claude and for the
other models Bedrock hosts (Kimi, Qwen, ...), by short name below or by Bedrock's own model ID."""
import os
from urllib.parse import quote

from . import Http

NAMES = {"opus-5.5": "us.anthropic.claude-opus-5-5", "sonnet-5.5": "us.anthropic.claude-sonnet-5-5",
         "gpt-6.1-sol": "us.openai.gpt-6.1-sol", "gpt-6-astra": "us.openai.gpt-6-astra",
         "gpt-6.2-astra": "us.openai.gpt-6.2-astra", "opus-5.6": "us.anthropic.claude-opus-5-6",
         "fable-5.2": "us.anthropic.claude-fable-5-2", "grok-4.7": "us.xai.grok-4.7",
         "kimi-k2.5": "moonshotai.kimi-k2.5", "qwen3-vl": "qwen.qwen3-vl-235b-a22b"}


class Bedrock(Http):
    key_name = "AWS_BEARER_TOKEN_BEDROCK"

    def __init__(self, model, *, region=None, effort="low", **options):
        model = NAMES.get(model, model)
        super().__init__(model, effort=effort, **options)
        self.host = f"https://bedrock-runtime.{region or os.environ.get('AWS_REGION', 'us-west-2')}.amazonaws.com"
        self.openai = ".openai." in self.model or self.model.startswith("openai.")
        self.write = 1.0 if self.openai else 1.25  # Claude bills cache writes at 1.25x input

    def request(self, messages, system):
        headers = {"Authorization": f"Bearer {self.key}"}
        if self.openai:  # caches any repeated prefix by itself
            items = [{"role": m["role"], "content": [
                {"type": "input_text" if m["role"] == "user" else "output_text", "text": part}
                if isinstance(part, str) else {"type": "input_image", "image_url": "data:image/%s;base64,%s" % self.image(part[1])}
                for part in m["content"]]} for m in messages]
            body = {"model": self.model, "input": items, "max_output_tokens": self.max_tokens, "store": False}
            if self.effort:
                body["reasoning"] = {"effort": self.effort}
            if system:
                body["instructions"] = system
            return self.host + "/openai/v1/responses", headers, body
        def picture(png):
            kind, data = self.image(png)
            return {"image": {"format": kind, "source": {"bytes": data}}}
        items = [{"role": m["role"], "content": [{"text": part} if isinstance(part, str) else picture(part[1])
                                                 for part in m["content"]]} for m in messages]
        mark = [{"cachePoint": {"type": "default"}}] if self.cache and "anthropic" in self.model else []  # Claude only
        if len(items) > 1:  # a conversation that has grown will grow again: the whole request is the start of the
            items[-1]["content"] += mark  # next one, so its end is marked and each turn is written to the cache once
        body = {"messages": items, "inferenceConfig": {"maxTokens": self.max_tokens}}
        if self.effort and "anthropic" in self.model:  # Claude 5.5 thinks adaptively; this caps it
            body["additionalModelRequestFields"] = {"output_config": {"effort": self.effort}}
        if system:
            body["system"] = [{"text": system}] + mark
        return f"{self.host}/model/{quote(self.model, safe='')}/converse", headers, body

    def parse(self, data):
        u = data.get("usage") or {}
        if self.openai:
            text = "".join(c.get("text", "") for item in data.get("output", [])
                           for c in item.get("content") or [] if c.get("type") == "output_text")
            details = u.get("input_tokens_details") or {}
            return text, {"input": u.get("input_tokens", 0), "output": u.get("output_tokens", 0),
                          "cached": details.get("cached_tokens", 0), "written": details.get("cache_write_tokens", 0),
                          "reasoning": (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0),
                          "stop": data.get("status")}
        text = "".join(c.get("text", "") for c in data.get("output", {}).get("message", {}).get("content", []))
        cached, written = u.get("cacheReadInputTokens", 0), u.get("cacheWriteInputTokens", 0)
        return text, {"input": u.get("inputTokens", 0) + cached + written, "output": u.get("outputTokens", 0),
                      "cached": cached, "written": written, "reasoning": 0, "stop": data.get("stopReason")}
