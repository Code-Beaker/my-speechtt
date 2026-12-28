from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

try:
    from tinyasr import _models as _tinyasr_models
except ImportError:  # pragma: no cover
    _tinyasr_models = None  # type: ignore[assignment]


@dataclass(frozen=True)
class ModelSpec:
    id: str
    engine: str  # "tinyasr" | "whisper"
    display_name: str
    short_name: str
    approx_size: str
    description: str
    source_id: str
    language_hint: str | None = "en"
    supports_hotwords: bool = False
    supports_prompt: bool = False
    recommended: bool = False
    is_primary: bool = True  # False for extra TinyASR language packs


# Focused catalog: English (primary) + Indian TinyASR language packs.
_INDIAN_TINYASR_PACKS: tuple[tuple[str, str, str, str | None], ...] = (
    ("hi-mr-ur", "TinyASR (Hindi / Marathi / Urdu)", "Hindi · Marathi · Urdu", None),
    ("ta-te-kn-ml", "TinyASR (South Indian)", "Tamil · Telugu · Kannada · Malayalam", None),
    (
        "gu-bn-pa-si-or-as",
        "TinyASR (Indic Pack)",
        "Gujarati · Bengali · Punjabi · Sinhala · Odia · Assamese",
        None,
    ),
)


def _tinyasr_size_label(source_id: str) -> str:
    if _tinyasr_models is None or source_id not in _tinyasr_models.ASSETS:
        return "~35 MB"
    size_bytes = _tinyasr_models.ASSETS[source_id]["size"]
    return f"~{size_bytes / (1024 * 1024):.0f} MB"


def _build_catalog() -> list[ModelSpec]:
    items: list[ModelSpec] = [
        ModelSpec(
            id="tinyasr:en-es-it-pt",
            engine="tinyasr",
            display_name="TinyASR (English)",
            short_name="TinyASR",
            approx_size=_tinyasr_size_label("en-es-it-pt"),
            description="Telegram's compact offline model · fastest startup & lowest CPU usage (also covers ES/IT/PT)",
            source_id="en-es-it-pt",
            language_hint="en",
            supports_hotwords=False,
            supports_prompt=False,
            recommended=True,
            is_primary=True,
        ),
        ModelSpec(
            id="tiny.en",
            engine="whisper",
            display_name="Whisper Tiny",
            short_name="Whisper Tiny",
            approx_size="~75 MB",
            description="Fastest OpenAI Whisper model · light on CPU",
            source_id="tiny.en",
            language_hint="en",
            supports_hotwords=True,
            supports_prompt=True,
            is_primary=True,
        ),
        ModelSpec(
            id="base.en",
            engine="whisper",
            display_name="Whisper Base",
            short_name="Whisper Base",
            approx_size="~145 MB",
            description="Balanced accuracy and speed · supports hotwords & context prompt",
            source_id="base.en",
            language_hint="en",
            supports_hotwords=True,
            supports_prompt=True,
            is_primary=True,
        ),
        ModelSpec(
            id="small.en",
            engine="whisper",
            display_name="Whisper Small",
            short_name="Whisper Small",
            approx_size="~465 MB",
            description="Higher accuracy · slower to load on weak CPUs",
            source_id="small.en",
            language_hint="en",
            supports_hotwords=True,
            supports_prompt=True,
            is_primary=True,
        ),
        ModelSpec(
            id="medium.en",
            engine="whisper",
            display_name="Whisper Medium",
            short_name="Whisper Medium",
            approx_size="~1.5 GB",
            description="Highest English accuracy · heavy memory & CPU usage",
            source_id="medium.en",
            language_hint="en",
            supports_hotwords=True,
            supports_prompt=True,
            is_primary=True,
        ),
    ]

    # Include only Indian TinyASR language packs to keep the list compact and focused.
    available_ids = (
        set(_tinyasr_models.MODEL_IDS) if _tinyasr_models is not None else None
    )
    for pack_id, display, langs, lang_hint in _INDIAN_TINYASR_PACKS:
        if available_ids is not None and pack_id not in available_ids:
            continue
        items.append(
            ModelSpec(
                id=f"tinyasr:{pack_id}",
                engine="tinyasr",
                display_name=display,
                short_name=display,
                approx_size=_tinyasr_size_label(pack_id),
                description=f"Offline TinyASR pack · {langs}",
                source_id=pack_id,
                language_hint=lang_hint,
                supports_hotwords=False,
                supports_prompt=False,
                is_primary=False,
            )
        )

    return items


MODEL_CATALOG: list[ModelSpec] = _build_catalog()
_MODELS_BY_ID: dict[str, ModelSpec] = {spec.id: spec for spec in MODEL_CATALOG}

