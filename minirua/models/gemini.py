"""Gemini through Google's generateContent API."""
from . import Http


class Gemini(Http):
    key_name = "GEMINI_API_KEY"

    def request(self, messages, system):
        def picture(png):
            kind, data = self.image(png)
            return {"inline_data": {"mime_type": "image/" + kind, "data": data}}
        contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [
            {"text": part} if isinstance(part, str) else picture(part[1]) for part in m["content"]]} for m in messages]
        config = {"maxOutputTokens": self.max_tokens}
        if self.effort:
            config["thinkingConfig"] = {"thinkingLevel": self.effort}
        body = {"contents": contents, "generationConfig": config}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        return (f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                {"x-goog-api-key": self.key}, body)

    def parse(self, data):
        u, candidate = data.get("usageMetadata") or {}, (data.get("candidates") or [{}])[0]
        text = "".join(p.get("text", "") for p in (candidate.get("content") or {}).get("parts", []) if not p.get("thought"))
        thoughts = u.get("thoughtsTokenCount", 0) or 0
        return text, {"input": u.get("promptTokenCount", 0), "output": u.get("candidatesTokenCount", 0) + thoughts,
                      "cached": u.get("cachedContentTokenCount", 0) or 0, "written": 0, "reasoning": thoughts,
                      "stop": candidate.get("finishReason")}
