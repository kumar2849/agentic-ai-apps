"""--record keeps the working window's frames on the trace clock, and nothing outside that window."""
import json

from deskpilot.act.executor import DryRunExecutor
from deskpilot.agent import Agent
from deskpilot.brain.model import ScriptedModel
from deskpilot.perception import Perceiver
from deskpilot.record import Recorder
from deskpilot.telemetry import Trace
from deskpilot.testing import FakeElements, FakeScreen, sample_elements


def run(tmp_path, replies, rect=(100, 50, 900, 650)):
    screen = FakeScreen()
    trace = Trace()
    recorder = Recorder(tmp_path, trace.now_ms, screen.grab, rect_of=lambda hwnd: rect)
    agent = Agent(ScriptedModel(replies), Perceiver(screen, FakeElements(elements=sample_elements()), vision=False),
                  DryRunExecutor(), vision=False, post_action_s=0, settle_s=0.05, trace=trace, recorder=recorder)
    result = agent.run("t")
    recorder.close()
    rows = [json.loads(line) for line in (tmp_path / "frames.jsonl").read_text(encoding="utf-8").splitlines()]
    return result, rows, trace


def test_one_frame_per_look_and_per_action(tmp_path):
    result, rows, _ = run(tmp_path, ["click 1\nkey ctrl+s", 'done "ok"'])
    assert result.ok
    assert [r["kind"] for r in rows] == ["observe", "action", "action", "observe"]
    assert [r.get("command") for r in rows if r["kind"] == "action"] == ["click 1", "key ctrl+s"]
    assert all((tmp_path / r["frame"]).exists() for r in rows)


def test_only_the_working_window_is_saved(tmp_path):
    from PIL import Image

    _, rows, _ = run(tmp_path, ['done "ok"'])
    with Image.open(tmp_path / rows[0]["frame"]) as img:
        assert img.size == (800, 600)
    assert rows[0]["rect"] == [100, 50, 900, 650]


def test_element_boxes_are_relative_to_the_crop(tmp_path):
    _, rows, _ = run(tmp_path, ['done "ok"'])
    inside = next(e for e in sample_elements() if e.id == 6)
    saved = {e["id"]: e for e in rows[0]["elements"]}
    assert saved[6]["box"] == [inside.left - 100, inside.top - 50, inside.right - 100, inside.bottom - 50]
    assert 1 not in saved and 4 not in saved                    # outside the window: not recorded


def test_a_rect_off_the_screen_falls_back_to_the_screen(tmp_path):
    _, rows, _ = run(tmp_path, ['done "ok"'], rect=(5000, 5000, 6000, 6000))
    assert rows[0]["rect"] == [0, 0, 1920, 1080]


def test_frames_and_streamed_lines_share_the_trace_clock(tmp_path):
    _, rows, trace = run(tmp_path, ["click 1", 'done "ok"'])
    lines = [e for e in trace.events if e["kind"] == "line"]
    assert [e["text"] for e in lines] == ["click 1", 'done "ok"']
    action = next(r for r in rows if r["kind"] == "action")
    assert lines[0]["t_ms"] <= action["t_ms"]                  # the line arrived, then the click, then its frame


def test_each_action_logs_its_screen_change_score(tmp_path):
    _, _, trace = run(tmp_path, ["click 1\nkey ctrl+s", 'done "ok"'])
    scores = [e for e in trace.events if e["kind"] == "screen"]
    assert [e["command"] for e in scores] == ["click 1", "key ctrl+s"]
    assert all(e["changed"] is False and e["diff"] == 0.0 for e in scores)    # the fake screen did not change
