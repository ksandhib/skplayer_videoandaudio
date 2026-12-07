"""Theme palettes and QSS stylesheet generator for SK Player."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class ThemePalette:
    name: str
    display_name: str
    is_dark: bool
    bg_primary: str
    bg_secondary: str
    bg_tertiary: str
    bg_elevated: str
    bg_hover: str
    border: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_pressed: str
    canvas_bg: str
    danger: str
    success: str
    warning: str
    selection_bg: str
    selection_text: str


PALETTES: Dict[str, ThemePalette] = {
    "vlc_light": ThemePalette(
        name="vlc_light",
        display_name="Classic VLC Light",
        is_dark=False,
        bg_primary="#F0F0F0",
        bg_secondary="#F5F5F5",
        bg_tertiary="#FFFFFF",
        bg_elevated="#E8E8E8",
        bg_hover="#E5F1FB",
        border="#C8C8C8",
        text_primary="#111111",
        text_secondary="#333333",
        text_muted="#666666",
        accent="#0078D4",
        accent_hover="#106EBE",
        accent_pressed="#005A9E",
        canvas_bg="#000000",
        danger="#C42B1C",
        success="#107C10",
        warning="#C57B00",
        selection_bg="#0078D4",
        selection_text="#FFFFFF",
    ),
    "obsidian": ThemePalette(
        name="obsidian",
        display_name="Dark Obsidian",
        is_dark=True,
        bg_primary="#141820",
        bg_secondary="#1B212C",
        bg_tertiary="#222936",
        bg_elevated="#283140",
        bg_hover="#313C4E",
        border="#2F3949",
        text_primary="#F0F4FA",
        text_secondary="#B8C2D4",
        text_muted="#7E8BA3",
        accent="#4EA8FF",
        accent_hover="#6EB8FF",
        accent_pressed="#2F8CEB",
        canvas_bg="#000000",
        danger="#E5534B",
        success="#3FB950",
        warning="#D29922",
        selection_bg="#264F78",
        selection_text="#FFFFFF",
    ),
    "midnight": ThemePalette(
        name="midnight",
        display_name="Midnight Slate",
        is_dark=True,
        bg_primary="#0F1419",
        bg_secondary="#151C24",
        bg_tertiary="#1C2632",
        bg_elevated="#233040",
        bg_hover="#2A394C",
        border="#273444",
        text_primary="#EBF1F6",
        text_secondary="#AFC0D1",
        text_muted="#75889C",
        accent="#38BDF8",
        accent_hover="#60CEFA",
        accent_pressed="#0284C7",
        canvas_bg="#000000",
        danger="#F87171",
        success="#4ADE80",
        warning="#FBBF24",
        selection_bg="#1E3A5F",
        selection_text="#FFFFFF",
    ),
}


def available_themes() -> list[tuple[str, str]]:
    """Return list of (theme_key, display_name)."""
    return [(key, p.display_name) for key, p in PALETTES.items()]


def get_palette(theme_name: str = "vlc_light", accent_override: str | None = None) -> ThemePalette:
    base = PALETTES.get(theme_name, PALETTES["vlc_light"])
    if accent_override and accent_override.startswith("#") and len(accent_override) in (4, 7):
        return ThemePalette(
            name=base.name,
            display_name=base.display_name,
            is_dark=base.is_dark,
            bg_primary=base.bg_primary,
            bg_secondary=base.bg_secondary,
            bg_tertiary=base.bg_tertiary,
            bg_elevated=base.bg_elevated,
            bg_hover=base.bg_hover,
            border=base.border,
            text_primary=base.text_primary,
            text_secondary=base.text_secondary,
            text_muted=base.text_muted,
            accent=accent_override,
            accent_hover=accent_override,
            accent_pressed=accent_override,
            canvas_bg=base.canvas_bg,
            danger=base.danger,
            success=base.success,
            warning=base.warning,
            selection_bg=accent_override,
            selection_text="#FFFFFF",
        )
    return base


def build_stylesheet(theme_name: str = "vlc_light", accent_override: str | None = None) -> str:
    p = get_palette(theme_name, accent_override)
    if not p.is_dark:
        return f"""
        QMainWindow, QDialog {{
            background-color: {p.bg_primary};
            color: {p.text_primary};
            font-family: "Segoe UI", Arial, sans-serif;
            font-size: 9pt;
        }}
        QWidget {{
            color: {p.text_primary};
            font-family: "Segoe UI", Arial, sans-serif;
        }}
        QMenuBar {{
            background-color: {p.bg_primary};
            color: {p.text_primary};
            border-bottom: 1px solid #D8D8D8;
            padding: 1px 2px;
        }}
        QMenuBar::item {{
            background: transparent;
            padding: 3px 8px;
            border-radius: 2px;
        }}
        QMenuBar::item:selected, QMenuBar::item:pressed {{
            background-color: {p.bg_hover};
            color: {p.text_primary};
        }}
        QMenu {{
            background-color: #FFFFFF;
            color: {p.text_primary};
            border: 1px solid #B8B8B8;
            padding: 3px 0px;
        }}
        QMenu::item {{
            padding: 5px 24px 5px 22px;
        }}
        QMenu::item:selected {{
            background-color: {p.accent};
            color: #FFFFFF;
        }}
        QMenu::item:disabled {{
            color: #999999;
        }}
        QMenu::separator {{
            height: 1px;
            background: #E0E0E0;
            margin: 3px 8px;
        }}
        QWidget#videoCanvasHost {{
            background-color: #000000;
        }}
        QWidget#vlcControlBar {{
            background-color: {p.bg_primary};
            border-top: 1px solid #D4D4D4;
        }}
        QToolButton#vlcTransportBtn, QToolButton#vlcUtilityBtn {{
            background-color: {p.bg_primary};
            border: 1px solid transparent;
            border-radius: 3px;
            padding: 2px;
        }}
        QToolButton#vlcTransportBtn:hover, QToolButton#vlcUtilityBtn:hover {{
            background-color: #E2EEF9;
            border: 1px solid #99C9EF;
        }}
        QToolButton#vlcTransportBtn:pressed, QToolButton#vlcUtilityBtn:pressed {{
            background-color: #CCE4F7;
            border: 1px solid #5AAAE6;
        }}
        QToolButton#vlcTransportBtn:checked, QToolButton#vlcUtilityBtn:checked {{
            background-color: #D7E9F7;
            border: 1px solid #76B9ED;
        }}
        QSlider#vlcSeekSlider::groove:horizontal {{
            background: #D8D8D8;
            border: 1px solid #B4B4B4;
            height: 7px;
            border-radius: 3px;
        }}
        QSlider#vlcSeekSlider::sub-page:horizontal {{
            background: #53A5E8;
            border: 1px solid #3D8ED0;
            height: 7px;
            border-radius: 3px;
        }}
        QSlider#vlcSeekSlider::handle:horizontal {{
            background: #F6F6F6;
            border: 1px solid #888888;
            width: 12px;
            height: 12px;
            margin: -4px 0;
            border-radius: 6px;
        }}
        QSlider#vlcSeekSlider::handle:horizontal:hover {{
            background: #FFFFFF;
            border: 1px solid {p.accent};
        }}
        QStatusBar {{
            background-color: {p.bg_primary};
            color: {p.text_secondary};
            border-top: 1px solid #D4D4D4;
        }}
        QStatusBar::item {{
            border: none;
        }}
        QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{
            background-color: #FFFFFF;
            color: {p.text_primary};
            border: 1px solid #BCBCBC;
            border-radius: 3px;
            padding: 4px 6px;
        }}
        QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
            border: 1px solid {p.accent};
        }}
        QPushButton {{
            background-color: #E6E6E6;
            color: {p.text_primary};
            border: 1px solid #ADADAD;
            border-radius: 3px;
            padding: 5px 12px;
        }}
        QPushButton:hover {{
            background-color: #E5F1FB;
            border-color: {p.accent};
        }}
        QPushButton:pressed {{
            background-color: #CCE4F7;
        }}
        QPushButton[accent="true"] {{
            background-color: {p.accent};
            color: #FFFFFF;
            border-color: {p.accent_pressed};
        }}
        QPushButton[accent="true"]:hover {{
            background-color: {p.accent_hover};
        }}
        QListWidget, QTreeWidget, QTableWidget {{
            background-color: #FFFFFF;
            color: {p.text_primary};
            border: 1px solid #C8C8C8;
            alternate-background-color: #F7F9FC;
            selection-background-color: {p.selection_bg};
            selection-color: {p.selection_text};
        }}
        QHeaderView::section {{
            background-color: #EFEFEF;
            color: {p.text_primary};
            border: 1px solid #D0D0D0;
            padding: 4px 6px;
        }}
        QTabWidget::pane {{
            border: 1px solid #C8C8C8;
            background-color: #F7F7F7;
        }}
        QTabBar::tab {{
            background-color: #EAEAEA;
            border: 1px solid #C8C8C8;
            padding: 6px 12px;
            margin-right: 2px;
        }}
        QTabBar::tab:selected {{
            background-color: #FFFFFF;
            border-bottom-color: #FFFFFF;
            font-weight: 600;
        }}
        QGroupBox {{
            border: 1px solid #D0D0D0;
            border-radius: 4px;
            margin-top: 8px;
            padding-top: 10px;
            font-weight: 600;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 4px;
        }}
        QScrollBar:vertical {{
            background: #F0F0F0;
            width: 10px;
        }}
        QScrollBar::handle:vertical {{
            background: #C0C0C0;
            border-radius: 4px;
            min-height: 24px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: #989898;
        }}
        """

    return f"""
    QMainWindow, QDialog {{
        background-color: {p.bg_primary};
        color: {p.text_primary};
        font-family: "Segoe UI", Arial, sans-serif;
        font-size: 9.5pt;
    }}
    QWidget {{
        color: {p.text_primary};
        font-family: "Segoe UI", Arial, sans-serif;
    }}
    QMenuBar {{
        background-color: {p.bg_secondary};
        color: {p.text_primary};
        border-bottom: 1px solid {p.border};
    }}
    QMenuBar::item {{
        padding: 4px 8px;
    }}
    QMenuBar::item:selected {{
        background-color: {p.bg_hover};
    }}
    QMenu {{
        background-color: {p.bg_elevated};
        color: {p.text_primary};
        border: 1px solid {p.border};
    }}
    QMenu::item {{
        padding: 5px 24px 5px 22px;
    }}
    QMenu::item:selected {{
        background-color: {p.accent};
        color: #FFFFFF;
    }}
    QWidget#videoCanvasHost {{
        background-color: #000000;
    }}
    QWidget#vlcControlBar {{
        background-color: {p.bg_secondary};
        border-top: 1px solid {p.border};
    }}
    QToolButton#vlcTransportBtn, QToolButton#vlcUtilityBtn {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 3px;
        padding: 2px;
    }}
    QToolButton#vlcTransportBtn:hover, QToolButton#vlcUtilityBtn:hover {{
        background-color: {p.bg_hover};
        border: 1px solid {p.border};
    }}
    QToolButton#vlcTransportBtn:checked, QToolButton#vlcUtilityBtn:checked {{
        background-color: {p.selection_bg};
        border: 1px solid {p.accent};
    }}
    QSlider#vlcSeekSlider::groove:horizontal {{
        background: {p.bg_elevated};
        height: 7px;
        border-radius: 3px;
    }}
    QSlider#vlcSeekSlider::sub-page:horizontal {{
        background: {p.accent};
        height: 7px;
        border-radius: 3px;
    }}
    QSlider#vlcSeekSlider::handle:horizontal {{
        background: #F4F7FC;
        border: 1px solid {p.accent};
        width: 12px;
        height: 12px;
        margin: -3px 0;
        border-radius: 6px;
    }}
    QStatusBar {{
        background-color: {p.bg_secondary};
        color: {p.text_secondary};
        border-top: 1px solid {p.border};
    }}
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{
        background-color: {p.bg_tertiary};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 4px;
        padding: 4px 6px;
    }}
    QPushButton {{
        background-color: {p.bg_elevated};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 4px;
        padding: 5px 12px;
    }}
    QPushButton:hover {{
        background-color: {p.bg_hover};
        border-color: {p.accent};
    }}
    QPushButton[accent="true"] {{
        background-color: {p.accent};
        color: #FFFFFF;
        border-color: {p.accent};
    }}
    QListWidget, QTreeWidget, QTableWidget {{
        background-color: {p.bg_secondary};
        color: {p.text_primary};
        border: 1px solid {p.border};
        selection-background-color: {p.selection_bg};
        selection-color: {p.selection_text};
    }}
    QTabWidget::pane {{
        border: 1px solid {p.border};
        background-color: {p.bg_secondary};
    }}
    QTabBar::tab {{
        background-color: {p.bg_tertiary};
        border: 1px solid {p.border};
        padding: 6px 12px;
    }}
    QTabBar::tab:selected {{
        background-color: {p.bg_secondary};
        border-bottom-color: {p.accent};
    }}
    """
