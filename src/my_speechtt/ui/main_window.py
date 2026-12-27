from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPaintEvent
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
    ModelLoader,
    TranscriptionWorker,
    load_config,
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
from my_speechtt.ui.components import (
    DictatingView,
    DictionaryView,
    InsightsView,
    RecordingPill,
    SettingsView,
)
from my_speechtt.ui.history_store import DEFAULT_HISTORY_PATH, HistoryStore
from my_speechtt.ui.theme import (
    Typography,
    apply_app_font,
    build_stylesheet,
    resolve_palette,
    status_dot_color,
)


class StatusDot(QWidget):
    """Minimal 8px solid circle indicating engine state."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(10, 10)
        self._color = None

    def set_color(self, color) -> None:
        self._color = color
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._color is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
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
        self._active_model_size = self.config.model_size
        self._status_state = "loading"
        self._quitting = False

        self.recorder = AudioRecorder(
            sample_rate=self.config.sample_rate,
            channels=self.config.channels,
        )
        self.loader: ModelLoader | None = None
        self.worker: TranscriptionWorker | None = None

        self.typography = Typography()
        self.palette_tokens = resolve_palette(self.config.theme)

        self.setWindowTitle("Dictation")
        self.setMinimumSize(620, 520)
        self.resize(720, 620)

        self._build_ui()
        self.recording_pill = RecordingPill(
            self.palette_tokens,
            level_provider=self.recorder.get_level,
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

        self.tray = QSystemTrayIcon(QIcon.fromTheme("audio-input-microphone"), self)
        self.tray.setToolTip("Dictation")
        menu = QMenu(self)
        menu.addAction("Show", self.show_and_raise)
        menu.addSeparator()
        menu.addAction("Quit", self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

        self._start_model_load(self.config.model_size)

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

        title = QLabel("Dictation")
        title.setObjectName("appTitle")
        header.addWidget(title)
        header.addStretch()

        self.status_dot = StatusDot()
        header.addWidget(self.status_dot)

        self.status_label = QLabel("Loading model…")
        self.status_label.setObjectName("statusLabel")
        header.addWidget(self.status_label)

        self.theme_toggle_btn = QPushButton("Dark")
        self.theme_toggle_btn.setObjectName("themeToggle")
        self.theme_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_toggle_btn.clicked.connect(self._cycle_light_dark)
        header.addWidget(self.theme_toggle_btn)

        root.addLayout(header)

        # Navigation underline bar
        nav_bar = QWidget()
        nav_bar.setObjectName("navBar")
        nav_layout = QHBoxLayout(nav_bar)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(0)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        for index, label in enumerate(
            ("Dictate", "Dictionary", "Insights", "Settings")
        ):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("navTab", "true")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, i=index: self.stack.setCurrentIndex(i))
            self._nav_group.addButton(btn, index)
            nav_layout.addWidget(btn)
            if index == 0:
                btn.setChecked(True)
        nav_layout.addStretch()
        root.addWidget(nav_bar)

        # Stacked views
        self.stack = QStackedWidget()
        self.dictating_view = DictatingView()
        self.dictionary_view = DictionaryView(self.config)
        self.insights_view = InsightsView(self.palette_tokens, self.typography)
        self.settings_view = SettingsView(self.config)

        self.stack.addWidget(self.dictating_view)
        self.stack.addWidget(self.dictionary_view)
        self.stack.addWidget(self.insights_view)
        self.stack.addWidget(self.settings_view)
        self.stack.currentChanged.connect(self._sync_nav_tab)
        root.addWidget(self.stack, stretch=1)

        # Wire view signals
        self.dictating_view.record_pressed.connect(self.start_recording)
        self.dictating_view.record_released.connect(self.stop_recording)
        self.dictating_view.copy_requested.connect(self._copy_entry)
        self.dictating_view.clear_requested.connect(self._clear_history)

        self.dictionary_view.save_requested.connect(self._save_dictionary)

        self.settings_view.model_apply_requested.connect(self._switch_model)
        self.settings_view.theme_changed.connect(
            lambda mode: self._apply_theme(mode, persist=True)
        )

    def _sync_nav_tab(self, index: int) -> None:
        button = self._nav_group.button(index)
        if button is not None:
            button.setChecked(True)

    def _set_status(self, state: str, text: str) -> None:
        self._status_state = state
        self.status_label.setText(text)
        self.status_dot.set_color(status_dot_color(state, self.palette_tokens))

    def _cycle_light_dark(self) -> None:
        next_mode = "light" if self.palette_tokens.name == "dark" else "dark"
        self._apply_theme(next_mode, persist=True)

    def _apply_theme(self, mode: str, persist: bool = True) -> None:
        self.config.theme = mode
        self.palette_tokens = resolve_palette(mode)
        self.setStyleSheet(build_stylesheet(self.palette_tokens, self.typography))
        self.theme_toggle_btn.setText(
            "Light" if self.palette_tokens.name == "dark" else "Dark"
        )
        self.settings_view.set_theme_selection(mode)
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

    def _start_model_load(self, model_size: str) -> None:
        self._model_ready = False
        self.dictating_view.set_button_state("Loading model…", enabled=False)
        self.settings_view.set_model_loading(True, f"Loading {model_size}…")
        self._set_status("loading", f"Loading {model_size}")

        loader = ModelLoader(model_size)
        self.loader = loader
        loader.loaded.connect(self._model_loaded)
        loader.failed.connect(self._model_load_failed)
        loader.finished.connect(lambda: self._on_loader_finished(loader))
        loader.start()

    def _on_loader_finished(self, loader: ModelLoader) -> None:
        if self.loader is loader:
            self.loader = None

    def _switch_model(self, model_size: str) -> None:
        if (
            self.recorder.recording
            or self.worker is not None
            or self.loader is not None
        ):
            self.settings_view.set_model_loading(
                False, "Wait until current dictation finishes before switching models."
            )
            return
        self.config.model_size = model_size
        self._save_current_config()
        self._start_model_load(model_size)

    def _model_loaded(self, model, model_size: str) -> None:
        self.model = model
        self._model_ready = True
        self._active_model_size = model_size
        self.dictating_view.set_button_state("Hold to Speak", enabled=True)
        self.settings_view.set_model_loading(False, f"Active model: {model_size}")
        self._set_status("ready", "Ready")
        print(f"Whisper ({model_size}) is ready!", flush=True)

    def _model_load_failed(self, message: str) -> None:
        self.settings_view.set_model_loading(False, f"Load failed: {message}")
        if self.model is not None:
            self._model_ready = True
            self.dictating_view.set_button_state("Hold to Speak", enabled=True)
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
            # notify("Recording... press the shortcut to stop")
        except Exception as error:
            self.show_error(str(error))

    def stop_recording(self) -> None:
        if not self.recorder.recording:
            return
        self.recording_pill.hide_pill()
        try:
            audio, reason = self.recorder.stop()
            if reason is not None:
                self._set_status("ready", reason)
                self.dictating_view.set_button_state("Hold to Speak", enabled=True)
                return
            if audio is None:
                return

            self._set_status("transcribing", "Transcribing")
            self.dictating_view.set_button_state("Transcribing…", enabled=False)

            worker = TranscriptionWorker(
                self.model,
                audio,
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
            # notify("Transcript pasted")
            self._set_status("ready", "Copied & pasted")
        else:
            self._set_status("ready", "No speech detected")

    def _copy_entry(self, text: str) -> None:
        copy_to_clipboard(text)
        self._set_status("ready", "Copied to clipboard")

    def _clear_history(self) -> None:
        self.history.clear()
        self.dictating_view.set_entries([])
        self.insights_view.update_entries(self.history.entries)

    def show_error(self, message: str) -> None:
        self.recording_pill.hide_pill()
        self._set_status("error", f"Error: {message}")
        print("Error:", message, flush=True)
        # notify("Error: " + message)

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
        self.recording_pill.hide_pill()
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
