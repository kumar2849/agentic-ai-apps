import io

from PIL import Image

from deskpilot.act.executor import DryRunExecutor, target_point
from deskpilot.commands import parse
from deskpilot.perception import ChangeGate, Perceiver
from deskpilot.perception.marks import draw_marks
from deskpilot.testing import FakeElements, FakeScreen, sample_elements


def test_change_gate_sees_change_and_ignores_stillness():
    screen, gate = FakeScreen(), ChangeGate()
    assert gate.changed(screen.grab())             # the first frame is always "new"
    assert not gate.changed(screen.grab())
    screen.bump()
    assert gate.changed(screen.grab())


def test_settle_returns_quickly_on_a_still_screen():
    waited = ChangeGate().settle(FakeScreen(), max_s=2.0, poll_s=0.01)
    assert waited < 0.5


def test_marks_png_is_downscaled_and_readable():
    png, size = draw_marks(Image.new("RGB", (1920, 1080), "white"), sample_elements(), max_width=1280)
    img = Image.open(io.BytesIO(png))
    assert img.size == size == (1280, 720)


def test_perceiver_reports_model_space_and_scale():
    obs = Perceiver(FakeScreen(), FakeElements(), vision=True, image_width=960).observe()
    assert (obs.width, obs.height) == (960, 540) and obs.scale == 2.0
    assert {"capture", "elements", "marks"} <= set(obs.timings_ms)
    text_only = Perceiver(FakeScreen(), FakeElements(), vision=False).observe()
    assert text_only.image_png is None and text_only.scale == 1.0 and text_only.width == 1920


def test_numbering_is_reading_order_and_keeps_focus_when_capped():
    from deskpilot.perception.elements import number
    from deskpilot.types import Element

    els = [Element(0, "Button", "b", 500, 10, 540, 30), Element(0, "Button", "a", 10, 12, 50, 30),
           Element(0, "Edit", "deep", 10, 900, 300, 930, focused=True)]
    out = number(els, limit=2)
    assert [(e.id, e.name) for e in out] == [(1, "a"), (2, "deep")]       # same row left to right; focus kept
    assert [e.name for e in number(els, limit=5)] == ["a", "b", "deep"]


def test_pixel_commands_scale_back_to_the_real_screen():
    obs = Perceiver(FakeScreen(), FakeElements(), vision=True, image_width=960).observe()
    assert target_point(parse("click_xy 100 50"), obs) == (200, 100)
    assert target_point(parse("click 4"), obs) == (1745, 1025)        # element centres are already real pixels
    assert "at 1745,1025" in DryRunExecutor().run(parse("click 4"), obs)
