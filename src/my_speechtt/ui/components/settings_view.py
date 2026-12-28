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
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from my_speechtt.core import (
    AppConfig,
    DEFAULT_CONFIG_PATH,
    MODEL_CATALOG,
    ModelSpec,
    get_extra_tinyasr_models,
    get_model_disk_size,
    get_model_spec,
    get_primary_models,
    is_model_cached,
)
from my_speechtt.platform import DEFAULT_SOCKET_PATH
from my_speechtt.ui.animations import ThinProgressBar
from my_speechtt.ui.components.recording_pill import PILL_STYLES, PillPreviewWidget
from my_speechtt.ui.history_store import DEFAULT_HISTORY_PATH
from my_speechtt.ui.theme import ACCENT_PRESETS, ThemePalette


class SettingsView(QWidget):
    model_apply_requested = Signal(str)
    model_download_requested = Signal(str)
    model_delete_requested = Signal(str)
    theme_changed = Signal(str)
    accent_changed = Signal(str)
    font_scale_changed = Signal(str)
    font_family_changed = Signal(str)
    pill_style_changed = Signal(str)

    def __init__(
        self,
        config: AppConfig,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._active_model_id = config.model_size
        self._busy = False
        self._rows: dict[str, tuple[QLabel, QPushButton, QPushButton]] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 16, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 4, 12)
        layout.setSpacing(16)

        # Active model card
        model_card = QFrame()
        model_card.setObjectName("panelCard")
        model_layout = QVBoxLayout(model_card)
        model_layout.setContentsMargins(18, 16, 18, 16)
        model_layout.setSpacing(10)

        m_title = QLabel("Speech model")
        m_title.setObjectName("sectionTitle")
        self.model_hint = QLabel(
            "All transcription runs 100% locally on your computer."
        )
        self.model_hint.setObjectName("helperText")
        self.model_hint.setWordWrap(True)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.model_combo = QComboBox()
        for spec in MODEL_CATALOG:
            self.model_combo.addItem(self._combo_label(spec), spec.id)
        self.model_combo.currentIndexChanged.connect(self._update_combo_buttons)
        row.addWidget(self.model_combo, stretch=1)

        self.apply_model_btn = QPushButton("Load model")
        self.apply_model_btn.setObjectName("secondaryButton")
        self.apply_model_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.apply_model_btn.clicked.connect(self._on_apply_model)
        row.addWidget(self.apply_model_btn)

        self.progress = ThinProgressBar(palette)

        self.model_status = QLabel("No model loaded")
        self.model_status.setObjectName("helperText")
        self.model_status.setWordWrap(True)

        model_layout.addWidget(m_title)
        model_layout.addWidget(self.model_hint)
        model_layout.addLayout(row)
        model_layout.addWidget(self.progress)
        model_layout.addWidget(self.model_status)
        layout.addWidget(model_card)

        # Manage downloads card (download / delete models)
        manage_card = QFrame()
        manage_card.setObjectName("panelCard")
        manage_layout = QVBoxLayout(manage_card)
        manage_layout.setContentsMargins(18, 14, 18, 14)
        manage_layout.setSpacing(10)

        mgr_title = QLabel("Manage models")
        mgr_title.setObjectName("sectionTitle")
        mgr_hint = QLabel(
            "Download models for offline use or delete unused ones to free disk space."
        )
        mgr_hint.setObjectName("helperText")
        mgr_hint.setWordWrap(True)
        manage_layout.addWidget(mgr_title)
        manage_layout.addWidget(mgr_hint)

        self._primary_rows_box = QVBoxLayout()
        self._primary_rows_box.setSpacing(6)
        for spec in get_primary_models():
            self._primary_rows_box.addWidget(self._build_model_row(spec))
        manage_layout.addLayout(self._primary_rows_box)

        self._extra_toggle_btn = QPushButton("Indian TinyASR languages…")
        self._extra_toggle_btn.setObjectName("ghostButton")
        self._extra_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._extra_toggle_btn.clicked.connect(self._toggle_extra_rows)
        manage_layout.addWidget(
            self._extra_toggle_btn, alignment=Qt.AlignmentFlag.AlignLeft
        )

        self._extra_container = QWidget()
        extra_layout = QVBoxLayout(self._extra_container)
        extra_layout.setContentsMargins(0, 2, 0, 0)
        extra_layout.setSpacing(6)
        for spec in get_extra_tinyasr_models():
            extra_layout.addWidget(self._build_model_row(spec))
        self._extra_container.setVisible(False)
        manage_layout.addWidget(self._extra_container)

        layout.addWidget(manage_card)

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

        # Accent color swatches
        accent_label = QLabel("Accent color")
        accent_label.setObjectName("fieldLabel")
        accent_row = QHBoxLayout()
        accent_row.setSpacing(10)
        self._accent_group = QButtonGroup(self)
        self._accent_group.setExclusive(True)
        self._accent_buttons: dict[str, QPushButton] = {}
        self._accent_name_label = QLabel("")
        self._accent_name_label.setObjectName("helperText")

        for accent_id, (label, light_vals, dark_vals) in ACCENT_PRESETS.items():
            swatch = QPushButton("")
            swatch.setCheckable(True)
            swatch.setFixedSize(26, 26)
            swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            swatch.setToolTip(label)
            swatch.setAccessibleName(label)
            swatch.setProperty("accentSwatch", accent_id)
            swatch.clicked.connect(
                lambda checked=False, aid=accent_id: self.accent_changed.emit(aid)
            )
            self._accent_group.addButton(swatch)
            self._accent_buttons[accent_id] = swatch
            accent_row.addWidget(swatch)
        accent_row.addSpacing(4)
        accent_row.addWidget(self._accent_name_label)
        accent_row.addStretch()

        # Text size selector
        font_label = QLabel("Text size")
        font_label.setObjectName("fieldLabel")
        font_row = QHBoxLayout()
        font_row.setSpacing(8)
        self._font_group = QButtonGroup(self)
        self._font_group.setExclusive(True)
        self._font_buttons: dict[str, QPushButton] = {}

        for value, label in (("small", "Small"), ("medium", "Medium"), ("large", "Large")):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("segment", "true")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(
                lambda checked=False, v=value: self.font_scale_changed.emit(v)
            )
            self._font_group.addButton(btn)
            self._font_buttons[value] = btn
            font_row.addWidget(btn)
        font_row.addStretch()

        theme_layout.addSpacing(4)
        theme_layout.addWidget(accent_label)
        theme_layout.addLayout(accent_row)
        theme_layout.addSpacing(4)
        theme_layout.addWidget(font_label)
        theme_layout.addLayout(font_row)

        # Font style (Editorial vs System default)
        family_label = QLabel("Font style")
        family_label.setObjectName("fieldLabel")
        family_row = QHBoxLayout()
        family_row.setSpacing(8)
        self._family_group = QButtonGroup(self)
        self._family_group.setExclusive(True)
        self._family_buttons: dict[str, QPushButton] = {}
        for value, label in (("editorial", "Editorial"), ("system", "System default")):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("segment", "true")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(
                lambda checked=False, v=value: self.font_family_changed.emit(v)
            )
            self._family_group.addButton(btn)
            self._family_buttons[value] = btn
            family_row.addWidget(btn)
        family_row.addStretch()
        self._family_hint = QLabel("")
        self._family_hint.setObjectName("helperText")

        theme_layout.addSpacing(4)
        theme_layout.addWidget(family_label)
        theme_layout.addLayout(family_row)
        theme_layout.addWidget(self._family_hint)

        # Recording pill style
        pill_label = QLabel("Recording pill style")
        pill_label.setObjectName("fieldLabel")
        pill_row = QHBoxLayout()
        pill_row.setSpacing(8)
        self._pill_group = QButtonGroup(self)
        self._pill_group.setExclusive(True)
        self._pill_buttons: dict[str, QPushButton] = {}
        for value, label in PILL_STYLES:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("segment", "true")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(
                lambda checked=False, v=value: self.pill_style_changed.emit(v)
            )
            self._pill_group.addButton(btn)
            self._pill_buttons[value] = btn
            pill_row.addWidget(btn)
        pill_row.addStretch()

        self._pill_preview = PillPreviewWidget(palette, style=config.pill_style)

        theme_layout.addSpacing(4)
        theme_layout.addWidget(pill_label)
        theme_layout.addLayout(pill_row)
        theme_layout.addSpacing(2)
        theme_layout.addWidget(self._pill_preview, alignment=Qt.AlignmentFlag.AlignLeft)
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
        self._engine_val = QLabel("—")
        self._engine_val.setObjectName("monoText")
        env_rows: list[tuple[str, str | QLabel]] = [
            ("Active engine", self._engine_val),
            ("Shortcut socket", DEFAULT_SOCKET_PATH),
            ("Configuration", str(DEFAULT_CONFIG_PATH)),
            ("History", str(DEFAULT_HISTORY_PATH)),
            ("Auto-paste", "wl-copy + evdev UInput (Wayland)"),
        ]
        for i, (key, val) in enumerate(env_rows):
            k_lbl = QLabel(key)
            k_lbl.setObjectName("fieldLabel")
            if isinstance(val, QLabel):
                v_lbl = val
            else:
                v_lbl = QLabel(val)
                v_lbl.setObjectName("monoText")
                v_lbl.setTextInteractionFlags(
                    Qt.TextInteractionFlag.TextSelectableByMouse
                )
            grid.addWidget(k_lbl, i, 0)
            grid.addWidget(v_lbl, i, 1)
        grid.setColumnStretch(1, 1)
        env_layout.addLayout(grid)
        layout.addWidget(env_card)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll, stretch=1)

        if config.model_size:
            self.set_model_selection(config.model_size)
        self.set_theme_selection(config.theme)
        self.set_accent_selection(config.accent_color, palette)
        self.set_font_scale_selection(config.font_scale)
        self.set_font_family_selection(config.font_family_mode)
        self.set_pill_style_selection(config.pill_style)
        self.refresh_model_states()

    def _combo_label(self, spec: ModelSpec) -> str:
        status = " · Downloaded" if is_model_cached(spec.id) else ""
        return f"{spec.display_name} ({spec.approx_size}){status}"

    def _build_model_row(self, spec: ModelSpec) -> QWidget:
        row_widget = QFrame()
        row_widget.setObjectName("modelManageRow")
        row = QHBoxLayout(row_widget)
        row.setContentsMargins(10, 7, 10, 7)
        row.setSpacing(10)

        name_col = QVBoxLayout()
        name_col.setSpacing(1)
        name_lbl = QLabel(spec.display_name)
        name_lbl.setObjectName("fieldLabel")
        meta_lbl = QLabel(spec.approx_size)
        meta_lbl.setObjectName("monoText")
        name_col.addWidget(name_lbl)
        name_col.addWidget(meta_lbl)
        row.addLayout(name_col, stretch=1)

        action_btn = QPushButton("Download")
        action_btn.setObjectName("secondaryButton")
        action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        action_btn.clicked.connect(
            lambda checked=False, mid=spec.id: self._on_row_action(mid)
        )
        row.addWidget(action_btn)

        delete_btn = QPushButton("Delete")
        delete_btn.setObjectName("ghostButton")
        delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        delete_btn.clicked.connect(
            lambda checked=False, mid=spec.id: self.model_delete_requested.emit(mid)
        )
        row.addWidget(delete_btn)

        self._rows[spec.id] = (meta_lbl, action_btn, delete_btn)
        return row_widget

    def _toggle_extra_rows(self) -> None:
        expanding = not self._extra_container.isVisible()
        self._extra_container.setVisible(expanding)
        self._extra_toggle_btn.setText(
            "Hide Indian TinyASR languages"
            if expanding
            else "Indian TinyASR languages…"
        )

    def _on_row_action(self, model_id: str) -> None:
        if self._busy:
            return
        if is_model_cached(model_id):
            self.model_apply_requested.emit(model_id)
        else:
            self.model_download_requested.emit(model_id)

    def _on_apply_model(self) -> None:
        model_id = self.model_combo.currentData()
        if model_id:
            self.model_apply_requested.emit(model_id)

    def _update_combo_buttons(self) -> None:
        model_id = self.model_combo.currentData()
        if not model_id:
            return
        cached = is_model_cached(model_id)
        self.apply_model_btn.setText("Load model" if cached else "Download && load")

    def set_theme(self, palette: ThemePalette) -> None:
        self.progress.set_theme(palette)
        self._style_accent_swatches(palette)
        self._pill_preview.set_theme(palette)

    def _style_accent_swatches(self, palette: ThemePalette) -> None:
        is_dark = palette.name == "dark"
        for accent_id, btn in self._accent_buttons.items():
            _, light_vals, dark_vals = ACCENT_PRESETS[accent_id]
            color = dark_vals[0] if is_dark else light_vals[0]
            border = palette.text if btn.isChecked() else palette.border_strong
            width = 2 if btn.isChecked() else 1
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {color}; border: {width}px solid {border}; border-radius: 13px; }}"
                f"QPushButton:hover {{ border: 2px solid {palette.text}; }}"
            )

    def set_accent_selection(
        self, accent_color: str, palette: ThemePalette | None = None
    ) -> None:
        accent_id = accent_color if accent_color in self._accent_buttons else "terracotta"
        self._accent_buttons[accent_id].setChecked(True)
        self._accent_name_label.setText(ACCENT_PRESETS[accent_id][0])
        if palette is not None:
            self._style_accent_swatches(palette)

    def set_font_scale_selection(self, font_scale: str) -> None:
        btn = self._font_buttons.get(font_scale) or self._font_buttons["medium"]
        btn.setChecked(True)

    def set_font_family_selection(self, mode: str, summary: str = "") -> None:
        btn = self._family_buttons.get(mode) or self._family_buttons["editorial"]
        btn.setChecked(True)
        if summary:
            self._family_hint.setText(summary)

    def set_pill_style_selection(self, style: str) -> None:
        btn = self._pill_buttons.get(style) or self._pill_buttons["bars"]
        btn.setChecked(True)
        self._pill_preview.set_style(style)

    def set_active_model(self, spec: ModelSpec | None) -> None:
        self._active_model_id = spec.id if spec else ""
        if spec is None:
            self.model_hint.setText(
                "All transcription runs 100% locally on your computer."
            )
            self._engine_val.setText("None")
        elif spec.engine == "tinyasr":
            self.model_hint.setText(
                f"{spec.display_name} runs locally via TinyASR (offline Rust engine, INT4 weights)."
            )
            self._engine_val.setText(f"{spec.display_name} (TinyASR · local)")
        else:
            self.model_hint.setText(
                f"{spec.display_name} runs locally on CPU (int8) via faster-whisper."
            )
            self._engine_val.setText(f"{spec.display_name} (Whisper · local)")
        self.refresh_model_states()

    def refresh_model_states(self) -> None:
        current_data = self.model_combo.currentData()
        self.model_combo.blockSignals(True)
        for i, spec in enumerate(MODEL_CATALOG):
            self.model_combo.setItemText(i, self._combo_label(spec))
        if current_data:
            idx = self.model_combo.findData(current_data)
            if idx >= 0:
                self.model_combo.setCurrentIndex(idx)
        self.model_combo.blockSignals(False)

        for model_id, (meta_lbl, action_btn, delete_btn) in self._rows.items():
            spec = get_model_spec(model_id)
            if spec is None:
                continue
            cached = is_model_cached(model_id)
            is_active = model_id == self._active_model_id
            if is_active:
                size_text = get_model_disk_size(model_id) or spec.approx_size
                meta_lbl.setText(f"{size_text} · Active")
                action_btn.setText("Active")
                action_btn.setEnabled(False)
                delete_btn.setVisible(False)
            elif cached:
                size_text = get_model_disk_size(model_id) or spec.approx_size
                meta_lbl.setText(f"{size_text} · Downloaded")
                action_btn.setText("Use")
                action_btn.setEnabled(not self._busy)
                delete_btn.setVisible(True)
                delete_btn.setEnabled(not self._busy)
            else:
                meta_lbl.setText(spec.approx_size)
                action_btn.setText("Download")
                action_btn.setEnabled(not self._busy)
                delete_btn.setVisible(False)

        self._update_combo_buttons()

    def set_model_loading(self, loading: bool, message: str) -> None:
        self._busy = loading
        self.apply_model_btn.setEnabled(not loading)
        self.model_combo.setEnabled(not loading)
        self.model_status.setText(message)
        if loading:
            self.progress.start()
        else:
            self.progress.stop()
        self.refresh_model_states()

    def set_model_selection(self, model_id: str) -> None:
        idx = self.model_combo.findData(model_id)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)

    def set_theme_selection(self, theme_mode: str) -> None:
        btn = self._theme_buttons.get(theme_mode) or self._theme_buttons["system"]
        btn.setChecked(True)
