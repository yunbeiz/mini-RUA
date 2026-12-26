"""Claude through Anthropic's Messages API."""
from . import Http


class Anthropic(Http):
    key_name = "ANTHROPIC_API_KEY"
    write = 1.25  # cache writes cost 1.25x input

    def request(self, messages, system):
        def picture(png):
            kind, data = self.image(png)
            return {"type": "image", "source": {"type": "base64", "media_type": "image/" + kind, "data": data}}
        items = [{"role": m["role"], "content": [{"type": "text", "text": part} if isinstance(part, str) else picture(part[1])
                                                 for part in m["content"]]} for m in messages]
        mark = {"cache_control": {"type": "ephemeral"}} if self.cache else {}
        if len(items) > 1:  # the whole request is the start of the next one: mark its end (see bedrock.py)
            items[-1]["content"][-1].update(mark)
        body = {"model": self.model, "max_tokens": self.max_tokens, "messages": items}
        if system:
            body["system"] = [{"type": "text", "text": system, **mark}]
        if self.effort:
            body["output_config"] = {"effort": self.effort}
        return ("https://api.anthropic.com/v1/messages",
                {"x-api-key": self.key, "anthropic-version": "2023-06-01"}, body)

    def parse(self, data):
        u = data.get("usage") or {}
        cached, written = u.get("cache_read_input_tokens", 0) or 0, u.get("cache_creation_input_tokens", 0) or 0
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        return text, {"input": u.get("input_tokens", 0) + cached + written, "output": u.get("output_tokens", 0),
                      "cached": cached, "written": written, "reasoning": 0, "stop": data.get("stop_reason")}
