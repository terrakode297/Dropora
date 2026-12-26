# -*- coding: utf-8 -*-
"""
Central design tokens for Dropora.

Every color, radius, font size and translucent surface used by the stylesheet comes
from ``resolve_tokens``. Theme files live in ``assets/themes/*.json``. A user file
named ``theme.json`` in the data folder (KnifeLemon/Filee format) appears as an
extra theme. Strictly Python 3.8 compatible.
"""

import json
import os

from PyQt5 import QtCore, QtGui, QtWidgets

from . import win7_compat as wc
from .win7_compat import contrast_ratio, contrast_text, readable_color

USER_THEME = "theme.json"
MOTION_MS = 200          # standard transition, within 150-250 ms
RADIUS_FIELD = 9
MIN_CONTRAST = 4.5       # WCAG AA for normal text

# Gallery sections in display order: key -> (Indonesian, English).
GROUPS = {
    "modern": ("Modern & Kaca", "Modern & Glass"),
    "neon": ("Neon & Cyber", "Neon & Cyber"),
    "system": ("Windows, macOS & Linux", "Windows, macOS & Linux"),
    "hero": ("Superhero", "Superhero"),
    "anime": ("Gaya Anime", "Anime Style"),
    "elegant": ("Elegan", "Elegant"),
    "nature": ("Alam", "Nature"),
    "season": ("Suasana & Musim", "Moods & Seasons"),
    "classic": ("Editor Populer", "Popular Editors"),
    "custom": ("Kustom", "Custom"),
}

_LEGACY_LABELS = {
    "filee_soft.json": ("Dropora Soft", "Palet lembut asli Dropora", "Original Dropora soft palette"),
    "catppuccin.json": ("Catppuccin", "Pastel Mocha / Latte", "Mocha / Latte pastels"),
    "nord.json": ("Nord", "Biru Arktik tenang", "Calm Arctic blue"),
    "dracula.json": ("Dracula", "Gelap kontras tinggi", "High-contrast dark"),
    "monokai.json": ("Monokai", "Klasik editor hangat", "Warm classic editor"),
}


def list_themes(lang="id"):
    """Return ``[(file name, title, description, group)]`` in display order."""
    folder = wc.get_resource_path(os.path.join("assets", "themes"))
    themes = []
    for name in (os.listdir(folder) if os.path.isdir(folder) else []):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, name), "r", encoding="utf-8") as stream:
                data = json.load(stream)
        except (OSError, ValueError):
            continue
        label = (data.get("label") or {}).get("en" if lang == "en" else "id")
        if label:
            title, desc = label
        elif name in _LEGACY_LABELS:
            title = _LEGACY_LABELS[name][0]
            desc = _LEGACY_LABELS[name][2 if lang == "en" else 1]
        else:
            title = str(data.get("name") or name[:-5])
            desc = "Custom color theme" if lang == "en" else "Tema warna kustom"
        group = data.get("group") if data.get("group") in GROUPS else "classic"
        themes.append((data.get("order", 50), title.lower(), name, title, desc, group))
    result = [(name, title, desc, group) for _o, _t, name, title, desc, group in sorted(themes)]
    if os.path.isfile(os.path.join(wc.DATA_DIR, USER_THEME)):
        result.append((USER_THEME, "theme.json",
                       "Your custom palette" if lang == "en" else "Palet buatan Anda", "custom"))
    return result


def mix(over, under, alpha):
    """Composite one #RRGGBB color over another."""
    a, b = wc._rgb(over), wc._rgb(under)
    return "#{:02X}{:02X}{:02X}".format(*(int(round(x * alpha + y * (1 - alpha))) for x, y in zip(a, b)))


def _rgba(hex_color, alpha):
    r, g, b = wc._rgb(hex_color)
    return "rgba({0}, {1}, {2}, {3})".format(r, g, b, int(round(max(0.0, min(1.0, alpha)) * 255)))


def _argb(value):
    color = QtGui.QColor(value)
    return "rgba({0}, {1}, {2}, {3})".format(color.red(), color.green(), color.blue(), color.alpha())


_extremes_cache = {}


