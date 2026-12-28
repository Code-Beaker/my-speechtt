from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

from my_speechtt.ui.theme import ThemePalette


def fade_in(widget: QWidget, duration: int = 170) -> QPropertyAnimation:
    """Run a lightweight one-shot opacity fade-in and detach the effect when done."""
    existing = getattr(widget, "_active_fade_anim", None)
    if existing is not None:
        existing.stop()

    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.45)
    widget.setGraphicsEffect(effect)

    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.45)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _cleanup() -> None:
        # Removing the effect avoids persistent offscreen layer overhead when idle.
        if widget.graphicsEffect() is effect:
            widget.setGraphicsEffect(None)
        if getattr(widget, "_active_fade_anim", None) is anim:
            widget._active_fade_anim = None

    anim.finished.connect(_cleanup)
    widget._active_fade_anim = anim  # type: ignore[attr-defined]
    anim.start()
    return anim


class ThinProgressBar(QWidget):
    """Minimal 2px sliding terracotta progress line active only while loading/downloading."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None):
        super().__init__(parent)
        self._palette = palette
        self._pos = -0.35
        self._active = False
        self.setFixedHeight(3)

        self._timer = QTimer(self)
        self._timer.setInterval(24)  # ~40 FPS only while actively loading
        self._timer.timeout.connect(self._tick)
        self.setVisible(False)

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def start(self) -> None:
        self._active = True
        self._pos = -0.35
        self.setVisible(True)
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def stop(self) -> None:
        self._active = False
        if self._timer.isActive():
            self._timer.stop()
        self.setVisible(False)

    def is_running(self) -> bool:
        return self._timer.isActive()

    def hideEvent(self, event) -> None:
        if self._timer.isActive():
            self._timer.stop()
        super().hideEvent(event)

    def _tick(self) -> None:
        self._pos += 0.032
        if self._pos > 1.15:
            self._pos = -0.35
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self._active:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        w = float(self.width())
        h = float(self.height())
        painter.setBrush(QColor(self._palette.border))
        painter.drawRoundedRect(QRectF(0, 0, w, h), h / 2.0, h / 2.0)

        seg_w = max(40.0, w * 0.30)
        x = self._pos * w
        painter.setBrush(QColor(self._palette.accent))
        painter.drawRoundedRect(QRectF(x, 0, seg_w, h), h / 2.0, h / 2.0)
