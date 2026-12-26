import json
from types import SimpleNamespace

import pytest

from minirua.models import Escalate, TooLarge, select

CHAT = [{"role": "user", "content": ["Task: x", "Camera front:", ("front", b"abc")]},
        {"role": "assistant", "content": ['{"move": {"x": 0}}']},
        {"role": "user", "content": ["Result: done"]}]


def fake(body, status=200, sent=None):
    def post(url, headers, data, timeout):
        if sent is not None:
            sent.append((url, headers, json.loads(data)))
        return SimpleNamespace(status_code=status, ok=status < 400, json=lambda: body)
    return post


def test_bedrock_claude_route_cache_points_and_cost():
    sent = []
    body = {"output": {"message": {"content": [{"text": "opus"}]}}, "stopReason": "end_turn",
            "usage": {"inputTokens": 100, "outputTokens": 100, "cacheReadInputTokens": 600, "cacheWriteInputTokens": 300}}
    model = select("bedrock/opus-5.5", key="secret", effort="xhigh", jpeg=None, post=fake(body, sent=sent))
    assert model.chat(CHAT, "be brief") == "opus"
    url, headers, req = sent[0]
    assert url.endswith("/model/us.anthropic.claude-opus-5-5/converse") and headers["Authorization"] == "Bearer secret"
    assert req["messages"][0]["content"][2] == {"image": {"format": "png", "source": {"bytes": "YWJj"}}}
    assert req["messages"][2]["content"] == [{"text": "Result: done"}, {"cachePoint": {"type": "default"}}]  # the end of the request:
    assert "cachePoint" not in json.dumps(req["messages"][:2])  # the newest turn is written to the cache now, not fresh now and written next call
    assert req["system"] == [{"text": "be brief"}, {"cachePoint": {"type": "default"}}]
    assert len(CHAT[2]["content"]) == 1 and len(CHAT[1]["content"]) == 1  # caller's history untouched
    assert req["additionalModelRequestFields"] == {"output_config": {"effort": "xhigh"}}
    entry = model.log[0]
    assert (entry["input"], entry["cached"], entry["written"]) == (1000, 600, 300)
    assert entry["cost"] == pytest.approx((100 * 4 + 300 * 4 * 1.25 + 600 * .2 + 100 * 20) / 1e6)
    assert model.spent == pytest.approx(entry["cost"])
    model.chat(CHAT[:1], "be brief")  # one message alone (the goal step, the finish check) is not marked: nothing follows it
    assert "cachePoint" not in json.dumps(sent[1][2]["messages"])


def test_bedrock_hosts_other_models_on_the_same_route_without_cache_points():
    sent = []
    body = {"output": {"message": {"content": [{"reasoningContent": {}}, {"text": "kimi"}]}}, "stopReason": "end_turn",
            "usage": {"inputTokens": 1000, "outputTokens": 100}}
    from io import BytesIO
    from PIL import Image
    png = BytesIO()
    Image.new("RGB", (64, 64), (200, 30, 30)).save(png, "PNG")
    chat = [{"role": "user", "content": ["look", ("front", png.getvalue())]}, *CHAT[1:]]
    model = select("bedrock/kimi-k2.5", key="secret", effort="low", post=fake(body, sent=sent))
    assert model.chat(chat, "be brief") == "kimi"
    url, _, req = sent[0]
    assert url.endswith("/model/moonshotai.kimi-k2.5/converse")
    picture = req["messages"][0]["content"][1]["image"]  # images go as JPEG by default: many turns of them fit a request
    assert picture["format"] == "jpeg" and picture["source"]["bytes"].startswith("/9j/")
    assert "cachePoint" not in json.dumps(req) and "additionalModelRequestFields" not in req  # both are Claude's
    assert model.log[0]["cost"] == pytest.approx((1000 * .6 + 100 * 3) / 1e6)
    other = select("bedrock/us.writer.palmyra-x5-v1:0", key="secret", jpeg=None, post=fake(body, sent=sent))  # any Bedrock model ID
    assert other.chat(CHAT) == "kimi" and sent[1][0].endswith("/model/us.writer.palmyra-x5-v1%3A0/converse")
    assert sent[1][2]["messages"][0]["content"][2]["image"]["format"] == "png"  # as it came when jpeg is switched off
    assert other.log[0]["cost"] is None  # a price nobody has entered is not guessed


