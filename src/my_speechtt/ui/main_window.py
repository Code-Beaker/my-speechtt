from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPaintEvent, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from my_speechtt.core import (
    AppConfig,
    AudioRecorder,
    ModelDownloader,
    ModelLoader,
    ModelSpec,
    TranscriptionWorker,
    delete_model_cache,
    get_model_spec,
    is_model_cached,
    load_config,
    pick_safe_fallback,
    save_config,
)
from my_speechtt.platform import (
    ShortcutServer,
    close_paste_device,
    copy_to_clipboard,
    init_paste_device,
    notify,
    paste_from_clipboard,
)
from my_speechtt.ui.animations import fade_in
from my_speechtt.ui.components import (
    DictatingView,
    DictionaryView,
    InsightsView,
    RecordingPill,
    SettingsView,
    SetupView,
)
from my_speechtt.ui.history_store import DEFAULT_HISTORY_PATH, HistoryStore
from my_speechtt.ui.theme import (
    Typography,
    apply_app_font,
    build_stylesheet,
    resolve_palette,
    status_dot_color,
)


APP_NAME = "Bolo!"
_LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "bolo.png"
_TRAY_ICON_PATH = Path(__file__).resolve().parent.parent / "assets" / "bolo-tray.png"


def _rounded_logo_pixmap(size: int = 26) -> QPixmap | None:
    if not _LOGO_PATH.is_file():
        return None
    src = QPixmap(str(_LOGO_PATH))
    if src.isNull():
        return None
    scaled = src.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    out = QPixmap(size, size)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, size, size, 6, 6)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, scaled)
    painter.end()
    return out


def _app_icon() -> QIcon:
    if _LOGO_PATH.is_file():
        return QIcon(str(_LOGO_PATH))
    return QIcon.fromTheme("audio-input-microphone")


def _tray_icon() -> QIcon:
    if _TRAY_ICON_PATH.is_file():
        return QIcon(str(_TRAY_ICON_PATH))
    return _app_icon()


