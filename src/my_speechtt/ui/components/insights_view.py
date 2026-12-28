from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from my_speechtt.ui.history_store import TranscriptEntry
from my_speechtt.ui.theme import ThemePalette, Typography


@dataclass(frozen=True)
class DailyCount:
    day: date
    label: str
    words: int


@dataclass(frozen=True)
class InsightsSummary:
    total_words: int
    today_words: int
    total_dictations: int
    avg_words: float
    longest_words: int
    longest_date: str
    streak_days: int
    est_minutes_saved: float
    last_7_days: list[DailyCount]


def _entry_date(entry: TranscriptEntry) -> date | None:
    try:
        return datetime.fromisoformat(entry.timestamp).date()
    except ValueError:
        return None


def compute_insights(
    entries: list[TranscriptEntry],
    today: date | None = None,
) -> InsightsSummary:
    today = today or date.today()
    total_words = 0
    today_words = 0
    longest_words = 0
    longest_date = ""
    daily_totals: dict[date, int] = {}

    for entry in entries:
        wc = len(entry.text.split())
        total_words += wc
        d = _entry_date(entry)
        if d is not None:
            daily_totals[d] = daily_totals.get(d, 0) + wc
            if d == today:
                today_words += wc
        if wc > longest_words:
            longest_words = wc
            longest_date = d.strftime("%b %d") if d is not None else ""

    total_dictations = len(entries)
    avg_words = (total_words / total_dictations) if total_dictations else 0.0

    # Consecutive-day streak ending today (or yesterday if nothing spoken yet today)
    streak = 0
    cursor = today if daily_totals.get(today, 0) > 0 else today - timedelta(days=1)
    while daily_totals.get(cursor, 0) > 0:
        streak += 1
        cursor -= timedelta(days=1)

    last_7: list[DailyCount] = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        label = "Today" if offset == 0 else d.strftime("%a")
        last_7.append(DailyCount(day=d, label=label, words=daily_totals.get(d, 0)))

    # Conservative estimate assuming 40 WPM typing speed
    est_minutes_saved = total_words / 40.0

    return InsightsSummary(
        total_words=total_words,
        today_words=today_words,
        total_dictations=total_dictations,
        avg_words=avg_words,
        longest_words=longest_words,
        longest_date=longest_date,
        streak_days=streak,
        est_minutes_saved=est_minutes_saved,
        last_7_days=last_7,
    )


class DailyBarChart(QWidget):
    """Minimal 7-day vertical bar chart matching the editorial theme."""

    def __init__(self, palette: ThemePalette, typo: Typography, parent: QWidget | None = None):
        super().__init__(parent)
        self._palette = palette
        self._typo = typo
        self._data: list[DailyCount] = []
        self._progress = 1.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(320)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)
        self.setMinimumHeight(112)

    def _on_anim_value(self, value) -> None:
        self._progress = float(value)
        self.update()

    def animate_in(self) -> None:
        if not self._data:
            return
        self._anim.stop()
        self._progress = 0.0
        self._anim.start()

    def set_theme(self, palette: ThemePalette, typo: Typography) -> None:
        self._palette = palette
        self._typo = typo
        self.update()

    def set_data(self, data: list[DailyCount]) -> None:
        self._data = list(data)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self._data:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        top_pad = 24
        bottom_pad = 26
        chart_h = max(20, h - top_pad - bottom_pad)
        n = len(self._data)
        col_w = w / n
        bar_w = min(38.0, col_w * 0.52)
        max_words = max((d.words for d in self._data), default=0)

        p = self._palette
        track_color = QColor(p.surface_subtle)
        bar_color = QColor(p.border_strong)
        today_color = QColor(p.accent)
        label_color = QColor(p.text_muted)
        today_label_color = QColor(p.text)
        value_color = QColor(p.text_secondary)

        mono_font = QFont(self._typo.mono, 9)
        sans_font = QFont(self._typo.sans, 9)
        sans_bold = QFont(self._typo.sans, 9)
        sans_bold.setWeight(QFont.Weight.DemiBold)

        # Baseline hairline
        painter.setPen(QColor(p.border))
        baseline_y = top_pad + chart_h
        painter.drawLine(0, baseline_y, w, baseline_y)

        for i, item in enumerate(self._data):
            x = i * col_w + (col_w - bar_w) / 2.0
            is_today = i == n - 1

            # Subtle full-height track
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(track_color)
            painter.drawRoundedRect(QRectF(x, top_pad, bar_w, chart_h - 1), 4, 4)

            if max_words > 0 and item.words > 0:
                bh = max(4.0, (item.words / max_words) * (chart_h - 1) * self._progress)
                by = baseline_y - bh - 1
                painter.setBrush(today_color if is_today else bar_color)
                painter.drawRoundedRect(QRectF(x, by, bar_w, bh), 4, 4)

                # Value above bar
                painter.setFont(mono_font)
                painter.setPen(today_label_color if is_today else value_color)
                painter.drawText(
                    QRectF(i * col_w, 2, col_w, top_pad - 6),
                    Qt.AlignmentFlag.AlignCenter,
                    str(item.words),
                )

            # Day label
            painter.setFont(sans_bold if is_today else sans_font)
            painter.setPen(today_label_color if is_today else label_color)
            painter.drawText(
                QRectF(i * col_w, baseline_y + 6, col_w, bottom_pad - 6),
                Qt.AlignmentFlag.AlignCenter,
                item.label,
            )