def test_bedrock_openai_route():
    sent = []
    body = {"output": [{"content": [{"type": "output_text", "text": "gpt"}]}], "status": "completed",
            "usage": {"input_tokens": 1000, "output_tokens": 50, "output_tokens_details": {"reasoning_tokens": 20},
                      "input_tokens_details": {"cached_tokens": 400, "cache_write_tokens": 100}}}
    model = select("bedrock/gpt-6.1-sol", key="secret", jpeg=None, post=fake(body, sent=sent))
    assert model.chat(CHAT, "be brief") == "gpt"
    url, _, req = sent[0]
    assert url.endswith("/openai/v1/responses")
    assert (req["instructions"], req["reasoning"], req["store"]) == ("be brief", {"effort": "low"}, False)
    assert req["input"][0]["content"][2] == {"type": "input_image", "image_url": "data:image/png;base64,YWJj"}
    assert req["input"][1]["content"][0]["type"] == "output_text"
    assert model.log[0]["cost"] == pytest.approx((500 * 2 + 100 * 2 + 400 * .1 + 50 * 10) / 1e6)  # writes at 1x


def test_errors_never_show_the_key_and_are_logged():
    model = select("bedrock/gpt-6.1-sol", key="secret", retries=0, jpeg=None, post=fake({"message": "bad secret"}, status=403))
    with pytest.raises(RuntimeError) as err:
        model.chat(CHAT)
    assert "secret" not in str(err.value) and "error" in model.log[0] and model.spent == 0
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        select("anthropic/claude-opus-5-5")
    with pytest.raises(ValueError):
        select("nobody/model")


