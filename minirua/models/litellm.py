"""Any provider LiteLLM supports. Optional: pip install litellm."""
import time

from .openai_compat import to_openai


class LiteLLM:
    def __init__(self, model, *, effort=None, max_tokens=16384, **options):
        self.model, self.effort, self.max_tokens, self.options = model, effort, max_tokens, options
        self.log, self.spent = [], 0.

    def chat(self, messages, system=None):
        import litellm
        t0 = time.monotonic()
        effort = {"reasoning_effort": self.effort} if self.effort else {}
        r = litellm.completion(model=self.model, messages=to_openai(messages, system), max_tokens=self.max_tokens,
                               **effort, **self.options)
        text = r.choices[0].message.content or ""
        try:
            cost = litellm.completion_cost(completion_response=r)
        except Exception:  # LiteLLM has no price for this model
            cost = None
        self.spent += cost or 0.
        self.log.append({"start": time.time(), "latency": time.monotonic() - t0, "input": r.usage.prompt_tokens,
                         "output": r.usage.completion_tokens, "cost": cost, "text": text[:4000]})
        return text
