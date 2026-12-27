from __future__ import annotations

import time

from faster_whisper import WhisperModel
from PySide6.QtCore import QThread, Signal

from .text_cleanup import apply_custom_dictionary


class ModelLoader(QThread):
    loaded = Signal(object, str)
    failed = Signal(str)

    def __init__(self, model_size: str):
        super().__init__()
        self.model_size = model_size

    def run(self) -> None:
        try:
            print(f"Loading Whisper model ({self.model_size})...", flush=True)
            model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
            self.loaded.emit(model, self.model_size)
        except Exception as error:
            self.failed.emit(str(error))


class TranscriptionWorker(QThread):
    result_ready = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        model,
        audio,
        hotwords: str = "",
        initial_prompt: str = "",
        replacements: dict[str, str] | None = None,
    ):
        super().__init__()
        self.model = model
        self.audio = audio
        self.hotwords = hotwords
        self.initial_prompt = initial_prompt
        self.replacements = dict(replacements or {})

    def run(self) -> None:
        try:
            start = time.perf_counter()
            hotwords = self.hotwords.strip() or None
            initial_prompt = self.initial_prompt.strip() or None
            segments, _ = self.model.transcribe(
                self.audio,
                language="en",
                beam_size=5,
                vad_filter=True,
                hotwords=hotwords,
                initial_prompt=initial_prompt,
            )
            text = " ".join(segment.text.strip() for segment in segments)
            elapsed = time.perf_counter() - start
            duration = len(self.audio) / 16000.0
            print(
                f"Transcribe: {elapsed:.2f}s (audio: {duration:.1f}s)",
                flush=True,
            )
            clean_text = apply_custom_dictionary(text, self.replacements)
            self.result_ready.emit(clean_text.strip())
        except Exception as error:
            self.failed.emit(str(error))
