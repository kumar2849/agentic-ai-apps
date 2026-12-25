import json

import httpx
import pytest

from deskpilot.brain.model import ModelError, OpenAICompatible, ScriptedModel, ThinkFilter
from deskpilot.brain.prompt import build_messages
from deskpilot.testing import sample_elements
from deskpilot.types import Observation, StepResult


def sse(*deltas: str) -> bytes:
    rows = [f"data: {json.dumps({'choices': [{'delta': {'content': d}}]})}\n\n" for d in deltas]
    rows.append('data: {"choices": [{"delta": {"reasoning_content": "hidden"}}]}\n\n')
    return ("".join(rows) + "data: [DONE]\n\n").encode()


def test_streams_content_deltas_and_sends_an_openai_body():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, content=sse("click 1\n", "key ", "enter\n"))

    m = OpenAICompatible("http://x/v1/", "m1", api_key="k", transport=httpx.MockTransport(handler))
    assert "".join(m.stream([{"role": "user", "content": "hi"}])) == "click 1\nkey enter\n"
    assert seen["url"] == "http://x/v1/chat/completions" and seen["auth"] == "Bearer k"
    assert seen["body"]["stream"] is True and seen["body"]["model"] == "m1"
    assert "reasoning_effort" not in seen["body"]
    assert m.last_ttft_ms is not None
    fast = OpenAICompatible("http://x/v1", "m1", reasoning_effort="none", transport=httpx.MockTransport(handler))
    list(fast.stream([]))
    assert seen["body"]["reasoning_effort"] == "none"


def test_http_errors_become_model_errors():
    m = OpenAICompatible("http://x/v1", "m", transport=httpx.MockTransport(lambda r: httpx.Response(404, text="no")))
    with pytest.raises(ModelError, match="HTTP 404"):
        list(m.stream([]))


def test_connection_errors_become_model_errors():
    def boom(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(ModelError, match="ConnectError"):
        list(OpenAICompatible("http://x/v1", "m", transport=httpx.MockTransport(boom)).stream([]))


def test_think_filter_drops_reasoning_even_split_across_chunks():
    f = ThinkFilter()
    out = "".join(f.feed(c) for c in ["<thi", "nk>plan the click</th", "ink>click 3\n", "<think>x</think>done \"ok\""])
    assert out == 'click 3\ndone "ok"'


def test_think_filter_keeps_a_lone_angle_bracket():
    f = ThinkFilter()
    assert f.feed("type \"a<b\"") + f.feed("\n") == 'type "a<b"\n'


def test_scripted_model_replays_in_chunks():
    m = ScriptedModel(["click 1\nclick 2"], chunk=3)
    assert "".join(m.stream([])) == "click 1\nclick 2"
    assert "done" in "".join(m.stream([]))


def test_prompt_carries_task_history_screen_and_image():
    obs = Observation("Notepad", sample_elements(), 1280, 720, image_png=b"\x89PNG")
    hist = [StepResult("click 1", "allow", True, "clicked 30,52")]
    msgs = build_messages("save the note", obs, hist, vision=True, feedback="bad line")
    text = msgs[1]["content"][0]["text"]
    assert "save the note" in text and "click 1  ->  ok" in text and "[4] Button 'Save'" in text
    assert "bad line" in text and msgs[1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert isinstance(build_messages("t", obs, [], vision=False)[1]["content"], str)
