from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

MAX_HISTORY_ENTRIES = 200


def _default_history_path() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "my-speechtt" / "history.json"


DEFAULT_HISTORY_PATH = _default_history_path()


@dataclass
class TranscriptEntry:
    text: str
    timestamp: str

    def to_dict(self) -> dict[str, str]:
        return {"text": self.text, "timestamp": self.timestamp}

    @classmethod
    def from_dict(cls, data: dict) -> TranscriptEntry | None:
        if not isinstance(data, dict):
            return None
        text = data.get("text")
        if not isinstance(text, str) or not text.strip():
            return None
        timestamp = data.get("timestamp")
        if not isinstance(timestamp, str) or not timestamp:
            timestamp = datetime.now().isoformat(timespec="seconds")
        return cls(text=text.strip(), timestamp=timestamp)


class HistoryStore:
    """Persists transcript entries locally as JSON."""

    def __init__(self, path: Path = DEFAULT_HISTORY_PATH):
        self.path = Path(path)
        self.entries: list[TranscriptEntry] = []

    def load(self) -> list[TranscriptEntry]:
        if not self.path.exists():
            self.entries = []
            return self.entries
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                parsed = [
                    entry
                    for item in raw
                    if (entry := TranscriptEntry.from_dict(item)) is not None
                ]
                self.entries = parsed[:MAX_HISTORY_ENTRIES]
            else:
                self.entries = []
        except (OSError, json.JSONDecodeError, ValueError) as error:
            print(
                f"Warning: failed to read history at {self.path} ({error}); starting empty.",
                flush=True,
            )
            self.entries = []
        return self.entries

    def add(self, text: str) -> TranscriptEntry:
        entry = TranscriptEntry(
            text=text.strip(),
            timestamp=datetime.now().isoformat(timespec="seconds"),
        )
        self.entries.insert(0, entry)
        if len(self.entries) > MAX_HISTORY_ENTRIES:
            self.entries = self.entries[:MAX_HISTORY_ENTRIES]
        self.save()
        return entry

    def clear(self) -> None:
        self.entries.clear()
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = (
            json.dumps(
                [entry.to_dict() for entry in self.entries],
                indent=2,
                ensure_ascii=False,
            )
            + "\n"
        )
        fd, tmp_name = tempfile.mkstemp(
            dir=self.path.parent, prefix=".history-", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
            os.replace(tmp_name, self.path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
