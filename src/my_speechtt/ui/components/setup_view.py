from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from my_speechtt.core import (
    ModelSpec,
    get_extra_tinyasr_models,
    get_primary_models,
    is_model_cached,
)
from my_speechtt.ui.animations import ThinProgressBar
from my_speechtt.ui.theme import ThemePalette


class _ModelChoiceCard(QFrame):
    clicked = Signal(str)

    def __init__(self, spec: ModelSpec, parent: QWidget | None = None):
        super().__init__(parent)
        self.spec = spec
        self._selected = False
        self.setObjectName("modelChoiceCard")
        self.setProperty("selected", "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        text_col = QVBoxLayout()
        text_col.setSpacing(3)

        top = QHBoxLayout()
        top.setSpacing(8)
        name_lbl = QLabel(spec.display_name)
        name_lbl.setObjectName("modelCardTitle")
        top.addWidget(name_lbl)

        if spec.recommended:
            rec_lbl = QLabel("Recommended")
            rec_lbl.setObjectName("tagAccent")
            top.addWidget(rec_lbl)

        self._cached_lbl = QLabel("Downloaded")
        self._cached_lbl.setObjectName("tagOk")
        self._cached_lbl.setVisible(is_model_cached(spec.id))
        top.addWidget(self._cached_lbl)
        top.addStretch()

        size_lbl = QLabel(spec.approx_size)
        size_lbl.setObjectName("monoText")
        top.addWidget(size_lbl)

        desc_lbl = QLabel(spec.description)
        desc_lbl.setObjectName("helperText")
        desc_lbl.setWordWrap(True)

        text_col.addLayout(top)
        text_col.addWidget(desc_lbl)
        layout.addLayout(text_col, stretch=1)

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def refresh_cached(self) -> None:
        self._cached_lbl.setVisible(is_model_cached(self.spec.id))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.spec.id)
        super().mousePressEvent(event)


class SetupView(QWidget):
    """First-run screen letting the user choose and download a local speech model."""

    model_selected_to_start = Signal(str)

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None):
        super().__init__(parent)
        self._palette = palette
        self._selected_id = "tinyasr:en-es-it-pt"
        self._cards: dict[str, _ModelChoiceCard] = {}
        self._loading = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 20, 0, 0)
        outer.setSpacing(14)

        heading = QLabel("Choose a speech model")
        heading.setObjectName("setupTitle")
        subtitle = QLabel(
            "All transcription stays 100% local on your computer. Pick a model to download once — you can switch or delete models anytime in Settings."
        )
        subtitle.setObjectName("helperText")
        subtitle.setWordWrap(True)
        outer.addWidget(heading)
        outer.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        self._list_layout = QVBoxLayout(content)
        self._list_layout.setContentsMargins(0, 4, 4, 6)
        self._list_layout.setSpacing(8)

        for spec in get_primary_models():
            card = _ModelChoiceCard(spec)
            card.clicked.connect(self.select_model)
            self._cards[spec.id] = card
            self._list_layout.addWidget(card)

        # Toggle for other TinyASR language packs
        self._more_btn = QPushButton("Show Indian TinyASR languages…")
        self._more_btn.setObjectName("ghostButton")
        self._more_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._more_btn.clicked.connect(self._toggle_more_languages)
        self._list_layout.addWidget(self._more_btn, alignment=Qt.AlignmentFlag.AlignLeft)

        self._more_container = QWidget()
        more_layout = QVBoxLayout(self._more_container)
        more_layout.setContentsMargins(0, 2, 0, 0)
        more_layout.setSpacing(8)
        for spec in get_extra_tinyasr_models():
            card = _ModelChoiceCard(spec)
            card.clicked.connect(self.select_model)
            self._cards[spec.id] = card
            more_layout.addWidget(card)
        self._more_container.setVisible(False)
        self._list_layout.addWidget(self._more_container)

        self._list_layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll, stretch=1)

        self.progress = ThinProgressBar(palette)
        outer.addWidget(self.progress)

        hairline = QFrame()
        hairline.setObjectName("hairline")
        outer.addWidget(hairline)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 4, 0, 2)
        self.status_label = QLabel("")
        self.status_label.setObjectName("helperText")
        self.status_label.setWordWrap(True)
        footer.addWidget(self.status_label, stretch=1)

        self.start_btn = QPushButton("Download && Start")
        self.start_btn.setObjectName("primaryButton")
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.clicked.connect(self._emit_start)
        footer.addWidget(self.start_btn)
        outer.addLayout(footer)

        self.select_model(self._selected_id)

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.progress.set_theme(palette)

    def refresh_cached_badges(self) -> None:
        for card in self._cards.values():
            card.refresh_cached()
        self._update_button_label()

    def _toggle_more_languages(self) -> None:
        expanding = not self._more_container.isVisible()
        self._more_container.setVisible(expanding)
        self._more_btn.setText(
            "Hide Indian TinyASR languages"
            if expanding
            else "Show Indian TinyASR languages…"
        )

    def select_model(self, model_id: str) -> None:
        if self._loading or model_id not in self._cards:
            return
        self._selected_id = model_id
        for cid, card in self._cards.items():
            card.set_selected(cid == model_id)
        self._update_button_label()

    def _update_button_label(self) -> None:
        if is_model_cached(self._selected_id):
            self.start_btn.setText("Start")
        else:
            self.start_btn.setText("Download && Start")

    def _emit_start(self) -> None:
        if self._loading:
            return
        self.model_selected_to_start.emit(self._selected_id)

    def set_loading(self, loading: bool, message: str) -> None:
        self._loading = loading
        self.start_btn.setEnabled(not loading)
        for card in self._cards.values():
            card.setEnabled(not loading)
        self._more_btn.setEnabled(not loading)
        self.status_label.setText(message)
        if loading:
            self.progress.start()
        else:
            self.progress.stop()
            self._update_button_label()