def ambient_extremes(palette):
    """Darkest and lightest colors that the moving backdrop can show behind a panel."""
    from .glass import DRIFT_PHASES, ambient_image
    key = (palette["page"], tuple(palette.get("ambient") or ()))
    if key not in _extremes_cache:
        colors = set()
        for phase in [None] + [i / float(DRIFT_PHASES) for i in range(DRIFT_PHASES)]:
            image = ambient_image(palette, phase)
            colors.update(image.pixel(x, y) & 0xFFFFFF for x in range(0, image.width(), 8)
                          for y in range(0, image.height(), 8))
        names = sorted(("#{:06X}".format(c) for c in colors), key=lambda c: contrast_ratio(c, "#000000"))
        _extremes_cache[key] = (names[0], names[-1])
    return _extremes_cache[key]


def backdrop_colors(palette):
    """Colors that can sit directly behind text: page color or the glass backdrop."""
    return list(ambient_extremes(palette)) if palette.get("glass") else [palette["page"]]


def apply_glass(palette, performance_mode=False, opacity=72):
    """
    Switch a palette between glass and solid surfaces. Translucent panels get the
    lowest opacity at which body and secondary text still pass WCAG AA against both
    the darkest and the lightest part of the backdrop.
    """
    pal = dict(palette)
    spec = pal.get("glassSpec")
    pal["glass"] = bool(spec) and not performance_mode
    pal["motion"] = dict(pal.get("motion") or {"effect": "none", "transition": "rise"})
    if performance_mode:
        pal["motion"]["effect"] = "none"
    # Headroom, so moving shapes behind the text can stay visible and still pass AA.
    secondary_goal = 7.6 if pal["motion"]["effect"] != "none" else MIN_CONTRAST
    if not pal["glass"]:
        pal.pop("ambient", None)
        pal["textSecondary"] = readable_color(pal["textSecondary"], pal["page"], secondary_goal)
        return pal
    pal["ambient"] = [tuple(b) for b in spec["ambient"]]
    dark, light = ambient_extremes(pal)
    panel = spec.get("panel", pal["surface"])
    # Text drawn directly on the backdrop (page titles, hints).
    for key in ("text", "textSecondary", "danger"):
        worst = min((dark, light), key=lambda bg: contrast_ratio(pal[key], bg))
        pal[key] = readable_color(pal[key], worst, secondary_goal if key == "textSecondary" else MIN_CONTRAST)
    alpha = max(0.5, min(1.0, opacity / 100.0))
    while alpha < 1.0:
        backs = [mix(panel, c, alpha) for c in (dark, light)]
        if all(contrast_ratio(pal[k], bg) >= MIN_CONTRAST
               for k in ("text", "textSecondary", "danger", "success", "warning") for bg in backs):
            break
        alpha = min(1.0, alpha + 0.04)
    # Colored text such as the active menu item also sits on these panels.
    pal["panel"] = panel
    pal["panelAlpha"] = round(alpha, 2)
    pal["highlight"] = spec.get("highlight", "#26FFFFFF")
    return pal


def theme_preview(theme_file, mode, width=92, height=56, ratio=1.0):
    """Miniature of a theme: its real backdrop, panel, text and accent."""
    from .glass import ambient_image
    pal = apply_glass(wc.load_theme_palette(theme_file, mode))
    pixmap = QtGui.QPixmap(int(width * ratio), int(height * ratio))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pixmap)
    p.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.SmoothPixmapTransform)
    clip = QtGui.QPainterPath()
    clip.addRoundedRect(QtCore.QRectF(0, 0, width, height), 9, 9)
    p.setClipPath(clip)
    p.drawImage(QtCore.QRect(0, 0, width, height), ambient_image(pal))
    p.setPen(QtCore.Qt.NoPen)
    panel = QtGui.QColor(pal.get("panel", pal["surface"]))
    panel.setAlphaF(pal.get("panelAlpha", 1.0))
    p.setBrush(panel)
    p.drawRect(QtCore.QRectF(0, 0, 20, height))
    p.drawRoundedRect(QtCore.QRectF(27, 8, width - 35, height - 16), 6, 6)
    p.setBrush(QtGui.QColor(pal["accent"]))
    p.drawRoundedRect(QtCore.QRectF(4, 9, 12, 5), 2, 2)
    p.drawRoundedRect(QtCore.QRectF(33, height - 21, 25, 8), 4, 4)
    p.setBrush(QtGui.QColor(pal["textSecondary"]))
    for y in (19, 27, 35):
        p.drawRoundedRect(QtCore.QRectF(4, y, 12, 3), 1.5, 1.5)
    p.drawRoundedRect(QtCore.QRectF(33, 23, width - 54, 3), 1.5, 1.5)
    p.setBrush(QtGui.QColor(pal["text"]))
    p.drawRoundedRect(QtCore.QRectF(33, 15, width - 62, 4), 2, 2)
    p.end()
    return pixmap


