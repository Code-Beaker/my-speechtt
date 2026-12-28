from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg: str
    surface: str
    surface_subtle: str
    border: str
    border_strong: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_soft: str
    accent_text: str
    ok: str
    error: str


LIGHT_PALETTE = ThemePalette(
    name="light",
    bg="#F7F5F0",
    surface="#FFFFFF",
    surface_subtle="#EFECE6",
    border="#E2DDD3",
    border_strong="#CEC7B9",
    text="#1C1B18",
    text_secondary="#59544C",
    text_muted="#867F74",
    accent="#B85239",
    accent_hover="#A2462F",
    accent_soft="#F5E7E3",
    accent_text="#FFFFFF",
    ok="#3B6E5C",
    error="#B43C2E",
)

DARK_PALETTE = ThemePalette(
    name="dark",
    bg="#151513",
    surface="#1E1D1A",
    surface_subtle="#272622",
    border="#302E29",
    border_strong="#444038",
    text="#EAE6DF",
    text_secondary="#A8A196",
    text_muted="#746E64",
    accent="#D47259",
    accent_hover="#DC826B",
    accent_soft="#31221E",
    accent_text="#151513",
    ok="#69A890",
    error="#E07567",
)


def _pick_font(candidates: list[str], fallback: str) -> str:
    available = set(QFontDatabase.families())
    for name in candidates:
        if name in available:
            return name
    return fallback


class Typography:
    """Resolved serif, sans-serif, and monospace font families for this system."""

    def __init__(self) -> None:
        self.serif_display = _pick_font(
            ["Noto Serif Display", "Noto Serif", "Bitstream Charter", "Liberation Serif"],
            "serif",
        )
        self.serif_body = _pick_font(
            ["Noto Serif", "Bitstream Charter", "Liberation Serif", "DejaVu Serif"],
            "serif",
        )
        self.sans = _pick_font(
            ["Inter 18pt", "Geist", "Noto Sans", "Liberation Sans"],
            "sans-serif",
        )
        self.mono = _pick_font(
            ["JetBrains Mono", "Fira Code", "Source Code Pro", "Liberation Mono"],
            "monospace",
        )


def resolve_palette(theme_mode: str) -> ThemePalette:
    mode = (theme_mode or "system").lower()
    if mode == "dark":
        return DARK_PALETTE
    if mode == "light":
        return LIGHT_PALETTE

    app = QApplication.instance()
    if app is not None:
        try:
            scheme = app.styleHints().colorScheme()
            if scheme == Qt.ColorScheme.Dark:
                return DARK_PALETTE
            if scheme == Qt.ColorScheme.Light:
                return LIGHT_PALETTE
        except AttributeError:
            pass
        bg = app.palette().color(QPalette.ColorRole.Window)
        if bg.lightness() < 128:
            return DARK_PALETTE
    return LIGHT_PALETTE


def apply_app_font(app: QApplication, typography: Typography) -> None:
    font = QFont(typography.sans, 10)
    app.setFont(font)