def test_openai_compatible_servers(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)  # the test is about a server that needs none
    sent = []
    body = {"choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 90, "completion_tokens": 7, "prompt_tokens_details": {"cached_tokens": 50}}}
    local = select("openai/qwen3-vl@http://localhost:8000/v1", jpeg=None, post=fake(body, sent=sent))  # no key needed
    assert local.chat(CHAT, "sys") == "hi"
    url, headers, req = sent[0]
    assert url == "http://localhost:8000/v1/chat/completions" and "Authorization" not in headers
    assert req["messages"][0] == {"role": "system", "content": "sys"} and req["max_tokens"] == 4096
    assert req["messages"][1]["content"][2] == {"type": "image_url", "image_url": {"url": "data:image/png;base64,YWJj"}}
    assert req["messages"][2] == {"role": "assistant", "content": '{"move": {"x": 0}}'}
    assert local.log[0]["cached"] == 50 and local.log[0]["cost"] is None  # unknown price
    cloud = select("openai/gpt-6-astra", key="k", effort="low", jpeg=None, post=fake(body, sent=sent))
    cloud.chat(CHAT)
    url, headers, req = sent[1]
    assert url == "https://api.openai.com/v1/chat/completions" and headers["Authorization"] == "Bearer k"
    assert (req["max_completion_tokens"], req["reasoning_effort"]) == (16384, "low") and "max_tokens" not in req
    assert cloud.log[0]["cost"] == pytest.approx((40 * 10 + 50 * 1 + 7 * 50) / 1e6)
    with pytest.raises(RuntimeError, match="set OPENAI_API_KEY"):  # OpenAI itself without a key: said at once, not as its HTTP 401
        select("openai/gpt-6-astra", post=fake(body))


def test_openai_models_take_max_completion_tokens_on_any_host():
    sent = []
    body = {"choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}], "usage": {}}
    select("openai/us.openai.gpt-6-astra@https://example.com/openai/v1", key="k", jpeg=None, post=fake(body, sent=sent)).chat(CHAT)
    select("openai/moonshotai.kimi-k2.5@https://example.com/openai/v1", key="k", jpeg=None, post=fake(body, sent=sent)).chat(CHAT)
    assert "max_completion_tokens" in sent[0][2] and "max_tokens" not in sent[0][2]
    assert "max_tokens" in sent[1][2] and sent[1][0] == "https://example.com/openai/v1/chat/completions"


def test_anthropic_and_gemini_requests():
    sent = []
    body = {"content": [{"type": "thinking", "thinking": "..."}, {"type": "text", "text": "claude"}], "stop_reason": "end_turn",
            "usage": {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 80, "cache_creation_input_tokens": 10}}
    model = select("anthropic/claude-opus-5-5", key="k", effort="medium", jpeg=None, post=fake(body, sent=sent))
    assert model.chat(CHAT, "sys") == "claude"
    url, headers, req = sent[0]
    assert url == "https://api.anthropic.com/v1/messages" and headers["x-api-key"] == "k"
    assert req["output_config"] == {"effort": "medium"} and req["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert req["messages"][0]["content"][2]["source"] == {"type": "base64", "media_type": "image/png", "data": "YWJj"}
    assert req["messages"][2]["content"][-1]["cache_control"] == {"type": "ephemeral"} and "cache_control" not in req["messages"][1]["content"][-1]
    assert model.log[0]["input"] == 100
    body = {"candidates": [{"content": {"parts": [{"text": "plan", "thought": True}, {"text": "gemini"}]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 5, "thoughtsTokenCount": 20}}
    model = select("gemini/gemini-3-pro", key="k", effort="low", jpeg=None, post=fake(body, sent=sent))
    assert model.chat(CHAT, "sys") == "gemini"
    url, headers, req = sent[1]
    assert url.endswith("/v1beta/models/gemini-3-pro:generateContent") and headers["x-goog-api-key"] == "k" and "k" not in url[8:].split("/", 1)[1]
    assert [c["role"] for c in req["contents"]] == ["user", "model", "user"]
    assert req["contents"][0]["parts"][2] == {"inline_data": {"mime_type": "image/png", "data": "YWJj"}}
    assert req["systemInstruction"] == {"parts": [{"text": "sys"}]}
    assert req["generationConfig"] == {"maxOutputTokens": 16384, "thinkingConfig": {"thinkingLevel": "low"}}
    assert (model.log[0]["output"], model.log[0]["reasoning"]) == (25, 20)


def test_escalate_only_after_trouble():
    efforts = []
    inner = SimpleNamespace(effort="low", log=[], spent=1.5, chat=lambda m, s: efforts.append(inner.effort) or "ok")
    model = Escalate(inner, "high")
    for news in ("Task: x\nState: {}", "Result: done; stalled: z is 0.5, not 0.4\nState: {}", "Result: done\nState: {}",
                 "Result: rejected: no\nState: {\"note\": \"stalled: no\"}"):
        model.chat([{"role": "user", "content": [news]}], "s")
    assert efforts == ["low", "high", "low", "high"] and model.spent == 1.5


def test_a_reply_has_room_for_thinking_unless_the_server_may_be_small():
    """Hidden thinking counts toward the output cap, and a reply cut at the cap comes back empty: a low cap loses turns."""
    sent = []
    body = {"output": {"message": {"content": [{"text": "ok"}]}}, "stopReason": "end_turn", "usage": {"inputTokens": 5, "outputTokens": 1}}
    select("bedrock/opus-5.6", key="k", jpeg=None, post=fake(body, sent=sent)).chat(CHAT)
    assert sent[0][2]["inferenceConfig"]["maxTokens"] == 16384
    select("bedrock/opus-5.6", key="k", max_tokens=2000, jpeg=None, post=fake(body, sent=sent)).chat(CHAT)
    assert sent[1][2]["inferenceConfig"]["maxTokens"] == 2000
    chat = {"choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}], "usage": {}}
    select("openai/qwen3-vl@http://localhost:8000/v1", jpeg=None, post=fake(chat, sent=sent)).chat(CHAT)   # a small window is possible
    select("openai/qwen3-vl@http://localhost:8000/v1", max_tokens=9000, jpeg=None, post=fake(chat, sent=sent)).chat(CHAT)
    assert sent[2][2]["max_tokens"] == 4096 and sent[3][2]["max_tokens"] == 9000


def test_a_request_refused_as_too_large_goes_again_with_the_images_of_fewer_turns():
    body = {"output": [{"content": [{"type": "output_text", "text": "hi"}]}], "status": "completed", "usage": {"input_tokens": 9, "output_tokens": 1}}
    refusal = {"error": {"message": "The inference request is too large. Reduce the input or conversation history.", "code": "request_too_large"}}
    sent = []

    def post(url, headers, data, timeout):  # a provider that takes 12 images and no more
        sent.append(data.count("input_image"))
        return SimpleNamespace(status_code=200 if sent[-1] <= 12 else 400, ok=sent[-1] <= 12, json=lambda: body if sent[-1] <= 12 else refusal)

    def turns(n):
        return [m for i in range(n) for m in ({"role": "user", "content": [f"Result {i}", "Camera front:", ("front", b"abc")]},
                                              {"role": "assistant", "content": ["{}"]})][:-1]
    model = select("bedrock/gpt-6-astra", key="k", retries=0, jpeg=None, post=post)
    history = turns(20)
    assert model.chat(history) == "hi" and sent == [20, 8] and model.fits == 6  # a third: trim then keeps 6 to 11 turns
    assert "error" in model.log[0] and "error" not in model.log[1] and sum(len(m["content"]) == 3 for m in history) == 20  # the caller's history is whole
    assert model.chat(turns(23)) == "hi" and sent[2:] == [11]  # later calls keep to it, with no second refusal
    assert model.chat(turns(24)) == "hi" and sent[3:] == [6]  # and drop six turns at a time, as the loop drops its own
    with pytest.raises(TooLarge):  # nothing left to drop: one turn of images, or text alone
        select("bedrock/gpt-6-astra", key="k", retries=0, jpeg=None, post=fake(refusal, status=400)).chat(CHAT)
    with pytest.raises(RuntimeError) as err:  # any other refusal stays what it was
        select("bedrock/gpt-6-astra", key="k", retries=0, jpeg=None, post=fake({"message": "exceeded your quota"}, status=403)).chat(CHAT)
    assert not isinstance(err.value, TooLarge)


def test_a_reply_cap_above_the_models_own_is_lowered_to_the_limit_the_refusal_names():
    body = {"output": {"message": {"content": [{"text": "ok"}]}}, "stopReason": "end_turn", "usage": {"inputTokens": 1, "outputTokens": 1}}
    sent = []

    def provider(limit, refusal):
        def post(url, headers, data, timeout):
            sent.append(json.loads(data)["inferenceConfig"]["maxTokens"])
            return SimpleNamespace(status_code=200 if sent[-1] <= limit else 400, ok=sent[-1] <= limit, json=lambda: body if sent[-1] <= limit else {"message": refusal})
        return post
    nova = select("bedrock/us.amazon.nova-pro-v1:0", key="secret", retries=0, jpeg=None, post=provider(
        10000, "The maximum tokens you requested exceeds the model limit of 10000. Try again with a maximum tokens value that is lower than 10000."))
    assert nova.chat(CHAT) == "ok" and sent == [16384, 10000] and nova.max_tokens == 10000 and nova.fits is None  # the images were not touched
    assert nova.chat(CHAT) == "ok" and sent[2:] == [10000]
    del sent[:]
    vague = select("bedrock/us.amazon.nova-pro-v1:0", key="secret", retries=0, jpeg=None, post=provider(5000, "max_tokens is too large for this model"))
    assert vague.chat(CHAT) == "ok" and sent == [16384, 8192, 4096]  # no limit named: halved until it fits