class _StatCard(QFrame):
    def __init__(self, label: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("panelCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 11, 16, 11)
        layout.setSpacing(2)

        self._label = QLabel(label)
        self._label.setObjectName("fieldLabel")
        self._value = QLabel("0")
        self._value.setObjectName("statValue")
        self._sub = QLabel("")
        self._sub.setObjectName("helperText")

        layout.addWidget(self._label)
        layout.addWidget(self._value)
        layout.addWidget(self._sub)
        layout.addStretch()

    def set_values(self, value: str, sub: str = "") -> None:
        self._value.setText(value)
        self._sub.setText(sub)
        self._sub.setVisible(bool(sub))


def _format_minutes(minutes: float) -> str:
    if minutes < 1:
        return "< 1 min"
    if minutes < 60:
        return f"~{int(round(minutes))} min"
    hours = minutes / 60.0
    return f"~{hours:.1f} hr"


class InsightsView(QWidget):
    def __init__(
        self,
        palette: ThemePalette,
        typo: Typography,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 16, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        self._layout = QVBoxLayout(content)
        self._layout.setContentsMargins(0, 0, 4, 8)
        self._layout.setSpacing(12)

        # Empty state
        self.empty_label = QLabel(
            "Start dictating to see your word counts and activity."
        )
        self.empty_label.setObjectName("emptyState")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._layout.addWidget(self.empty_label)

        # Main stats container
        self._body = QWidget()
        body_layout = QVBoxLayout(self._body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(12)

        # 2x2 summary grid
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)

        self.total_words_card = _StatCard("Total words")
        self.today_words_card = _StatCard("Spoken today")
        self.dictations_card = _StatCard("Dictations")
        self.avg_words_card = _StatCard("Average length")

        grid.addWidget(self.total_words_card, 0, 0)
        grid.addWidget(self.today_words_card, 0, 1)
        grid.addWidget(self.dictations_card, 1, 0)
        grid.addWidget(self.avg_words_card, 1, 1)
        body_layout.addLayout(grid)

        # 7-day activity card
        chart_card = QFrame()
        chart_card.setObjectName("panelCard")
        chart_layout = QVBoxLayout(chart_card)
        chart_layout.setContentsMargins(16, 12, 16, 10)
        chart_layout.setSpacing(6)

        c_header = QHBoxLayout()
        c_title = QLabel("Last 7 days")
        c_title.setObjectName("sectionTitle")
        c_header.addWidget(c_title)
        c_header.addStretch()
        self.chart_subtitle = QLabel("Words per day")
        self.chart_subtitle.setObjectName("helperText")
        c_header.addWidget(self.chart_subtitle)
        chart_layout.addLayout(c_header)

        self.chart = DailyBarChart(palette, typo)
        chart_layout.addWidget(self.chart)
        body_layout.addWidget(chart_card)

        # Highlights card
        notes_card = QFrame()
        notes_card.setObjectName("panelCard")
        notes_layout = QGridLayout(notes_card)
        notes_layout.setContentsMargins(16, 11, 16, 11)
        notes_layout.setHorizontalSpacing(18)
        notes_layout.setVerticalSpacing(5)

        self._streak_val = QLabel("—")
        self._streak_val.setObjectName("monoText")
        self._longest_val = QLabel("—")
        self._longest_val.setObjectName("monoText")
        self._saved_val = QLabel("—")
        self._saved_val.setObjectName("monoText")

        for row, (label, widget) in enumerate(
            (
                ("Current streak", self._streak_val),
                ("Longest dictation", self._longest_val),
                ("Est. time saved", self._saved_val),
            )
        ):
            k_lbl = QLabel(label)
            k_lbl.setObjectName("fieldLabel")
            notes_layout.addWidget(k_lbl, row, 0)
            notes_layout.addWidget(widget, row, 1)
        notes_layout.setColumnStretch(1, 1)

        note_hint = QLabel("Based on saved history (up to 200 entries) · time saved assumes 40 WPM typing.")
        note_hint.setObjectName("helperText")
        note_hint.setWordWrap(True)
        notes_layout.addWidget(note_hint, 3, 0, 1, 2)

        body_layout.addWidget(notes_card)
        self._layout.addWidget(self._body)
        self._layout.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll, stretch=1)

    def set_theme(self, palette: ThemePalette, typo: Typography) -> None:
        self.chart.set_theme(palette, typo)

    def animate_in(self) -> None:
        self.chart.animate_in()

    def update_entries(self, entries: list[TranscriptEntry]) -> None:
        has_entries = len(entries) > 0
        self.empty_label.setVisible(not has_entries)
        self._body.setVisible(has_entries)
        if not has_entries:
            return

        summary = compute_insights(entries)

        self.total_words_card.set_values(f"{summary.total_words:,}", "all saved entries")
        self.today_words_card.set_values(f"{summary.today_words:,}", "so far today")
        self.dictations_card.set_values(f"{summary.total_dictations:,}", "total sessions")
        avg_text = f"{summary.avg_words:.0f}" if summary.avg_words >= 10 else f"{summary.avg_words:.1f}"
        self.avg_words_card.set_values(avg_text, "words / dictation")

        week_total = sum(d.words for d in summary.last_7_days)
        self.chart_subtitle.setText(f"{week_total:,} words this week")
        self.chart.set_data(summary.last_7_days)

        streak_unit = "day" if summary.streak_days == 1 else "days"
        self._streak_val.setText(f"{summary.streak_days} {streak_unit}")
        longest_suffix = f" ({summary.longest_date})" if summary.longest_date else ""
        self._longest_val.setText(f"{summary.longest_words:,} words{longest_suffix}")
        self._saved_val.setText(_format_minutes(summary.est_minutes_saved))
