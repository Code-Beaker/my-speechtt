from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

# Empty string means no model has been selected/downloaded yet -> show first-run setup.
DEFAULT_MODEL_SIZE = ""
DEFAULT_SAMPLE_RATE = 16000
DEFAULT_CHANNELS = 1
DEFAULT_HOTWORDS = (
    "daylog, Kuttippuram, Antigravity IDE, TailwindCSS, OpenAI, Anthropic, "
    "ChatGPT, Claude, DeepSeek, GitHub, Kozhikode, Malappuram"
)
DEFAULT_INITIAL_PROMPT = ""
DEFAULT_REPLACEMENTS: dict[str, str] = {
    "day log": "daylog",
    "fast whisper": "faster-whisper",
    "anti gravity": "Antigravity",
    "tailwind css": "TailwindCSS",
    "chad GPT": "ChatGPT",
}
DEFAULT_THEME = "system"
DEFAULT_ACCENT = "terracotta"
DEFAULT_FONT_SCALE = "medium"
DEFAULT_FONT_FAMILY_MODE = "editorial"
DEFAULT_PILL_STYLE = "bars"

VALID_THEMES = ("light", "dark", "system")
VALID_ACCENTS = ("terracotta", "forest", "slate", "amber", "plum")
VALID_FONT_SCALES = ("small", "medium", "large")
VALID_FONT_FAMILY_MODES = ("editorial", "system")
VALID_PILL_STYLES = ("bars", "wave", "dots", "minimal")


def _default_config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "my-speechtt" / "config.json"


DEFAULT_CONFIG_PATH = _default_config_path()


@dataclass
class AppConfig:
    model_size: str = DEFAULT_MODEL_SIZE
    sample_rate: int = DEFAULT_SAMPLE_RATE
    channels: int = DEFAULT_CHANNELS
    hotwords: str = DEFAULT_HOTWORDS
    initial_prompt: str = DEFAULT_INITIAL_PROMPT
    replacements: dict[str, str] = field(
        default_factory=lambda: dict(DEFAULT_REPLACEMENTS)
    )
    theme: str = DEFAULT_THEME
    accent_color: str = DEFAULT_ACCENT
    font_scale: str = DEFAULT_FONT_SCALE
    font_family_mode: str = DEFAULT_FONT_FAMILY_MODE
    pill_style: str = DEFAULT_PILL_STYLE
    pending_model: str = ""

    def to_dict(self) -> dict:
        return {
            "model_size": self.model_size,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "hotwords": self.hotwords,
            "initial_prompt": self.initial_prompt,
            "replacements": dict(self.replacements),
            "theme": self.theme,
            "accent_color": self.accent_color,
            "font_scale": self.font_scale,
            "font_family_mode": self.font_family_mode,
            "pill_style": self.pill_style,
            "pending_model": self.pending_model,
        }

    @classmethod
    def from_dict(cls, data: dict) -> AppConfig:
        if not isinstance(data, dict):
            return cls()

        model_size = data.get("model_size", DEFAULT_MODEL_SIZE)
        if not isinstance(model_size, str):
            model_size = DEFAULT_MODEL_SIZE

        sample_rate = data.get("sample_rate", DEFAULT_SAMPLE_RATE)
        if not isinstance(sample_rate, int) or sample_rate <= 0:
            sample_rate = DEFAULT_SAMPLE_RATE

        channels = data.get("channels", DEFAULT_CHANNELS)
        if not isinstance(channels, int) or channels <= 0:
            channels = DEFAULT_CHANNELS

        hotwords = data.get("hotwords", DEFAULT_HOTWORDS)
        if not isinstance(hotwords, str):
            hotwords = DEFAULT_HOTWORDS

        initial_prompt = data.get("initial_prompt", DEFAULT_INITIAL_PROMPT)
        if not isinstance(initial_prompt, str):
            initial_prompt = DEFAULT_INITIAL_PROMPT

        raw_replacements = data.get("replacements", DEFAULT_REPLACEMENTS)
        if isinstance(raw_replacements, dict):
            replacements = {
                str(k): str(v) for k, v in raw_replacements.items() if str(k).strip()
            }
        else:
            replacements = dict(DEFAULT_REPLACEMENTS)

        theme = data.get("theme", DEFAULT_THEME)
        if theme not in VALID_THEMES:
            theme = DEFAULT_THEME

        accent_color = data.get("accent_color", DEFAULT_ACCENT)
        if accent_color not in VALID_ACCENTS:
            accent_color = DEFAULT_ACCENT

        font_scale = data.get("font_scale", DEFAULT_FONT_SCALE)
        if font_scale not in VALID_FONT_SCALES:
            font_scale = DEFAULT_FONT_SCALE

        font_family_mode = data.get("font_family_mode", DEFAULT_FONT_FAMILY_MODE)
        if font_family_mode not in VALID_FONT_FAMILY_MODES:
            font_family_mode = DEFAULT_FONT_FAMILY_MODE

        pill_style = data.get("pill_style", DEFAULT_PILL_STYLE)
        if pill_style not in VALID_PILL_STYLES:
            pill_style = DEFAULT_PILL_STYLE

        pending_model = data.get("pending_model", "")
        if not isinstance(pending_model, str):
            pending_model = ""

        return cls(
            model_size=model_size.strip(),
            sample_rate=sample_rate,
            channels=channels,
            hotwords=hotwords,
            initial_prompt=initial_prompt,
            replacements=replacements,
            theme=theme,
            accent_color=accent_color,
            font_scale=font_scale,
            font_family_mode=font_family_mode,
            pill_style=pill_style,
            pending_model=pending_model.strip(),
        )


def save_config(config: AppConfig, path: Path = DEFAULT_CONFIG_PATH) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(config.to_dict(), indent=2, ensure_ascii=False) + "\n"

    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".config-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            tmp_file.write(payload)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> AppConfig:
    path = Path(path)
    if not path.exists():
        config = AppConfig()
        try:
            save_config(config, path)
        except OSError as error:
            print(
                f"Warning: could not write default config to {path}: {error}",
                flush=True,
            )
        return config

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return AppConfig.from_dict(raw)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(
            f"Warning: failed to read config at {path} ({error}); using defaults.",
            flush=True,
        )
        return AppConfig()