SAFE_FALLBACK_ORDER: tuple[str, ...] = (
    "tinyasr:en-es-it-pt",
    "base.en",
    "tiny.en",
)


def get_primary_models() -> list[ModelSpec]:
    return [spec for spec in MODEL_CATALOG if spec.is_primary]


def get_extra_tinyasr_models() -> list[ModelSpec]:
    return [spec for spec in MODEL_CATALOG if not spec.is_primary]


def get_model_spec(model_id: str) -> ModelSpec | None:
    if not model_id:
        return None
    return _MODELS_BY_ID.get(model_id)


def _hf_hub_dir() -> Path:
    hf_home = os.environ.get("HF_HOME")
    base = Path(hf_home) if hf_home else Path.home() / ".cache" / "huggingface"
    return base / "hub"


def _whisper_cache_dir(source_id: str) -> Path:
    return _hf_hub_dir() / f"models--Systran--faster-whisper-{source_id}"


def _tinyasr_asset_path(source_id: str) -> Path | None:
    if _tinyasr_models is None or source_id not in _tinyasr_models.ASSETS:
        return None
    digest = _tinyasr_models.ASSETS[source_id]["sha256"]
    return _tinyasr_models.user_cache_path("tinyasr") / f"{digest}.gz"


def is_model_cached(model_id: str) -> bool:
    """Return True if the model files are already present locally (no network I/O)."""
    spec = get_model_spec(model_id)
    if spec is None:
        return False

    if spec.engine == "whisper":
        model_dir = _whisper_cache_dir(spec.source_id)
        snapshots = model_dir / "snapshots"
        if not snapshots.is_dir():
            return False
        return any(
            (snap / "model.bin").exists()
            for snap in snapshots.iterdir()
            if snap.is_dir()
        )

    if spec.engine == "tinyasr":
        if _tinyasr_models is None:
            return False
        path = _tinyasr_asset_path(spec.source_id)
        if path is None or not path.is_file():
            return False
        expected = _tinyasr_models.ASSETS[spec.source_id]["size"]
        if path.stat().st_size != expected:
            return False
        vad_path = _tinyasr_asset_path(_tinyasr_models.VAD)
        if vad_path is None or not vad_path.is_file():
            return False
        vad_expected = _tinyasr_models.ASSETS[_tinyasr_models.VAD]["size"]
        return vad_path.stat().st_size == vad_expected

    return False


def get_model_disk_size(model_id: str) -> str | None:
    """Return human-readable local cache size if downloaded, else None."""
    spec = get_model_spec(model_id)
    if spec is None or not is_model_cached(model_id):
        return None

    total = 0
    if spec.engine == "whisper":
        model_dir = _whisper_cache_dir(spec.source_id)
        seen_real: set[Path] = set()
        snapshots = model_dir / "snapshots"
        if snapshots.is_dir():
            for root, _, files in os.walk(snapshots):
                for name in files:
                    fp = Path(root) / name
                    try:
                        real = fp.resolve(strict=True)
                    except OSError:
                        continue
                    if real not in seen_real and real.is_file():
                        seen_real.add(real)
                        total += real.stat().st_size
    elif spec.engine == "tinyasr":
        path = _tinyasr_asset_path(spec.source_id)
        if path is not None and path.is_file():
            total += path.stat().st_size

    if total <= 0:
        return spec.approx_size
    if total >= 1024 * 1024 * 1024:
        return f"{total / (1024 ** 3):.2f} GB"
    return f"{total / (1024 * 1024):.0f} MB"


def delete_model_cache(model_id: str) -> tuple[bool, str]:
    """Remove a downloaded model's local cache files. Returns (ok, message)."""
    spec = get_model_spec(model_id)
    if spec is None:
        return False, "Unknown model."

    try:
        if spec.engine == "whisper":
            model_dir = _whisper_cache_dir(spec.source_id)
            if model_dir.exists():
                shutil.rmtree(model_dir)
                return True, f"Deleted {spec.display_name} from local cache."
            return False, f"{spec.display_name} is not downloaded."

        if spec.engine == "tinyasr":
            path = _tinyasr_asset_path(spec.source_id)
            if path is not None and path.exists():
                path.unlink()
                return True, f"Deleted {spec.display_name} from local cache."
            return False, f"{spec.display_name} is not downloaded."
    except OSError as error:
        return False, f"Could not delete {spec.display_name}: {error}"

    return False, "Unsupported model engine."


def pick_safe_fallback(failed_model: str) -> str | None:
    """Prefer an already-cached light model, then fall back through SAFE_FALLBACK_ORDER."""
    for candidate in SAFE_FALLBACK_ORDER:
        if candidate != failed_model and is_model_cached(candidate):
            return candidate
    for candidate in SAFE_FALLBACK_ORDER:
        if candidate != failed_model:
            return candidate
    return None