def resolve_tokens(pal, radius=14, scale_pct=100):
    p = dict(pal)
    glass = bool(p.get("glass"))
    r_card = max(0, min(24, int(radius)))
    sc = max(80, min(130, int(scale_pct))) / 100.0
    p["onAccent"] = contrast_text(p.get("accent", "#7F77DD"))
    p["onAccentHover"] = contrast_text(p.get("accentStrong", p["accent"]))
    p["accentText"] = readable_color(p["accentStrong"], p["accentSoft"])
    p["focus"] = readable_color(p["accent"], p["surface"], 3.0)
    p["r_card"] = r_card
    p["r_btn"] = max(0, min(14, r_card - 5))
    p["r_drop"] = max(0, min(26, r_card + 6)) if r_card else 0
    p["r_choice"] = max(0, min(18, r_card - 2))
    p["r_field"] = min(RADIUS_FIELD, r_card)
    p["fs_base"] = round(9.8 * sc, 1)
    p["fs_muted"] = round(8.8 * sc, 1)
    p["fs_title"] = round(20.0 * sc, 1)
    p["fs_sec"] = round(11.5 * sc, 1)
    # Small control glyphs come from files because Qt style sheets cannot tint them.
    folder = wc.get_resource_path(os.path.join("assets", "ui")).replace("\\", "/")
    tone = "light" if contrast_text(p["surface"]) == "#FFFFFF" else "dark"
    p["ic_down"] = "{0}/down_{1}.png".format(folder, tone)
    p["ic_up"] = "{0}/up_{1}.png".format(folder, tone)
    p["ic_down_off"] = folder + "/down_muted.png"
    p["ic_up_off"] = folder + "/up_muted.png"
    p["ic_check"] = "{0}/check_{1}.png".format(folder, "light" if p["onAccent"] == "#FFFFFF" else "dark")
    if glass:
        alpha = p["panelAlpha"]
        p["cardBg"] = _rgba(p["panel"], alpha)
        p["sidebarBg"] = _rgba(p["panel"], min(1.0, alpha + 0.04))
        p["fieldBg"] = _rgba(p["surface"], 0.86)
        p["buttonBg"] = _rgba(p["surface"], 0.80)
        p["insetBg"] = _rgba(p["page"], 0.45)
        p["dropBg"] = _rgba(p["accentFaint"], 0.72)
        p["hairline"] = _rgba(p["border"], 0.80)
        # Light catches the top edge of a glass pane.
        p["edge"] = _argb(p["highlight"])
    else:
        p["cardBg"] = p["sidebarBg"] = p["fieldBg"] = p["buttonBg"] = p["surface"]
        p["insetBg"] = p["page"]
        p["dropBg"] = p["accentFaint"]
        p["hairline"] = p["edge"] = p["border"]
    return p


def build_app_stylesheet(pal, radius=14, scale_pct=100):
    p = resolve_tokens(pal, radius, scale_pct)
    app = QtWidgets.QApplication.instance()
    if app is not None:
        app.setProperty("fileeActivePalette", p)
        # Windows without a styled background (message boxes, plain popups) clear to
        # the palette color before painting.
        qpal = app.palette()
        for role, key in ((QtGui.QPalette.Window, "page"), (QtGui.QPalette.WindowText, "text"),
                          (QtGui.QPalette.Base, "surface"), (QtGui.QPalette.Text, "text"),
                          (QtGui.QPalette.Highlight, "accent"), (QtGui.QPalette.HighlightedText, "onAccent")):
            qpal.setColor(role, QtGui.QColor(p[key]))
        app.setPalette(qpal)
    return _QSS.format(**p)


