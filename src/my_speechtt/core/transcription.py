from __future__ import annotations

import os
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from PySide6.QtCore import QThread, Signal

from .models import ModelSpec, get_model_spec, is_model_cached
from .text_cleanup import apply_custom_dictionary


def _write_temp_wav(audio: np.ndarray, sample_rate: int = 16000) -> Path:
    """Write mono float32 audio [-1, 1] to a temporary 16-bit PCM WAV file."""
    clipped = np.clip(audio, -1.0, 1.0)
    pcm16 = (clipped * 32767.0).astype("<i2")
    fd, tmp_name = tempfile.mkstemp(prefix="my-speechtt-", suffix=".wav")
    os.close(fd)
    path = Path(tmp_name)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm16.tobytes())
    return path


class ModelLoader(QThread):
    loaded = Signal(object, str)
    failed = Signal(str)

    def __init__(self, model_id: str, allow_download: bool = True):
        super().__init__()
        self.model_id = model_id
        self.allow_download = allow_download

    def run(self) -> None:
        spec = get_model_spec(self.model_id)
        if spec is None:
            self.failed.emit(f"Unknown model: {self.model_id}")
            return

        try:
            cached = is_model_cached(spec.id)
            print(f"Loading {spec.display_name} (cached={cached})...", flush=True)

            if spec.engine == "whisper":
                model = WhisperModel(
                    spec.source_id,
                    device="cpu",
                    compute_type="int8",
                    local_files_only=(cached or not self.allow_download),
                )
            elif spec.engine == "tinyasr":
                import tinyasr

                threads = max(1, min(4, os.cpu_count() or 2))
                model = tinyasr.Model(
                    spec.source_id,
                    offline=(cached or not self.allow_download),
                    threads=threads,
                )
            else:
                self.failed.emit(f"Unsupported engine: {spec.engine}")
                return

            self.loaded.emit(model, spec.id)
        except Exception as error:
            self.failed.emit(str(error))


class ModelDownloader(QThread):
    """Downloads a model into its verified local cache without loading it into memory."""

    finished_ok = Signal(str)
    failed = Signal(str, str)

    def __init__(self, model_id: str):
        super().__init__()
        self.model_id = model_id

    def run(self) -> None:
        spec = get_model_spec(self.model_id)
        if spec is None:
            self.failed.emit(self.model_id, f"Unknown model: {self.model_id}")
            return

        try:
            print(f"Downloading {spec.display_name}...", flush=True)
            if spec.engine == "whisper":
                from faster_whisper.utils import download_model

                download_model(spec.source_id)
            elif spec.engine == "tinyasr":
                from tinyasr import _models as _tinyasr_models

                _tinyasr_models._cached(spec.source_id, offline=False)
                _tinyasr_models._cached(_tinyasr_models.VAD, offline=False)
            else:
                raise ValueError(f"Unsupported engine: {spec.engine}")
            self.finished_ok.emit(spec.id)
        except Exception as error:
            self.failed.emit(spec.id, str(error))


class TranscriptionWorker(QThread):
    result_ready = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        model,
        audio: np.ndarray,
        model_spec: ModelSpec | None = None,
        sample_rate: int = 16000,
        hotwords: str = "",
        initial_prompt: str = "",
        replacements: dict[str, str] | None = None,
    ):
        super().__init__()
        self.model = model
        self.audio = audio
        self.model_spec = model_spec or get_model_spec("base.en")
        self.sample_rate = sample_rate
        self.hotwords = hotwords
        self.initial_prompt = initial_prompt
        self.replacements = dict(replacements or {})

    def run(self) -> None:
        temp_wav: Path | None = None
        spec = self.model_spec
        engine = spec.engine if spec is not None else "whisper"
        label = spec.display_name if spec is not None else "Whisper"

        try:
            start = time.perf_counter()

            if engine == "tinyasr":
                temp_wav = _write_temp_wav(self.audio, sample_rate=self.sample_rate)
                lang = spec.language_hint if spec is not None else None
                if lang and hasattr(self.model, "languages"):
                    allowed = {code.lower() for code in self.model.languages}
                    if lang.lower() not in allowed:
                        lang = None
                result = self.model.transcribe(temp_wav, language=lang)
                text = (result.text or "").strip()
            else:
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
            duration = len(self.audio) / float(self.sample_rate)
            print(
                f"Transcribe [{label}]: {elapsed:.2f}s (audio: {duration:.1f}s)",
                flush=True,
            )
            clean_text = apply_custom_dictionary(text, self.replacements)
            self.result_ready.emit(clean_text.strip())
        except Exception as error:
            self.failed.emit(str(error))
        finally:
            if temp_wav is not None:
                temp_wav.unlink(missing_ok=True)
