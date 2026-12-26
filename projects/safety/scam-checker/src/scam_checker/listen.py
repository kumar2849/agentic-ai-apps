"""Speech to turns, on this computer: an audio file or the microphone, through faster-whisper.

Nobody labels who is speaking on a real call, so everything heard counts as the caller's words. Audio is never saved.
"""
from __future__ import annotations

from collections.abc import Iterator

from .transcript import CALLER, Turn

RATE = 16_000
BLOCK_S = 0.1
QUIET_S = 0.7           # this much silence ends a turn
MAX_TURN_S = 20.0


class SpeechError(RuntimeError):
    pass


def _whisper(size: str):
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise SpeechError('speech needs the voice extra: pip install -e ".[voice]"') from e
    return WhisperModel(size, device="auto", compute_type="default")


def from_file(path: str, size: str, language: str = "") -> Iterator[Turn]:
    segments, _ = _whisper(size).transcribe(path, language=language or None, vad_filter=True)
    for s in segments:
        if s.text.strip():
            yield Turn(CALLER, s.text.strip())


def split_on_silence(blocks: Iterator, threshold: float | None = None) -> Iterator:
    """Group short audio blocks into spoken turns. The first half second sets the room's noise level."""
    import numpy as np

    noise: list[float] = []
    turn: list = []
    quiet = 0.0
    for block in blocks:
        level = float(np.sqrt(np.mean(np.square(block))))
        if threshold is None:
            noise.append(level)
            if len(noise) >= int(0.5 / BLOCK_S):
                threshold = max(0.006, 3 * float(np.median(noise)))
            continue
        if level >= threshold:
            turn.append(block)
            quiet = 0.0
        elif turn:
            turn.append(block)
            quiet += BLOCK_S
        if turn and (quiet >= QUIET_S or len(turn) * BLOCK_S >= MAX_TURN_S):
            yield np.concatenate(turn)
            turn, quiet = [], 0.0
    if turn:
        yield np.concatenate(turn)


def from_microphone(size: str, language: str = "") -> Iterator[Turn]:
    """Put the call on speaker near the microphone. Ctrl+C stops."""
    import queue

    try:
        import sounddevice
    except (ImportError, OSError) as e:
        raise SpeechError('the microphone needs the voice extra: pip install -e ".[voice]"') from e
    model, heard = _whisper(size), queue.Queue()

    def blocks():
        while True:
            yield heard.get()

    with sounddevice.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=int(RATE * BLOCK_S),
                                 callback=lambda data, *_: heard.put(data[:, 0].copy())):
        for audio in split_on_silence(blocks()):
            segments, _ = model.transcribe(audio, language=language or None, vad_filter=True)
            text = " ".join(s.text.strip() for s in segments).strip()
            if text:
                yield Turn(CALLER, text)