def build_stylesheet(palette: ThemePalette, typo: Typography) -> str:
    p = palette
    return f"""
    QWidget {{
        background-color: {p.bg};
        color: {p.text};
        font-family: "{typo.sans}";
        font-size: 13px;
    }}

    QMainWindow, QWidget#rootShell {{
        background-color: {p.bg};
    }}

    /* Top Header */
    QLabel#appTitle {{
        font-family: "{typo.serif_display}";
        font-size: 24px;
        font-weight: 500;
        color: {p.text};
        background: transparent;
        letter-spacing: -0.3px;
    }}

    QLabel#statusLabel {{
        font-family: "{typo.sans}";
        font-size: 12px;
        color: {p.text_secondary};
        background: transparent;
    }}

    QPushButton#themeToggle {{
        background-color: transparent;
        color: {p.text_secondary};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 12px;
        font-weight: 500;
    }}
    QPushButton#themeToggle:hover {{
        background-color: {p.surface_subtle};
        color: {p.text};
        border-color: {p.border_strong};
    }}

    /* Navigation underline bar */
    QWidget#navBar {{
        background: transparent;
        border-bottom: 1px solid {p.border};
    }}

    QPushButton[navTab="true"] {{
        background: transparent;
        color: {p.text_secondary};
        border: none;
        border-bottom: 2px solid transparent;
        padding: 8px 2px 10px 2px;
        margin-right: 22px;
        font-size: 13px;
        font-weight: 500;
    }}
    QPushButton[navTab="true"]:hover {{
        color: {p.text};
    }}
    QPushButton[navTab="true"]:checked {{
        color: {p.text};
        border-bottom: 2px solid {p.accent};
    }}

    /* Section typography */
    QLabel#sectionTitle {{
        font-family: "{typo.serif_body}";
        font-size: 16px;
        font-weight: 500;
        color: {p.text};
        background: transparent;
    }}

    QLabel#statValue {{
        font-family: "{typo.serif_display}";
        font-size: 32px;
        font-weight: 500;
        color: {p.text};
        background: transparent;
    }}

    QLabel#setupTitle {{
        font-family: "{typo.serif_display}";
        font-size: 26px;
        font-weight: 500;
        color: {p.text};
        background: transparent;
    }}

    QLabel#modelCardTitle {{
        font-family: "{typo.serif_body}";
        font-size: 14px;
        font-weight: 600;
        color: {p.text};
        background: transparent;
    }}

    QLabel#tagAccent {{
        font-family: "{typo.sans}";
        font-size: 10px;
        font-weight: 600;
        color: {p.accent};
        background-color: {p.accent_soft};
        border-radius: 4px;
        padding: 2px 6px;
    }}

    QLabel#tagOk {{
        font-family: "{typo.sans}";
        font-size: 10px;
        font-weight: 600;
        color: {p.ok};
        background: transparent;
        border: 1px solid {p.ok};
        border-radius: 4px;
        padding: 1px 6px;
    }}

    QFrame#modelChoiceCard {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 8px;
    }}
    QFrame#modelChoiceCard:hover {{
        background-color: {p.surface_subtle};
        border-color: {p.border_strong};
    }}
    QFrame#modelChoiceCard[selected="true"] {{
        background-color: {p.accent_soft};
        border: 1px solid {p.accent};
    }}

    QFrame#modelManageRow {{
        background-color: {p.bg};
        border: 1px solid {p.border};
        border-radius: 6px;
    }}

    QLabel#fieldLabel {{
        font-family: "{typo.sans}";
        font-size: 12px;
        font-weight: 600;
        color: {p.text_secondary};
        background: transparent;
        letter-spacing: 0.2px;
    }}

    QLabel#helperText {{
        font-family: "{typo.sans}";
        font-size: 12px;
        color: {p.text_muted};
        background: transparent;
    }}

    QLabel#emptyState {{
        font-family: "{typo.serif_body}";
        font-style: italic;
        font-size: 15px;
        color: {p.text_muted};
        background: transparent;
        padding: 36px 12px;
    }}

    QLabel#monoText {{
        font-family: "{typo.mono}";
        font-size: 11px;
        color: {p.text_secondary};
        background: transparent;
    }}

    /* Primary record button */
    QPushButton#recordButton {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border_strong};
        border-radius: 8px;
        padding: 16px 24px;
        font-family: "{typo.sans}";
        font-size: 14px;
        font-weight: 600;
    }}
    QPushButton#recordButton:hover {{
        background-color: {p.surface_subtle};
        border-color: {p.text_secondary};
    }}
    QPushButton#recordButton:disabled {{
        color: {p.text_muted};
        border-color: {p.border};
        background-color: {p.surface_subtle};
    }}
    QPushButton#recordButton[recording="true"] {{
        background-color: {p.accent_soft};
        color: {p.accent};
        border: 1px solid {p.accent};
    }}

    /* Secondary / Primary action buttons */
    QPushButton#primaryButton {{
        background-color: {p.text};
        color: {p.bg};
        border: 1px solid {p.text};
        border-radius: 6px;
        padding: 7px 16px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#primaryButton:hover {{
        background-color: {p.text_secondary};
        border-color: {p.text_secondary};
    }}
    QPushButton#primaryButton:disabled {{
        background-color: {p.surface_subtle};
        color: {p.text_muted};
        border-color: {p.border};
    }}

    QPushButton#secondaryButton {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 6px 12px;
        font-size: 12px;
        font-weight: 500;
    }}
    QPushButton#secondaryButton:hover {{
        background-color: {p.surface_subtle};
        border-color: {p.border_strong};
    }}
    QPushButton#secondaryButton:disabled {{
        color: {p.text_muted};
    }}

    QPushButton#ghostButton {{
        background-color: transparent;
        color: {p.text_secondary};
        border: none;
        border-radius: 5px;
        padding: 4px 8px;
        font-size: 12px;
        font-weight: 500;
    }}
    QPushButton#ghostButton:hover {{
        background-color: {p.surface_subtle};
        color: {p.text};
    }}

    /* Segmented selector (Theme) */
    QPushButton[segment="true"] {{
        background-color: {p.surface};
        color: {p.text_secondary};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 6px 16px;
        font-size: 12px;
        font-weight: 500;
    }}
    QPushButton[segment="true"]:hover {{
        background-color: {p.surface_subtle};
        color: {p.text};
    }}
    QPushButton[segment="true"]:checked {{
        background-color: {p.text};
        color: {p.bg};
        border-color: {p.text};
    }}

    /* Transcript card */
    QFrame#transcriptCard {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 8px;
    }}
    QLabel#transcriptText {{
        font-family: "{typo.serif_body}";
        font-size: 15px;
        line-height: 1.5;
        color: {p.text};
        background: transparent;
    }}
    QLabel#transcriptMeta {{
        font-family: "{typo.mono}";
        font-size: 11px;
        color: {p.text_muted};
        background: transparent;
    }}
    QPushButton#copyButton {{
        background-color: transparent;
        color: {p.text_secondary};
        border: 1px solid {p.border};
        border-radius: 5px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 500;
    }}
    QPushButton#copyButton:hover {{
        background-color: {p.surface_subtle};
        color: {p.text};
        border-color: {p.border_strong};
    }}
    QPushButton#copyButton[copied="true"] {{
        color: {p.ok};
        border-color: {p.ok};
    }}

    /* Surfaces / Settings cards */
    QFrame#panelCard {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 8px;
    }}

    QFrame#hairline {{
        background-color: {p.border};
        max-height: 1px;
        min-height: 1px;
        border: none;
    }}

    /* Inputs */
    QPlainTextEdit, QLineEdit {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 8px 10px;
        selection-background-color: {p.accent_soft};
        selection-color: {p.text};
    }}
    QPlainTextEdit:focus, QLineEdit:focus {{
        border-color: {p.accent};
    }}
    QPlainTextEdit:disabled, QLineEdit:disabled {{
        background-color: {p.surface_subtle};
        color: {p.text_muted};
        border-color: {p.border};
    }}

    QComboBox {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 7px 12px;
        min-height: 20px;
    }}
    QComboBox:hover {{
        border-color: {p.border_strong};
    }}
    QComboBox:focus {{
        border-color: {p.accent};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 26px;
        border: none;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border_strong};
        selection-background-color: {p.surface_subtle};
        selection-color: {p.text};
        outline: none;
        padding: 4px;
    }}

    /* Replacements table */
    QTableWidget {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 6px;
        gridline-color: {p.border};
        selection-background-color: {p.surface_subtle};
        selection-color: {p.text};
    }}
    QHeaderView::section {{
        background-color: {p.surface_subtle};
        color: {p.text_secondary};
        border: none;
        border-bottom: 1px solid {p.border};
        padding: 6px 10px;
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
    }}
    QTableCornerButton::section {{
        background-color: {p.surface_subtle};
        border: none;
    }}

    /* Scroll area */
    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {p.border_strong};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p.text_muted};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        height: 0px;
    }}

    /* Tray menu */
    QMenu {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border_strong};
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 20px;
        border-radius: 4px;
    }}
    QMenu::item:selected {{
        background-color: {p.surface_subtle};
    }}
    """


def status_dot_color(state: str, palette: ThemePalette) -> QColor:
    if state == "recording":
        return QColor(palette.accent)
    if state == "ready":
        return QColor(palette.ok)
    if state == "error":
        return QColor(palette.error)
    return QColor(palette.text_muted)
