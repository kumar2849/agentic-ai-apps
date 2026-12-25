"""Voice in: push-to-talk from the microphone, transcribed locally with faster-whisper (no audio leaves the machine).

Optional extra: pip install "deskpilot[voice]".
"""
from __future__ import annotations

import time


class VoiceUnavailable(RuntimeError):
    pass


class PushToTalk:
    def __init__(self, model_size: str = "base.en", device: str = "auto", compute_type: str = "int8",
                 samplerate: int = 16000) -> None:
        try:
            import sounddevice  # noqa: F401
            from faster_whisper import WhisperModel
        except ImportError as e:
            raise VoiceUnavailable('voice needs the extra: pip install "deskpilot[voice]"') from e
        self.samplerate = samplerate
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)
        self.last_timings: dict[str, float] = {}

    def record(self, prompt: str = "Press Enter, speak, then press Enter again."):
        import numpy as np
        import sounddevice as sd

        frames: list = []
        input(f"{prompt}  [Enter to start] ")
        with sd.InputStream(samplerate=self.samplerate, channels=1, dtype="float32",
                            callback=lambda data, n, t, status: frames.append(data.copy())):
            start = time.perf_counter()
            input("  recording... [Enter to stop] ")
            self.last_timings["speech_s"] = time.perf_counter() - start
        return np.concatenate(frames)[:, 0] if frames else np.zeros(0, dtype="float32")

    def transcribe(self, audio) -> str:
        if len(audio) < self.samplerate * 0.3:
            return ""
        start = time.perf_counter()
        segments, _info = self.model.transcribe(audio, language="en", beam_size=1, vad_filter=True)
        text = " ".join(s.text.strip() for s in segments).strip()
        self.last_timings["transcribe_ms"] = (time.perf_counter() - start) * 1000
        return text

    def listen(self, prompt: str = "Say the task.") -> str:
        return self.transcribe(self.record(prompt))
