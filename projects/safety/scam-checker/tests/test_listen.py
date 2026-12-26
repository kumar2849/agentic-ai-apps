import pytest

np = pytest.importorskip("numpy")
from scam_checker.listen import BLOCK_S, RATE, split_on_silence  # noqa: E402

N = int(RATE * BLOCK_S)


def blocks(*parts):
    rng = np.random.default_rng(0)
    for loud, count in parts:
        for _ in range(count):
            yield rng.normal(0, 0.2 if loud else 0.001, N).astype("float32")


def test_silence_splits_speech_into_turns():
    turns = list(split_on_silence(blocks((0, 5), (1, 10), (0, 10), (1, 5), (0, 3))))
    assert len(turns) == 2 and len(turns[0]) > len(turns[1]) > 0


def test_a_caller_who_never_pauses_is_still_heard():
    assert len(list(split_on_silence(blocks((0, 5), (1, 450))))) >= 2


def test_a_silent_room_makes_no_turns():
    assert list(split_on_silence(blocks((0, 50)))) == []
