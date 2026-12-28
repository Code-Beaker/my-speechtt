from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from my_speechtt.ui.animations import fade_in
from my_speechtt.ui.history_store import TranscriptEntry


def _format_timestamp(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str)
        today = datetime.now().date()
        if dt.date() == today:
            return dt.strftime("%H:%M")
        return dt.strftime("%b %d · %H:%M")
    except ValueError:
        return iso_str


class TranscriptCard(QFrame):
    copy_requested = Signal(str)

    def __init__(self, entry: TranscriptEntry, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("transcriptCard")
        self._text = entry.text

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(10)

        body = QLabel(entry.text)
        body.setObjectName("transcriptText")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(body)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        words = len(entry.text.split())
        word_label = "word" if words == 1 else "words"
        meta = QLabel(f"{_format_timestamp(entry.timestamp)}  ·  {words} {word_label}")
        meta.setObjectName("transcriptMeta")
        footer.addWidget(meta)
        footer.addStretch()

        self.copy_button = QPushButton("Copy")
        self.copy_button.setObjectName("copyButton")
        self.copy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_button.clicked.connect(self._handle_copy)
        footer.addWidget(self.copy_button)

        layout.addLayout(footer)

    def _handle_copy(self) -> None:
        self.copy_requested.emit(self._text)
        self.copy_button.setText("Copied")
        self.copy_button.setProperty("copied", "true")
        self.copy_button.style().unpolish(self.copy_button)
        self.copy_button.style().polish(self.copy_button)
        QTimer.singleShot(1400, self._reset_copy_label)

    def _reset_copy_label(self) -> None:
        self.copy_button.setText("Copy")
        self.copy_button.setProperty("copied", "false")
        self.copy_button.style().unpolish(self.copy_button)
        self.copy_button.style().polish(self.copy_button)


class DictatingView(QWidget):
    record_pressed = Signal()
    record_released = Signal()
    copy_requested = Signal(str)
    clear_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 20, 0, 0)
        root.setSpacing(18)

        # Control area
        control_box = QVBoxLayout()
        control_box.setSpacing(8)

        self.record_button = QPushButton("Hold to Speak")
        self.record_button.setObjectName("recordButton")
        self.record_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.record_button.setEnabled(False)
        self.record_button.setMinimumHeight(56)
        self.record_button.pressed.connect(self.record_pressed.emit)
        self.record_button.released.connect(self.record_released.emit)
        control_box.addWidget(self.record_button)

        self.hint_label = QLabel(
            "Hold to record or press your system shortcut · auto-pastes via clipboard"
        )
        self.hint_label.setObjectName("helperText")
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        control_box.addWidget(self.hint_label)

        root.addLayout(control_box)

        # History header
        header = QHBoxLayout()
        header.setContentsMargins(0, 6, 0, 0)
        title = QLabel("History")
        title.setObjectName("sectionTitle")
        header.addWidget(title)
        header.addStretch()

        self.clear_button = QPushButton("Clear")
        self.clear_button.setObjectName("ghostButton")
        self.clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_button.clicked.connect(self.clear_requested.emit)
        self.clear_button.setVisible(False)
        header.addWidget(self.clear_button)
        root.addLayout(header)

        # Scrollable transcript list
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 4, 8)
        self.list_layout.setSpacing(10)

        self.empty_label = QLabel("Spoken transcripts will appear here.")
        self.empty_label.setObjectName("emptyState")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.list_layout.addWidget(self.empty_label)
        self.list_layout.addStretch()

        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, stretch=1)

    def set_button_state(self, text: str, enabled: bool, recording: bool = False) -> None:
        self.record_button.setText(text)
        self.record_button.setEnabled(enabled)
        self.record_button.setProperty("recording", "true" if recording else "false")
        self.record_button.style().unpolish(self.record_button)
        self.record_button.style().polish(self.record_button)

    def set_entries(self, entries: list[TranscriptEntry]) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None and widget is not self.empty_label:
                widget.deleteLater()

        has_entries = len(entries) > 0
        self.clear_button.setVisible(has_entries)
        self.empty_label.setVisible(not has_entries)

        if not has_entries:
            self.list_layout.addWidget(self.empty_label)
        else:
            for entry in entries:
                card = TranscriptCard(entry)
                card.copy_requested.connect(self.copy_requested.emit)
                self.list_layout.addWidget(card)

        self.list_layout.addStretch()

    def prepend_entry(self, entry: TranscriptEntry) -> None:
        self.empty_label.setVisible(False)
        self.clear_button.setVisible(True)
        card = TranscriptCard(entry)
        card.copy_requested.connect(self.copy_requested.emit)
        self.list_layout.insertWidget(0, card)
        fade_in(card, duration=190)
