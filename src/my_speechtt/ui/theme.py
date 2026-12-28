from __future__ import annotations

from dataclasses import dataclass, replace
import re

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

# Curated muted editorial accent presets: id -> (label, light tuple, dark tuple)
# Tuple format: (accent, accent_hover, accent_soft)
ACCENT_PRESETS: dict[str, tuple[str, tuple[str, str, str], tuple[str, str, str]]] = {
    "terracotta": ("Terracotta", ("#B85239", "#A2462F", "#F5E7E3"), ("#D47259", "#DC826B", "#31221E")),
    "forest": ("Forest", ("#3B6E5C", "#305B4C", "#E4EFEA"), ("#62A48C", "#74B29B", "#1F2E28")),
    "slate": ("Slate Blue", ("#3D5A80", "#324A6A", "#E5ECF4"), ("#769BC7", "#88AAD2", "#202A36")),
    "amber": ("Amber", ("#A66D2E", "#8E5C25", "#F5ECDF"), ("#D49E5A", "#DEAE70", "#30271B")),
    "plum": ("Plum", ("#7A465C", "#663A4C", "#F2E6EC"), ("#B57891", "#C28BA1", "#2D2127")),
}

FONT_SCALE_OFFSETS: dict[str, int] = {
    "small": -1,
    "medium": 0,
    "large": 2,
}


def _pick_font(candidates: list[str], fallback: str) -> str:
    available = set(QFontDatabase.families())
    for name in candidates:
        if name in available:
            return name
    return fallback


class Typography:
    """Resolved serif, sans-serif, and monospace font families for this system."""

    def __init__(self, mode: str = "editorial", system_family: str | None = None) -> None:
        self.mode = mode if mode in ("editorial", "system") else "editorial"
        self.mono = _pick_font(
            ["JetBrains Mono", "Fira Code", "Source Code Pro", "Liberation Mono"],
            "monospace",
        )
        if self.mode == "system":
            if not system_family:
                app = QApplication.instance()
                if app is not None:
                    system_family = app.font().family()
            sys_font = system_family or "sans-serif"
            self.serif_display = sys_font
            self.serif_body = sys_font
            self.sans = sys_font
        else:
            self.serif_display = _pick_font(
                [
                    "Playfair Display",
                    "Noto Serif Display",
                    "Noto Serif",
                    "Bitstream Charter",
                    "Liberation Serif",
                ],
                "serif",
            )
            self.serif_body = _pick_font(
                [
                    "Playfair Display",
                    "Noto Serif",
                    "Bitstream Charter",
                    "Liberation Serif",
                    "DejaVu Serif",
                ],
                "serif",
            )
            self.sans = _pick_font(
                [
                    "Google Sans Flex",
                    "Inter 18pt",
                    "Geist",
                    "Noto Sans",
                    "Liberation Sans",
                ],
                "sans-serif",
            )

    def summary(self) -> str:
        if self.mode == "system":
            return f"System default ({self.sans})"
        return f"{self.serif_display} + {self.sans}"


def resolve_palette(theme_mode: str, accent_color: str = "terracotta") -> ThemePalette:
    mode = (theme_mode or "system").lower()
    base = LIGHT_PALETTE
    if mode == "dark":
        base = DARK_PALETTE
    elif mode == "light":
        base = LIGHT_PALETTE
    else:
        app = QApplication.instance()
        if app is not None:
            resolved = False
            try:
                scheme = app.styleHints().colorScheme()
                if scheme == Qt.ColorScheme.Dark:
                    base = DARK_PALETTE
                    resolved = True
                elif scheme == Qt.ColorScheme.Light:
                    base = LIGHT_PALETTE
                    resolved = True
            except AttributeError:
                pass
            if not resolved:
                bg = app.palette().color(QPalette.ColorRole.Window)
                if bg.lightness() < 128:
                    base = DARK_PALETTE

    preset = ACCENT_PRESETS.get(accent_color) or ACCENT_PRESETS["terracotta"]
    accent, accent_hover, accent_soft = preset[2] if base.name == "dark" else preset[1]
    return replace(
        base,
        accent=accent,
        accent_hover=accent_hover,
        accent_soft=accent_soft,
    )


def apply_app_font(
    app: QApplication, typography: Typography, font_scale: str = "medium"
) -> None:
    offset = FONT_SCALE_OFFSETS.get(font_scale, 0)
    font = QFont(typography.sans, max(8, 10 + offset))
    app.setFont(font)


def _scale_font_sizes(qss: str, offset: int) -> str:
    if offset == 0:
        return qss

    def _replace(match: re.Match[str]) -> str:
        size = int(match.group(1))
        return f"font-size: {max(10, size + offset)}px;"

    return re.sub(r"font-size:\s*(\d+)px;", _replace, qss)


def build_stylesheet(
    palette: ThemePalette, typo: Typography, font_scale: str = "medium"
) -> str:
    p = palette
    offset = FONT_SCALE_OFFSETS.get(font_scale, 0)
    qss = f"""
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
    return _scale_font_sizes(qss, offset)


def status_dot_color(state: str, palette: ThemePalette) -> QColor:
    if state == "recording":
        return QColor(palette.accent)
    if state == "ready":
        return QColor(palette.ok)
    if state == "error":
        return QColor(palette.error)
    return QColor(palette.text_muted)
