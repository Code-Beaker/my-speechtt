from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from my_speechtt.core import AppConfig, DEFAULT_CONFIG_PATH
from my_speechtt.core.config import AVAILABLE_MODELS
from my_speechtt.platform import DEFAULT_SOCKET_PATH
from my_speechtt.ui.history_store import DEFAULT_HISTORY_PATH


class SettingsView(QWidget):
    model_apply_requested = Signal(str)
    theme_changed = Signal(str)

    def __init__(self, config: AppConfig, parent: QWidget | None = None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 20, 0, 0)
        layout.setSpacing(18)

        # Model card
        model_card = QFrame()
        model_card.setObjectName("panelCard")
        model_layout = QVBoxLayout(model_card)
        model_layout.setContentsMargins(18, 16, 18, 16)
        model_layout.setSpacing(10)

        m_title = QLabel("Whisper model")
        m_title.setObjectName("sectionTitle")
        m_hint = QLabel(
            "All transcription runs locally on CPU (int8). Larger models improve accuracy but take longer to load."
        )
        m_hint.setObjectName("helperText")
        m_hint.setWordWrap(True)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.model_combo = QComboBox()
        for model_id, description in AVAILABLE_MODELS:
            self.model_combo.addItem(f"{model_id} — {description}", model_id)
        idx = self.model_combo.findData(config.model_size)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)
        row.addWidget(self.model_combo, stretch=1)

        self.apply_model_btn = QPushButton("Load model")
        self.apply_model_btn.setObjectName("secondaryButton")
        self.apply_model_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.apply_model_btn.clicked.connect(self._on_apply_model)
        row.addWidget(self.apply_model_btn)

        self.model_status = QLabel(f"Active model: {config.model_size}")
        self.model_status.setObjectName("helperText")

        model_layout.addWidget(m_title)
        model_layout.addWidget(m_hint)
        model_layout.addLayout(row)
        model_layout.addWidget(self.model_status)
        layout.addWidget(model_card)

        # Appearance card
        theme_card = QFrame()
        theme_card.setObjectName("panelCard")
        theme_layout = QVBoxLayout(theme_card)
        theme_layout.setContentsMargins(18, 16, 18, 16)
        theme_layout.setSpacing(10)

        t_title = QLabel("Appearance")
        t_title.setObjectName("sectionTitle")
        t_hint = QLabel("Choose light, dark, or follow your GNOME system preference.")
        t_hint.setObjectName("helperText")

        seg_row = QHBoxLayout()
        seg_row.setSpacing(8)
        self._theme_group = QButtonGroup(self)
        self._theme_group.setExclusive(True)
        self._theme_buttons: dict[str, QPushButton] = {}

        for value, label in (("light", "Light"), ("dark", "Dark"), ("system", "System")):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("segment", "true")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, v=value: self.theme_changed.emit(v))
            self._theme_group.addButton(btn)
            self._theme_buttons[value] = btn
            seg_row.addWidget(btn)
        seg_row.addStretch()

        theme_layout.addWidget(t_title)
        theme_layout.addWidget(t_hint)
        theme_layout.addLayout(seg_row)
        layout.addWidget(theme_card)

        # Environment card
        env_card = QFrame()
        env_card.setObjectName("panelCard")
        env_layout = QVBoxLayout(env_card)
        env_layout.setContentsMargins(18, 16, 18, 16)
        env_layout.setSpacing(10)

        e_title = QLabel("Environment")
        e_title.setObjectName("sectionTitle")
        env_layout.addWidget(e_title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(6)
        rows = [
            ("Shortcut socket", DEFAULT_SOCKET_PATH),
            ("Configuration", str(DEFAULT_CONFIG_PATH)),
            ("History", str(DEFAULT_HISTORY_PATH)),
            ("Auto-paste", "wl-copy + evdev UInput (Wayland)"),
        ]
        for i, (key, val) in enumerate(rows):
            k_lbl = QLabel(key)
            k_lbl.setObjectName("fieldLabel")
            v_lbl = QLabel(val)
            v_lbl.setObjectName("monoText")
            v_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(k_lbl, i, 0)
            grid.addWidget(v_lbl, i, 1)
        grid.setColumnStretch(1, 1)
        env_layout.addLayout(grid)
        layout.addWidget(env_card)

        layout.addStretch()
        self.set_theme_selection(config.theme)

    def _on_apply_model(self) -> None:
        model_id = self.model_combo.currentData()
        if model_id:
            self.model_apply_requested.emit(model_id)

    def set_model_loading(self, loading: bool, message: str) -> None:
        self.apply_model_btn.setEnabled(not loading)
        self.model_combo.setEnabled(not loading)
        self.model_status.setText(message)

    def set_model_selection(self, model_size: str) -> None:
        idx = self.model_combo.findData(model_size)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)

    def set_theme_selection(self, theme_mode: str) -> None:
        btn = self._theme_buttons.get(theme_mode) or self._theme_buttons["system"]
        btn.setChecked(True)
