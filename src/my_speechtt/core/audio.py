from __future__ import annotations

import threading

import numpy as np
import sounddevice as sd


class AudioRecorder:
    """Captures mono float32 audio chunks from the default input device."""

    def __init__(self, sample_rate: int = 16000, channels: int = 1, blocksize: int = 1024):
        self.sample_rate = sample_rate
        self.channels = channels
        self.blocksize = blocksize

        self._stream: sd.InputStream | None = None
        self._chunks: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._level: float = 0.0
        self.recording = False

    def get_level(self) -> float:
        """Return latest normalized microphone RMS level in [0.0, 1.0]."""
        with self._lock:
            return self._level

    def _callback(self, indata, frames, time, status) -> None:
        rms = float(np.sqrt(np.mean(np.square(indata)))) if indata.size else 0.0
        # Gentle boost & soft curve so normal speech reads clearly
        level = min(1.0, (rms * 10.0) ** 0.75)
        with self._lock:
            self._chunks.append(indata.copy())
            self._level = level

    def start(self) -> None:
        if self.recording:
            return

        with self._lock:
            self._chunks.clear()
            self._level = 0.0
            self.recording = True

        try:
            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="float32",
                blocksize=self.blocksize,
                callback=self._callback,
            )
            self._stream.start()
        except Exception:
            self.recording = False
            self._stream = None
            raise

    def stop(self) -> tuple[np.ndarray | None, str | None]:
        """Stop capturing and return (audio, error_reason).

        When recording was too short or empty, audio is None and error_reason
        explains why.
        """
        if not self.recording:
            return None, None

        self.recording = False
        self.close()

        with self._lock:
            chunks = list(self._chunks)

        if not chunks:
            return None, "No audio captured. Try again."

        audio = np.concatenate(chunks, axis=0).flatten()
        if len(audio) < self.sample_rate // 2:  # under half a second
            return None, "Too short. Try again."

        return audio, None

    def close(self) -> None:
        with self._lock:
            self._level = 0.0
        if self._stream is not None:
            try:
                self._stream.stop()
            finally:
                self._stream.close()
                self._stream = None
