import time
from types import SimpleNamespace

from deskpilot.act.override import Override

ESC = SimpleNamespace(name="esc")


def test_own_input_is_ignored():
    o = Override(resume_after_s=0.2)
    o.mine()
    o.on_move(0, 0)
    o.on_move(500, 500)
    o.on_click()
    o.on_key(ESC)
    o.on_key(ESC)
    assert not o.paused and not o.stopped.is_set()


def test_user_mouse_pauses_then_resumes():
    o = Override(own_window_s=0, resume_after_s=0.15, move_px=10)
    o.on_move(0, 0)
    o.on_move(3, 3)                    # jitter
    assert not o.paused
    o.on_move(40, 0)
    assert o.paused
    time.sleep(0.2)
    assert not o.paused


def test_double_escape_stops():
    o = Override(own_window_s=0)
    o.on_key(ESC)
    assert not o.stopped.is_set()
    o.on_key(ESC)
    assert o.stopped.is_set()
