from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from my_speechtt.ui.theme import ThemePalette

PILL_STYLES: tuple[tuple[str, str], ...] = (
    ("bars", "Bars"),
    ("wave", "Wave"),
    ("dots", "Dots"),
    ("minimal", "Minimal"),
)

_NUM_BARS = 9
_NUM_DOTS = 7
_BAR_WEIGHTS = (0.38, 0.58, 0.78, 0.94, 1.0, 0.94, 0.78, 0.58, 0.38)
_DOT_WEIGHTS = (0.45, 0.68, 0.88, 1.0, 0.88, 0.68, 0.45)
_TICK_MS = 33  # ~30 FPS


class _WaveformBars(QWidget):
    """Compact visualizer supporting bars, continuous wave, dots, or minimal styles."""

    def __init__(
        self,
        palette: ThemePalette,
        style: str = "bars",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._palette = palette
        self._style = style if style in ("bars", "wave", "dots", "minimal") else "bars"
        self._bars = [0.10] * _NUM_BARS
        self._level = 0.0
        self._phase = 0.0
        self.setFixedSize(78, 26)

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_style(self, style: str) -> None:
        self._style = style if style in ("bars", "wave", "dots", "minimal") else "bars"
        self.setVisible(self._style != "minimal")
        self.update()

    def set_static_preview(self, level: float = 0.65) -> None:
        """Render a crisp, non-animated preview sample for Settings."""
        self._level = level
        self._phase = 0.8
        for i in range(_NUM_BARS):
            wave = 0.82 + 0.18 * math.sin(self._phase - i * 0.65)
            self._bars[i] = max(0.14, level * _BAR_WEIGHTS[i] * wave)
        self.update()

    def push_level(self, level: float) -> None:
        clamped = max(0.0, min(1.0, level))
        self._phase += 0.35
        alpha_lvl = 0.40 if clamped > self._level else 0.20
        self._level += (clamped - self._level) * alpha_lvl

        for i in range(_NUM_BARS):
            wave = 0.80 + 0.20 * math.sin(self._phase - i * 0.65)
            target = max(0.10, clamped * _BAR_WEIGHTS[i] * wave)
            alpha = 0.45 if target > self._bars[i] else 0.22
            self._bars[i] += (target - self._bars[i]) * alpha
        self.update()

    def reset(self) -> None:
        self._bars = [0.10] * _NUM_BARS
        self._level = 0.0
        self._phase = 0.0
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._style == "minimal":
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bar_color = QColor(self._palette.text)
        dim_color = QColor(self._palette.border_strong)
        w = float(self.width())
        h = float(self.height())

        if self._style == "wave":
            amp = max(1.5, self._level * (h * 0.40))
            path = QPainterPath()
            steps = 36
            for s in range(steps + 1):
                t = s / steps
                x = t * w
                # Smooth envelope tapering cleanly to zero at both ends
                env = math.sin(t * math.pi)
                y = h / 2.0 + math.sin(t * math.pi * 3.0 + self._phase) * amp * env
                if s == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            pen_color = QColor(self._palette.accent if self._level > 0.14 else self._palette.border_strong)
            pen = QPen(pen_color, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(pen)
            painter.drawPath(path)
            return

        painter.setPen(Qt.PenStyle.NoPen)

        if self._style == "dots":
            step = w / _NUM_DOTS
            for i in range(_NUM_DOTS):
                wave = 0.78 + 0.22 * math.sin(self._phase - i * 0.75)
                lvl = max(0.14, self._level * _DOT_WEIGHTS[i] * wave)
                diameter = 3.2 + lvl * 5.8
                cx = i * step + step / 2.0
                cy = h / 2.0
                painter.setBrush(bar_color if lvl > 0.22 else dim_color)
                painter.drawEllipse(QRectF(cx - diameter / 2.0, cy - diameter / 2.0, diameter, diameter))
            return

        # Default: "bars"
        bar_w = 3.5
        gap = (w - _NUM_BARS * bar_w) / (_NUM_BARS - 1)
        max_h = h - 4.0

        for i, level in enumerate(self._bars):
            bh = max(3.5, level * max_h)
            x = i * (bar_w + gap)
            y = (h - bh) / 2.0
            painter.setBrush(bar_color if level > 0.16 else dim_color)
            painter.drawRoundedRect(QRectF(x, y, bar_w, bh), bar_w / 2.0, bar_w / 2.0)


class _PillDot(QWidget):
    """Quiet 7px indicator dot inside the pill; pulses softly only while transcribing."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None):
        super().__init__(parent)
        self._palette = palette
        self._color = QColor(palette.accent)
        self._pulse_phase = 0.0
        self._pulsing = False
        self.setFixedSize(10, 10)

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._color = QColor(palette.accent)
        self.update()

    def set_color(self, color: QColor) -> None:
        self._color = QColor(color)
        self.update()

    def set_pulsing(self, pulsing: bool) -> None:
        self._pulsing = pulsing
        self._pulse_phase = 0.0
        self.update()

    def step_pulse(self) -> None:
        if self._pulsing:
            self._pulse_phase += 0.24
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        color = QColor(self._color)
        if self._pulsing:
            alpha = 0.40 + 0.60 * (0.5 + 0.5 * math.sin(self._pulse_phase))
            color.setAlphaF(alpha)
        painter.setBrush(color)
        painter.drawEllipse(1.5, 1.5, 7, 7)


class _StopButton(QPushButton):
    """Circular button with a crisp rounded square stop icon."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None):
        super().__init__(parent)
        self._palette = palette
        self._hovered = False
        self.setFixedSize(26, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Stop recording")
        self.setAccessibleName("Stop recording")

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        bg = QColor(self._palette.accent_hover if self._hovered else self._palette.accent)
        painter.setBrush(bg)
        painter.drawEllipse(QRectF(0, 0, self.width(), self.height()))

        icon_color = QColor(self._palette.accent_text)
        painter.setBrush(icon_color)
        side = 9.0
        pos = (self.width() - side) / 2.0
        painter.drawRoundedRect(QRectF(pos, pos, side, side), 2.0, 2.0)


class PillPreviewWidget(QWidget):
    """Static inline mini-pill preview used inside Settings -> Appearance."""

    def __init__(
        self,
        palette: ThemePalette,
        style: str = "bars",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._palette = palette
        self._style = style

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 8, 0)
        layout.setSpacing(10)

        self._dot = _PillDot(palette)
        self._bars = _WaveformBars(palette, style=style)
        self._bars.set_style(style)
        self._bars.set_static_preview(0.72)
        self._stop_btn = _StopButton(palette)
        self._stop_btn.setEnabled(False)
        self._stop_btn.setCursor(Qt.CursorShape.ArrowCursor)

        layout.addWidget(self._dot, alignment=Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self._bars, alignment=Qt.AlignmentFlag.AlignVCenter)
        layout.addStretch()
        layout.addWidget(self._stop_btn, alignment=Qt.AlignmentFlag.AlignVCenter)
        self._apply_size()

    def _apply_size(self) -> None:
        self.setFixedSize(82 if self._style == "minimal" else 160, 40)

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._dot.set_theme(palette)
        self._bars.set_theme(palette)
        self._stop_btn.set_theme(palette)
        self.update()

    def set_style(self, style: str) -> None:
        self._style = style
        self._bars.set_style(style)
        self._bars.set_static_preview(0.72)
        self._apply_size()
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        radius = rect.height() / 2.0
        painter.setBrush(QColor(self._palette.surface))
        painter.setPen(QPen(QColor(self._palette.border_strong), 1.0))
        painter.drawRoundedRect(rect, radius, radius)


class RecordingPill(QWidget):
    """Floating pill-shaped indicator showing recording, transcribing, pasted, and error states."""

    stop_requested = Signal()

    def __init__(
        self,
        palette: ThemePalette,
        level_provider: Callable[[], float] | None = None,
        style: str = "bars",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._palette = palette
        self._level_provider = level_provider
        self._style = style
        self._mode = "recording"  # "recording" | "transcribing" | "status"

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(15, 0, 10, 0)
        self._layout.setSpacing(10)

        self._dot = _PillDot(palette)
        self._bars = _WaveformBars(palette, style=style)
        self._bars.set_style(style)
        self._status_label = QLabel("")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self._status_label.setVisible(False)
        self._apply_label_style("info")

        self._stop_btn = _StopButton(palette)
        self._stop_btn.clicked.connect(self.stop_requested.emit)

        self._layout.addWidget(self._dot, alignment=Qt.AlignmentFlag.AlignVCenter)
        self._layout.addWidget(self._bars, alignment=Qt.AlignmentFlag.AlignVCenter)
        self._layout.addWidget(self._status_label, alignment=Qt.AlignmentFlag.AlignVCenter)
        self._layout.addStretch()
        self._layout.addWidget(self._stop_btn, alignment=Qt.AlignmentFlag.AlignVCenter)
        self._apply_size()

        self._timer = QTimer(self)
        self._timer.setInterval(_TICK_MS)
        self._timer.timeout.connect(self._tick)

        self._auto_hide_timer = QTimer(self)
        self._auto_hide_timer.setSingleShot(True)
        self._auto_hide_timer.timeout.connect(self.hide_pill)

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim.finished.connect(self._on_fade_finished)
        self._hiding = False

    def _apply_label_style(self, kind: str) -> None:
        color = self._palette.error if kind == "error" else self._palette.text
        self._status_label.setStyleSheet(
            f"color: {color}; font-size: 12px; font-weight: 500; background: transparent;"
        )

    def _apply_size(self) -> None:
        if self._mode == "recording":
            self._layout.setContentsMargins(15, 0, 9, 0)
            self.setFixedSize(86 if self._style == "minimal" else 164, 44)
        else:
            self._layout.setContentsMargins(16, 0, 18, 0)
            text_w = self._status_label.sizeHint().width()
            width = max(96, min(360, 16 + 10 + 10 + text_w + 18))
            self.setFixedSize(width, 42)

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._dot.set_theme(palette)
        self._bars.set_theme(palette)
        self._stop_btn.set_theme(palette)
        self._apply_label_style("info")
        self.update()

    def set_style(self, style: str) -> None:
        self._style = style
        if self._mode == "recording":
            self._bars.set_style(style)
            self._apply_size()
            if self.isVisible():
                self.position_bottom_center()
        self.update()

    def position_bottom_center(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = geo.x() + (geo.width() - self.width()) // 2
        y = geo.y() + geo.height() - self.height() - 28
        self.move(x, y)

    def _ensure_visible_faded_in(self) -> None:
        self._hiding = False
        self._fade_anim.stop()
        if not self.isVisible():
            self.position_bottom_center()
            self.setWindowOpacity(0.0)
            self.show()
            self.raise_()
            self._fade_anim.setDuration(150)
            self._fade_anim.setStartValue(0.0)
            self._fade_anim.setEndValue(1.0)
            self._fade_anim.start()
        else:
            self.position_bottom_center()
            self.setWindowOpacity(1.0)
            self.raise_()

    def _on_fade_finished(self) -> None:
        if self._hiding:
            self._hiding = False
            if self._timer.isActive():
                self._timer.stop()
            self._dot.set_pulsing(False)
            self._bars.reset()
            self.hide()

    def show_pill(self) -> None:
        self.show_recording()

    def show_recording(self) -> None:
        self._auto_hide_timer.stop()
        self._mode = "recording"
        self._dot.set_color(QColor(self._palette.accent))
        self._dot.set_pulsing(False)
        self._status_label.setVisible(False)
        self._bars.set_style(self._style)
        self._bars.reset()
        self._stop_btn.setVisible(True)
        self._apply_size()
        self._ensure_visible_faded_in()
        if self._style != "minimal" and not self._timer.isActive():
            self._timer.start()
        elif self._style == "minimal" and self._timer.isActive():
            self._timer.stop()

    def show_transcribing(self, text: str = "Transcribing…") -> None:
        self._auto_hide_timer.stop()
        self._mode = "transcribing"
        self._bars.setVisible(False)
        self._bars.reset()
        self._stop_btn.setVisible(False)
        self._dot.set_color(QColor(self._palette.accent))
        self._dot.set_pulsing(True)
        self._apply_label_style("info")
        self._status_label.setText(text)
        self._status_label.setVisible(True)
        self._apply_size()
        self._ensure_visible_faded_in()
        if not self._timer.isActive():
            self._timer.start()

    def show_status(
        self, text: str, kind: str = "ok", auto_hide_ms: int = 1100
    ) -> None:
        self._auto_hide_timer.stop()
        if self._timer.isActive():
            self._timer.stop()
        self._mode = "status"
        self._bars.setVisible(False)
        self._stop_btn.setVisible(False)
        self._dot.set_pulsing(False)
        if kind == "error":
            self._dot.set_color(QColor(self._palette.error))
        elif kind == "ok":
            self._dot.set_color(QColor(self._palette.ok))
        else:
            self._dot.set_color(QColor(self._palette.text_muted))
        self._apply_label_style(kind)

        short_text = text.strip()
        if len(short_text) > 46:
            short_text = short_text[:45].rstrip() + "…"
        self._status_label.setText(short_text)
        self._status_label.setVisible(True)
        self._apply_size()
        self._ensure_visible_faded_in()
        if auto_hide_ms > 0:
            self._auto_hide_timer.start(auto_hide_ms)

    def hide_pill(self, immediate: bool = False) -> None:
        self._auto_hide_timer.stop()
        self._fade_anim.stop()
        if immediate or not self.isVisible():
            self._hiding = False
            if self._timer.isActive():
                self._timer.stop()
            self._dot.set_pulsing(False)
            self._bars.reset()
            self.hide()
            return
        self._hiding = True
        self._fade_anim.setDuration(140)
        self._fade_anim.setStartValue(self.windowOpacity())
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.start()

    def _tick(self) -> None:
        if self._mode == "transcribing":
            self._dot.step_pulse()
            return
        if self._mode == "recording" and self._style != "minimal":
            level = self._level_provider() if self._level_provider is not None else 0.0
            self._bars.push_level(level)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        radius = rect.height() / 2.0

        painter.setBrush(QColor(self._palette.surface))
        painter.setPen(QPen(QColor(self._palette.border_strong), 1.0))
        painter.drawRoundedRect(rect, radius, radius)