_QSS = """
    QWidget {{
        background-color: transparent;
        color: {text};
        font-family: 'Segoe UI';
        font-size: {fs_base}pt;
    }}
    QMainWindow, QDialog, QMenu {{
        background-color: {page};
    }}
    QDialog[ambient="true"] {{
        background-color: transparent;
    }}
    QMenu {{
        background-color: {surface};
        border: 1px solid {border};
        padding: 5px;
    }}
    QMenu::item {{
        padding: 7px 22px;
        border-radius: {r_btn}px;
    }}
    QMenu::item:selected {{
        background-color: {accentSoft};
        color: {accentText};
    }}
    QMenu::item:disabled {{
        color: {textSecondary};
    }}
    QMenu::separator {{
        height: 1px;
        background: {border};
        margin: 5px 8px;
    }}
    QLabel {{
        background-color: transparent;
        color: {text};
    }}
    QLabel#MutedText {{
        color: {textSecondary};
        font-size: {fs_muted}pt;
    }}
    QLabel#PageTitle {{
        font-size: {fs_title}pt;
        font-weight: bold;
        color: {text};
    }}
    QLabel#SectionTitle {{
        font-size: {fs_sec}pt;
        font-weight: bold;
        color: {text};
    }}
    QLabel#FieldTitle {{
        font-weight: 600;
        color: {text};
    }}
    QLabel#Eyebrow {{
        color: {accentText};
        font-size: {fs_muted}pt;
        font-weight: bold;
    }}
    QFrame#Divider {{
        background-color: {hairline};
        border: none;
        min-height: 1px;
        max-height: 1px;
    }}
    QFrame#Sidebar {{
        background-color: {sidebarBg};
        border: none;
        border-right: 1px solid {hairline};
    }}
    QFrame#Sidebar QWidget {{
        background-color: transparent;
    }}
    QFrame#Card, QFrame#ShortcutCard {{
        background-color: {cardBg};
        border: 1px solid {hairline};
        border-top-color: {edge};
        border-radius: {r_card}px;
    }}
    QFrame#Card > QLabel, QFrame#ShortcutCard > QLabel {{
        background-color: transparent;
    }}
    QFrame#Inset {{
        background-color: {insetBg};
        border: 1px solid {hairline};
        border-radius: {r_choice}px;
    }}
    QFrame#ShortcutCard {{
        background-color: {insetBg};
        border-radius: {r_choice}px;
    }}
    QLabel#ShortcutPill {{
        color: {accentStrong};
        font-weight: bold;
        font-size: 8.5pt;
    }}
    QFrame#DropZone {{
        background-color: {dropBg};
        border: 1.5px dashed {focus};
        border-radius: {r_drop}px;
    }}
    QFrame#DropZone:hover, QFrame#DropZone:focus, QFrame#DropZone[dragActive="true"] {{
        background-color: {accentSoft};
        border: 2px solid {focus};
    }}
    QLabel#NavCaption {{
        color: {textSecondary};
        font-size: {fs_muted}pt;
        font-weight: 600;
        padding: 9px 0 1px 12px;
    }}
    QFrame#NavTop {{
        background-color: {sidebarBg};
        border: none;
        border-bottom: 1px solid {hairline};
    }}
    QPushButton#NavTab {{
        background-color: transparent;
        border: 1.5px solid transparent;
        padding: 6px 9px;
    }}
    QPushButton#NavTab:hover {{
        background-color: {surfaceAlt};
    }}
    QPushButton#NavTab:focus {{
        border-color: {focus};
    }}
    QPushButton#NavTab:checked {{
        background-color: transparent;
        border-color: transparent;
        color: {accentText};
        font-weight: bold;
    }}
    QPushButton#TypeChip {{
        padding: 5px 12px;
        border-radius: 15px;
    }}
    QPushButton#TypeChip:focus {{
        padding: 4px 11px;
    }}
    QPushButton#TypeChip:checked {{
        color: {accentText};
    }}
    QListWidget#PlainList, QListWidget#PlainList:focus {{
        background-color: transparent;
        border: none;
        padding: 0;
        outline: 0;
    }}
    QPushButton#NavBtn {{
        background-color: transparent;
        color: {text};
        border: 1.5px solid transparent;
        border-radius: {r_btn}px;
        padding: 8px 11px;
        text-align: left;
        font-size: 9.5pt;
        font-weight: 500;
    }}
    QPushButton#NavBtn:hover {{
        background-color: {surfaceAlt};
        color: {text};
    }}
    QPushButton#NavBtn[active="true"] {{
        background-color: transparent;
        color: {accentText};
        font-weight: bold;
    }}
    QPushButton#NavBtn:focus {{
        border-color: {focus};
    }}
    QPushButton#NavBtn[collapsed="true"] {{
        padding: 8px 0px;
        text-align: center;
    }}
    QPushButton {{
        background-color: {buttonBg};
        color: {text};
        border: 1px solid {border};
        padding: 7px 14px;
        border-radius: {r_btn}px;
        font-weight: 500;
        min-height: 20px;
        outline: none;
    }}
    QPushButton[compact="true"] {{
        padding: 3px 7px;
    }}
    QPushButton:focus {{
        border: 2px solid {focus};
        padding: 6px 13px;
    }}
    QPushButton[compact="true"]:focus {{
        padding: 2px 6px;
    }}
    QPushButton:hover {{
        background-color: {surfaceAlt};
        border-color: {accent};
    }}
    QPushButton:pressed {{
        background-color: {hover};
    }}
    QPushButton:checked {{
        background-color: {accentSoft};
        border-color: {accent};
        color: {text};
    }}
    QPushButton:disabled {{
        color: {textSecondary};
        border-color: {border};
    }}
    QPushButton#PrimaryBtn, QFrame#Card QPushButton#PrimaryBtn, QFrame#Sidebar QPushButton#PrimaryBtn {{
        background-color: {accent};
        color: {onAccent};
        border: 1px solid {accent};
        padding: 8px 18px;
        border-radius: {r_btn}px;
        font-weight: bold;
    }}
    QPushButton#PrimaryBtn:focus, QFrame#Card QPushButton#PrimaryBtn:focus {{
        border: 2px solid {text};
        padding: 7px 17px;
    }}
    QPushButton#PrimaryBtn:hover, QFrame#Card QPushButton#PrimaryBtn:hover {{
        background-color: {accentStrong};
        border-color: {accentStrong};
        color: {onAccentHover};
    }}
    QPushButton#PrimaryBtn:disabled, QFrame#Card QPushButton#PrimaryBtn:disabled {{
        background-color: {surfaceAlt};
        border-color: {border};
        color: {textSecondary};
    }}
    QPushButton#LinkBtn {{
        background-color: transparent;
        color: {textSecondary};
        border: 1px solid transparent;
        padding: 3px 4px;
    }}
    QPushButton#LinkBtn:hover, QPushButton#LinkBtn:focus {{
        color: {text};
        text-decoration: underline;
    }}
    QPushButton#GhostDangerBtn {{
        background-color: transparent;
        color: {danger};
        border: 1px solid transparent;
        padding: 6px 10px;
        border-radius: {r_btn}px;
        font-weight: 600;
    }}
    QPushButton#GhostDangerBtn:hover {{
        background-color: {surfaceAlt};
        border-color: {danger};
    }}
    QPushButton#ChoiceCard, QFrame#Card QPushButton#ChoiceCard {{
        background-color: {buttonBg};
        color: {text};
        border: 1.5px solid {border};
        border-radius: {r_choice}px;
        padding: 12px 14px;
        min-height: 50px;
        text-align: left;
    }}
    QPushButton#ChoiceCard[small="true"], QFrame#Card QPushButton#ChoiceCard[small="true"] {{
        padding: 6px 14px;
        min-height: 22px;
    }}
    QPushButton#ChoiceCard:hover, QFrame#Card QPushButton#ChoiceCard:hover {{
        background-color: {surfaceAlt};
        border-color: {accent};
    }}
    QPushButton#ChoiceCard[selected="true"], QFrame#Card QPushButton#ChoiceCard[selected="true"] {{
        background-color: {accentSoft};
        border: 1.5px solid {accent};
        color: {accentText};
        font-weight: bold;
    }}
    QPushButton#ChoiceCard:focus, QFrame#Card QPushButton#ChoiceCard:focus {{
        border: 2.5px solid {focus};
        padding: 11px 13px;
    }}
    QTextEdit, QPlainTextEdit {{
        background-color: {surface};
        border: 1px solid {border};
        border-radius: {r_field}px;
    }}
    QProgressBar {{
        background-color: {surfaceAlt};
        border: none;
        border-radius: 4px;
        min-height: 8px;
        max-height: 8px;
        text-align: center;
        color: transparent;
    }}
    QProgressBar::chunk {{
        background-color: {accent};
        border-radius: 4px;
    }}
    QListWidget::item {{
        padding: 6px 4px;
        border-radius: {r_btn}px;
    }}
    QListWidget::item:selected {{
        background-color: {accentSoft};
        color: {accentText};
    }}
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QListWidget, QTableWidget {{
        background-color: {fieldBg};
        color: {text};
        border: 1px solid {border};
        border-radius: {r_field}px;
        padding: 6px 10px;
        selection-background-color: {accent};
        selection-color: {onAccent};
    }}
    QTableWidget {{
        alternate-background-color: {surfaceAlt};
        gridline-color: {border};
    }}
    QTableWidget#BatchPreview {{
        alternate-background-color: {surfaceAlt};
    }}
    QTableWidget#CompressionResults {{
        selection-background-color: {accentSoft};
        selection-color: {text};
    }}
    QHeaderView {{
        background-color: {surfaceAlt};
        color: {text};
        border: none;
    }}
    QHeaderView::section {{
        background-color: {surfaceAlt};
        color: {text};
        border: none;
        border-right: 1px solid {border};
        border-bottom: 1px solid {border};
        padding: 7px 10px;
        font-weight: bold;
    }}
    QTableCornerButton::section {{
        background-color: {surfaceAlt};
        border: 1px solid {border};
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
        border: 1.5px solid {focus};
    }}
    QListWidget:focus, QTableWidget:focus {{
        border: 1.5px solid {focus};
    }}
    QCheckBox:focus, QRadioButton:focus {{
        color: {accentText};
        text-decoration: underline;
    }}
    QSlider:focus {{
        border: 1.5px solid {focus};
        border-radius: 6px;
    }}
    QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
        color: {textSecondary};
        background-color: {insetBg};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: center right;
        width: 24px;
        border: none;
        background: transparent;
    }}
    QComboBox::down-arrow {{
        image: url("{ic_down}");
        width: 12px;
        height: 12px;
    }}
    QComboBox::down-arrow:disabled {{
        image: url("{ic_down_off}");
    }}
    QSpinBox, QDoubleSpinBox {{
        padding-right: 22px;
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        width: 22px;
        border: none;
        background: transparent;
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-position: top right;
    }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-position: bottom right;
    }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
    QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background-color: {accentSoft};
        border-radius: 4px;
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image: url("{ic_up}");
        width: 9px;
        height: 9px;
    }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        image: url("{ic_down}");
        width: 9px;
        height: 9px;
    }}
    QSpinBox::up-arrow:disabled, QSpinBox::up-arrow:off, QDoubleSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:off {{
        image: url("{ic_up_off}");
    }}
    QSpinBox::down-arrow:disabled, QSpinBox::down-arrow:off, QDoubleSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:off {{
        image: url("{ic_down_off}");
    }}
    QComboBox QAbstractItemView {{
        background-color: {surface};
        color: {text};
        border: 1px solid {border};
        selection-background-color: {accentSoft};
        selection-color: {accentText};
        outline: 0;
        padding: 3px;
    }}
    QComboBox QAbstractItemView::item {{
        min-height: 26px;
        padding: 0 8px;
        border-radius: 5px;
    }}
    QComboBox QAbstractItemView::item:selected {{
        background-color: {accentSoft};
        color: {accentText};
    }}
    QCheckBox, QRadioButton {{
        spacing: 8px;
        color: {text};
        background-color: transparent;
    }}
    QCheckBox::indicator, QListView::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 5px;
        border: 1.5px solid {textSecondary};
        background-color: {surface};
    }}
    QCheckBox::indicator:checked, QListView::indicator:checked {{
        background-color: {accent};
        border-color: {accent};
        image: url("{ic_check}");
    }}
    QToolTip {{
        background-color: {surfaceAlt};
        color: {text};
        border: 1px solid {border};
        padding: 4px 7px;
    }}
    QScrollArea {{
        border: none;
        background-color: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px 1px 2px 1px;
        border: none;
    }}
    QScrollBar::handle:vertical {{
        background-color: {border};
        border-radius: 3px;
        min-height: 32px;
    }}
    QScrollBar::handle:vertical:hover {{
        background-color: {accent};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
        background: transparent;
        border: none;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        border: none;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 1px 2px 1px 2px;
        border: none;
    }}
    QScrollBar::handle:horizontal {{
        background-color: {border};
        border-radius: 3px;
        min-width: 32px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background-color: {accent};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
        background: transparent;
        border: none;
    }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: transparent;
        border: none;
    }}
    QSlider::groove:horizontal {{
        height: 4px;
        background: {border};
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {accent};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: {accent};
        border: none;
        width: 16px;
        height: 16px;
        margin: -6px 0;
        border-radius: 8px;
    }}
"""