class StatusDot(QWidget):
    """Minimal 8px solid circle; breathes gently only while recording (0% CPU idle)."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(10, 10)
        self._color: QColor | None = None
        self._pulse_phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(45)  # ~22 FPS only while recording
        self._timer.timeout.connect(self._tick)

    def set_color(self, color: QColor) -> None:
        self._color = QColor(color)
        self.update()

    def set_pulsing(self, pulsing: bool) -> None:
        if pulsing:
            self._pulse_phase = 0.0
            if not self._timer.isActive():
                self._timer.start()
        else:
            if self._timer.isActive():
                self._timer.stop()
            self._pulse_phase = 0.0
            self.update()

    def _tick(self) -> None:
        self._pulse_phase += 0.16
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._color is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        color = QColor(self._color)
        if self._timer.isActive():
            alpha = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(self._pulse_phase))
            color.setAlphaF(alpha)
        painter.setBrush(color)
        painter.drawEllipse(1, 1, 8, 8)


class VoiceApp(QMainWindow):
    def __init__(
        self,
        config: AppConfig | None = None,
        history_store: HistoryStore | None = None,
        config_path=None,
    ):
        super().__init__()

        self._config_path = config_path
        self.config = config if config is not None else load_config()
        self.history = (
            history_store
            if history_store is not None
            else HistoryStore(DEFAULT_HISTORY_PATH)
        )
        self.history.load()

        self.model = None
        self._model_ready = False
        self._active_model_id = self.config.model_size
        self._active_spec: ModelSpec | None = get_model_spec(self._active_model_id)
        self._status_state = "idle"
        self._quitting = False
        self._in_setup = False
        self._fallback_notice = ""

        self.recorder = AudioRecorder(
            sample_rate=self.config.sample_rate,
            channels=self.config.channels,
        )
        self.loader: ModelLoader | None = None
        self.downloader: ModelDownloader | None = None
        self.worker: TranscriptionWorker | None = None

        app = QApplication.instance()
        self._system_font_family = app.font().family() if app is not None else "sans-serif"
        self.typography = Typography(
            mode=self.config.font_family_mode,
            system_family=self._system_font_family,
        )
        self.palette_tokens = resolve_palette(
            self.config.theme, self.config.accent_color
        )

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(_app_icon())
        self.setMinimumSize(620, 540)
        self.resize(740, 650)

        self._build_ui()
        self.recording_pill = RecordingPill(
            self.palette_tokens,
            level_provider=self.recorder.get_level,
            style=self.config.pill_style,
        )
        self.recording_pill.stop_requested.connect(self.stop_recording)
        self._apply_theme(self.config.theme, persist=False)

        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_app_font(app, self.typography)

        self.dictating_view.set_entries(self.history.entries)
        self.insights_view.update_entries(self.history.entries)

        self.shortcut_server = ShortcutServer(parent=self)
        self.shortcut_server.toggle_requested.connect(self.handle_toggle)
        self.shortcut_server.error_occurred.connect(self.show_error)
        self.shortcut_server.start()

        # Pre-create virtual keyboard once at startup so the first paste is instant.
        init_paste_device()

        self.tray = QSystemTrayIcon(_tray_icon(), self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu(self)
        menu.addAction("Show", self.show_and_raise)
        menu.addSeparator()
        menu.addAction("Quit", self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

        # First-run: if no model has been selected yet, show SetupView with zero auto-download.
        if not self.config.model_size:
            self._enter_setup_mode()
        else:
            startup_model = self._resolve_startup_model()
            self._start_model_load(startup_model)

    def _build_ui(self) -> None:
        shell = QWidget()
        shell.setObjectName("rootShell")
        self.setCentralWidget(shell)

        root = QVBoxLayout(shell)
        root.setContentsMargins(28, 22, 28, 20)
        root.setSpacing(0)

        # Header
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 12)
        header.setSpacing(12)

        logo_pix = _rounded_logo_pixmap(28)
        if logo_pix is not None:
            logo_lbl = QLabel()
            logo_lbl.setPixmap(logo_pix)
            logo_lbl.setFixedSize(28, 28)
            logo_lbl.setStyleSheet("background: transparent;")
            header.addWidget(logo_lbl)

        title = QLabel(APP_NAME)
        title.setObjectName("appTitle")
        header.addWidget(title)
        header.addStretch()

        self.status_dot = StatusDot()
        header.addWidget(self.status_dot)

        self.status_label = QLabel("Setup required")
        self.status_label.setObjectName("statusLabel")
        header.addWidget(self.status_label)

        self.theme_toggle_btn = QPushButton("Dark")
        self.theme_toggle_btn.setObjectName("themeToggle")
        self.theme_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_toggle_btn.clicked.connect(self._cycle_light_dark)
        header.addWidget(self.theme_toggle_btn)

        root.addLayout(header)

        # Navigation underline bar
        self.nav_bar = QWidget()
        self.nav_bar.setObjectName("navBar")
        nav_layout = QHBoxLayout(self.nav_bar)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(0)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        for index, label in enumerate(("Dictate", "Dictionary", "Insights", "Settings")):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("navTab", "true")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(
                lambda checked, i=index: self._switch_main_tab(i)
            )
            self._nav_group.addButton(btn, index)
            nav_layout.addWidget(btn)
            if index == 0:
                btn.setChecked(True)
        nav_layout.addStretch()
        root.addWidget(self.nav_bar)

        # Root mode switcher: main app tabs vs first-run setup screen
        self.mode_stack = QStackedWidget()

        self.stack = QStackedWidget()
        self.dictating_view = DictatingView()
        self.dictionary_view = DictionaryView(self.config)
        self.insights_view = InsightsView(self.palette_tokens, self.typography)
        self.settings_view = SettingsView(self.config, self.palette_tokens)

        self.stack.addWidget(self.dictating_view)
        self.stack.addWidget(self.dictionary_view)
        self.stack.addWidget(self.insights_view)
        self.stack.addWidget(self.settings_view)
        self.stack.currentChanged.connect(self._sync_nav_tab)

        self.setup_view = SetupView(self.palette_tokens)

        self.mode_stack.addWidget(self.stack)       # index 0: main workspace
        self.mode_stack.addWidget(self.setup_view)  # index 1: first-run setup
        root.addWidget(self.mode_stack, stretch=1)

        # Wire view signals
        self.setup_view.model_selected_to_start.connect(self._start_setup_model)

        self.dictating_view.record_pressed.connect(self.start_recording)
        self.dictating_view.record_released.connect(self.stop_recording)
        self.dictating_view.copy_requested.connect(self._copy_entry)
        self.dictating_view.clear_requested.connect(self._clear_history)

        self.dictionary_view.save_requested.connect(self._save_dictionary)

        self.settings_view.model_apply_requested.connect(self._switch_model)
        self.settings_view.model_download_requested.connect(self._download_model_only)
        self.settings_view.model_delete_requested.connect(self._delete_model)
        self.settings_view.theme_changed.connect(
            lambda mode: self._apply_theme(mode, persist=True)
        )
        self.settings_view.accent_changed.connect(
            lambda accent: self._apply_accent(accent)
        )
        self.settings_view.font_scale_changed.connect(
            lambda scale: self._apply_font_scale(scale)
        )
        self.settings_view.font_family_changed.connect(
            lambda mode: self._apply_font_family(mode)
        )
        self.settings_view.pill_style_changed.connect(
            lambda style: self._apply_pill_style(style)
        )

    def _switch_main_tab(self, index: int) -> None:
        if self.stack.currentIndex() == index:
            return
        self.stack.setCurrentIndex(index)
        target = self.stack.currentWidget()
        if target is not None:
            fade_in(target, duration=160)
        if index == 2:
            self.insights_view.animate_in()
        elif index == 3:
            self.settings_view.refresh_model_states()

    def _sync_nav_tab(self, index: int) -> None:
        button = self._nav_group.button(index)
        if button is not None:
            button.setChecked(True)

    def _enter_setup_mode(self) -> None:
        self._in_setup = True
        self.nav_bar.setVisible(False)
        self.setup_view.refresh_cached_badges()
        self.mode_stack.setCurrentIndex(1)
        self._set_status("idle", "Choose a model")
        self.tray.setToolTip(f"{APP_NAME} — setup required")

    def _exit_setup_mode(self) -> None:
        self._in_setup = False
        self.nav_bar.setVisible(True)
        self.stack.setCurrentIndex(0)
        self.mode_stack.setCurrentIndex(0)
        fade_in(self.stack, duration=190)

    def _set_status(self, state: str, text: str) -> None:
        self._status_state = state
        self.status_label.setText(text)
        self.status_dot.set_color(status_dot_color(state, self.palette_tokens))
        self.status_dot.set_pulsing(state == "recording")

    def _cycle_light_dark(self) -> None:
        next_mode = "light" if self.palette_tokens.name == "dark" else "dark"
        self._apply_theme(next_mode, persist=True)

    def _apply_accent(self, accent_color: str) -> None:
        self.config.accent_color = accent_color
        self._apply_theme(self.config.theme, persist=True)

    def _apply_font_scale(self, font_scale: str) -> None:
        self.config.font_scale = font_scale
        self._apply_theme(self.config.theme, persist=True)

    def _apply_font_family(self, mode: str) -> None:
        self.config.font_family_mode = mode
        self.typography = Typography(
            mode=mode, system_family=self._system_font_family
        )
        self._apply_theme(self.config.theme, persist=True)

    def _apply_pill_style(self, style: str) -> None:
        self.config.pill_style = style
        self.recording_pill.set_style(style)
        self.settings_view.set_pill_style_selection(style)
        self._save_current_config()

    def _apply_theme(self, mode: str, persist: bool = True) -> None:
        self.config.theme = mode
        self.palette_tokens = resolve_palette(mode, self.config.accent_color)
        self.setStyleSheet(
            build_stylesheet(
                self.palette_tokens, self.typography, self.config.font_scale
            )
        )
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_app_font(app, self.typography, self.config.font_scale)
        self.theme_toggle_btn.setText(
            "Light" if self.palette_tokens.name == "dark" else "Dark"
        )
        self.settings_view.set_theme_selection(mode)
        self.settings_view.set_accent_selection(
            self.config.accent_color, self.palette_tokens
        )
        self.settings_view.set_font_scale_selection(self.config.font_scale)
        self.settings_view.set_font_family_selection(
            self.config.font_family_mode, self.typography.summary()
        )
        self.settings_view.set_pill_style_selection(self.config.pill_style)
        self.settings_view.set_theme(self.palette_tokens)
        self.setup_view.set_theme(self.palette_tokens)
        self.insights_view.set_theme(self.palette_tokens, self.typography)
        self.recording_pill.set_theme(self.palette_tokens)
        self.status_dot.set_color(
            status_dot_color(self._status_state, self.palette_tokens)
        )
        if persist:
            self._save_current_config()

    def _save_current_config(self) -> None:
        try:
            if self._config_path is not None:
                save_config(self.config, self._config_path)
            else:
                save_config(self.config)
        except OSError as error:
            self.show_error(f"Could not save config: {error}")

    def _save_dictionary(
        self, hotwords: str, initial_prompt: str, replacements: dict[str, str]
    ) -> None:
        self.config.hotwords = hotwords
        self.config.initial_prompt = initial_prompt
        self.config.replacements = replacements
        self._save_current_config()

    def _sync_active_model_ui(self, spec: ModelSpec | None) -> None:
        self.settings_view.set_active_model(spec)
        self.dictionary_view.set_active_model(spec)
        if spec is not None:
            self.tray.setToolTip(f"{APP_NAME} · {spec.display_name}")
        else:
            self.tray.setToolTip(APP_NAME)

    def _resolve_startup_model(self) -> str:
        """If the previous launch crashed or hung while loading a model, fall back safely."""
        if self.config.pending_model:
            crashed_model = self.config.pending_model
            fallback = pick_safe_fallback(crashed_model) or "tinyasr:en-es-it-pt"
            self.config.pending_model = ""
            self.config.model_size = fallback
            self._save_current_config()
            self.settings_view.set_model_selection(fallback)
            crashed_spec = get_model_spec(crashed_model)
            fb_spec = get_model_spec(fallback)
            crashed_name = crashed_spec.display_name if crashed_spec else crashed_model
            fb_name = fb_spec.display_name if fb_spec else fallback
            self._fallback_notice = (
                f"Previous load of {crashed_name} didn't finish; using {fb_name}."
            )
            print(self._fallback_notice, flush=True)
            return fallback

        if get_model_spec(self.config.model_size) is None:
            return "tinyasr:en-es-it-pt"
        return self.config.model_size

    def _start_setup_model(self, model_id: str) -> None:
        if self.loader is not None or self.downloader is not None:
            return
        spec = get_model_spec(model_id)
        name = spec.display_name if spec else model_id
        cached = is_model_cached(model_id)
        msg = (
            f"Loading {name}…"
            if cached
            else f"Downloading {name}… this happens only once."
        )
        self.setup_view.set_loading(True, msg)
        self._start_model_load(model_id, allow_download=True)

    def _start_model_load(self, model_id: str, allow_download: bool = True) -> None:
        self._model_ready = False
        spec = get_model_spec(model_id)
        name = spec.short_name if spec else model_id
        full_name = spec.display_name if spec else model_id
        cached = is_model_cached(model_id)

        self.config.pending_model = model_id
        self._save_current_config()
        self.settings_view.set_model_selection(model_id)
        self.dictating_view.set_button_state(f"Loading {name}…", enabled=False)
        status_msg = (
            f"Loading {full_name}…" if cached else f"Downloading {full_name}…"
        )
        self.settings_view.set_model_loading(True, status_msg)
        self._set_status("loading", f"Loading {name}")

        loader = ModelLoader(model_id, allow_download=allow_download)
        self.loader = loader
        loader.loaded.connect(self._model_loaded)
        loader.failed.connect(lambda msg, m=model_id: self._model_load_failed(m, msg))
        loader.finished.connect(lambda: self._on_loader_finished(loader))
        loader.start()

    def _on_loader_finished(self, loader: ModelLoader) -> None:
        if self.loader is loader:
            self.loader = None

    def _switch_model(self, model_id: str) -> None:
        if (
            self.recorder.recording
            or self.worker is not None
            or self.loader is not None
            or self.downloader is not None
        ):
            self.settings_view.set_model_loading(
                False, "Wait until the current operation finishes before switching models."
            )
            return
        self._fallback_notice = ""
        self._start_model_load(model_id, allow_download=True)

    def _download_model_only(self, model_id: str) -> None:
        if self.downloader is not None or self.loader is not None:
            return
        spec = get_model_spec(model_id)
        name = spec.display_name if spec else model_id
        self.settings_view.set_model_loading(True, f"Downloading {name}…")
        self._set_status("loading", f"Downloading {spec.short_name if spec else model_id}")

        downloader = ModelDownloader(model_id)
        self.downloader = downloader
        downloader.finished_ok.connect(self._on_download_finished)
        downloader.failed.connect(self._on_download_failed)
        downloader.finished.connect(lambda: self._clear_downloader(downloader))
        downloader.start()

    def _clear_downloader(self, downloader: ModelDownloader) -> None:
        if self.downloader is downloader:
            self.downloader = None

    def _on_download_finished(self, model_id: str) -> None:
        spec = get_model_spec(model_id)
        name = spec.display_name if spec else model_id
        self.setup_view.refresh_cached_badges()
        self.settings_view.set_model_loading(False, f"Downloaded {name}.")
        if self._model_ready and self._active_spec is not None:
            self._set_status("ready", f"Ready · {self._active_spec.short_name}")

    def _on_download_failed(self, model_id: str, message: str) -> None:
        spec = get_model_spec(model_id)
        name = spec.display_name if spec else model_id
        self.settings_view.set_model_loading(
            False, f"Download failed for {name}: {message}"
        )
        self.show_error(f"Could not download {name}: {message}")

    def _delete_model(self, model_id: str) -> None:
        if model_id == self._active_model_id:
            self.settings_view.set_model_loading(
                False, "Switch to another model before deleting the active one."
            )
            return
        ok, message = delete_model_cache(model_id)
        self.settings_view.set_model_loading(False, message)
        self.setup_view.refresh_cached_badges()
        if not ok:
            print(message, flush=True)

    def _model_loaded(self, model, model_id: str) -> None:
        spec = get_model_spec(model_id)
        self.model = model
        self._model_ready = True
        self._active_model_id = model_id
        self._active_spec = spec

        self.config.model_size = model_id
        self.config.pending_model = ""
        self._save_current_config()

        self._sync_active_model_ui(spec)
        self.settings_view.set_model_selection(model_id)
        self.setup_view.set_loading(False, "")
        self.setup_view.refresh_cached_badges()
        self.dictating_view.set_button_state("Hold to Speak", enabled=True)

        display = spec.display_name if spec else model_id
        short = spec.short_name if spec else model_id

        if self._in_setup:
            self._exit_setup_mode()

        if self._fallback_notice:
            self.settings_view.set_model_loading(False, self._fallback_notice)
            self._set_status("ready", f"Ready · {short}")
            self._fallback_notice = ""
        else:
            self.settings_view.set_model_loading(False, f"Active: {display}")
            self._set_status("ready", f"Ready · {short}")
        print(f"{display} is ready!", flush=True)

    def _model_load_failed(self, failed_model: str, message: str) -> None:
        self.config.pending_model = ""
        self._save_current_config()
        failed_spec = get_model_spec(failed_model)
        failed_name = failed_spec.display_name if failed_spec else failed_model

        if self._in_setup:
            self.setup_view.set_loading(
                False, f"Could not load {failed_name}: {message}"
            )
            self._set_status("error", "Setup failed")
            return

        if self.model is not None and self._active_spec is not None:
            # Keep previously loaded working model active.
            self._model_ready = True
            self.settings_view.set_model_selection(self._active_model_id)
            self.settings_view.set_model_loading(
                False,
                f"Could not load {failed_name}; staying on {self._active_spec.display_name}.",
            )
            self.dictating_view.set_button_state("Hold to Speak", enabled=True)
            self.show_error(f"Could not load {failed_name}: {message}")
            return

        # Startup failure with no model loaded yet: fall back to a smaller safe model.
        fallback = pick_safe_fallback(failed_model)
        if fallback is not None and failed_model not in ("tinyasr:en-es-it-pt", "tiny.en"):
            fb_spec = get_model_spec(fallback)
            fb_name = fb_spec.display_name if fb_spec else fallback
            self._fallback_notice = (
                f"Could not load {failed_name}; fell back to {fb_name}."
            )
            print(self._fallback_notice, flush=True)
            self._start_model_load(fallback, allow_download=True)
            return

        self.settings_view.set_model_loading(False, f"Load failed: {message}")
        self.show_error(message)

    def handle_toggle(self) -> None:
        if self.recorder.recording:
            self.stop_recording()
        elif self._model_ready and self.worker is None and self.loader is None:
            self.start_recording()

    def start_recording(self) -> None:
        if self.recorder.recording or not self._model_ready or self.model is None:
            return
        try:
            self.recorder.start()
            self._set_status("recording", "Recording")
            self.dictating_view.set_button_state(
                "Recording… release or toggle to transcribe",
                enabled=True,
                recording=True,
            )
            self.recording_pill.show_pill()
            notify("Recording... press the shortcut to stop")
        except Exception as error:
            self.show_error(str(error))

    def stop_recording(self) -> None:
        if not self.recorder.recording:
            return
        try:
            audio, reason = self.recorder.stop()
            if reason is not None:
                self._set_status("ready", reason)
                self.dictating_view.set_button_state("Hold to Speak", enabled=True)
                self.recording_pill.show_status(reason, kind="info", auto_hide_ms=1400)
                return
            if audio is None:
                self.recording_pill.hide_pill()
                return

            self._set_status("transcribing", "Transcribing")
            self.dictating_view.set_button_state("Transcribing…", enabled=False)
            self.recording_pill.show_transcribing("Transcribing…")

            worker = TranscriptionWorker(
                self.model,
                audio,
                model_spec=self._active_spec,
                sample_rate=self.config.sample_rate,
                hotwords=self.config.hotwords,
                initial_prompt=self.config.initial_prompt,
                replacements=self.config.replacements,
            )
            self.worker = worker
            worker.result_ready.connect(self.show_result)
            worker.failed.connect(self.show_error)
            worker.finished.connect(self.worker_finished)
            worker.start()
        except Exception as error:
            self.show_error(str(error))

    def show_result(self, text: str) -> None:
        if text:
            entry = self.history.add(text)
            self.dictating_view.prepend_entry(entry)
            self.insights_view.update_entries(self.history.entries)
            copy_to_clipboard(text)
            paste_from_clipboard()
            self.recording_pill.show_status("Pasted", kind="ok", auto_hide_ms=1000)
            notify("Transcript pasted")
            short = self._active_spec.short_name if self._active_spec else ""
            suffix = f" · {short}" if short else ""
            self._set_status("ready", f"Copied & pasted{suffix}")
        else:
            self.recording_pill.show_status("No speech detected", kind="info", auto_hide_ms=1300)
            self._set_status("ready", "No speech detected")

    def _copy_entry(self, text: str) -> None:
        copy_to_clipboard(text)
        self._set_status("ready", "Copied to clipboard")

    def _clear_history(self) -> None:
        self.history.clear()
        self.dictating_view.set_entries([])
        self.insights_view.update_entries(self.history.entries)

    def show_error(self, message: str) -> None:
        self.recording_pill.show_status(f"Error: {message}", kind="error", auto_hide_ms=3000)
        self._set_status("error", f"Error: {message}")
        print("Error:", message, flush=True)
        notify("Error: " + message)

    def worker_finished(self) -> None:
        self.worker = None
        if self._model_ready and self.loader is None:
            self.dictating_view.set_button_state("Hold to Speak", enabled=True)

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.isVisible():
                self.hide()
            else:
                self.show_and_raise()

    def show_and_raise(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def cleanup(self) -> None:
        self._quitting = True
        self.status_dot.set_pulsing(False)
        self.recording_pill.hide_pill(immediate=True)
        self.recording_pill.close()
        self.recorder.close()
        self.shortcut_server.close()
        close_paste_device()
        if self.worker is not None:
            self.worker.wait()
            self.worker = None
        if self.loader is not None:
            self.loader.wait()
            self.loader = None
        if self.downloader is not None:
            self.downloader.wait()
            self.downloader = None
        self.tray.hide()

    def quit_app(self) -> None:
        self.cleanup()
        QApplication.exit(0)

    def closeEvent(self, event) -> None:
        if self._quitting:
            self.cleanup()
            event.accept()
            return
        event.ignore()
        self.hide()
