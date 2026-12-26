# -*- coding: utf-8 -*-
"""
Looks of the donut menu. Every theme group has its own: shape of the capsules, outline,
fill, glow and icon colors. The donut and both previews paint with the same functions.
Strictly Python 3.8 compatible.
"""

import collections
import functools

from PyQt5.QtCore import QEasingCurve, QPointF, Qt
from PyQt5.QtGui import QBrush, QColor, QLinearGradient, QPen

from .theme_tokens import mix
from .win7_compat import contrast_ratio, readable_color

# gap, radius: capsule geometry in px. edge: share of accent in the outline, width: its px.
# top, bottom: share of tint in the fill. tint: "ambient" (backdrop colors) or "accent".
# icons: "own" colors or "accent". glow: colored light instead of a shadow.
# hub: "plain" or filled with "accent". rim: thin accent circles around the wheel.
Look = collections.namedtuple("Look", "gap radius edge width top bottom tint icons glow hub rim")
LOOKS = {
    "glass": Look(9.0, 13.0, 0.18, 1.2, 0.26, 0.16, "ambient", "own", False, "plain", False),
    "neon": Look(8.0, 3.0, 1.0, 1.8, 0.02, 0.16, "accent", "accent", True, "plain", False),
    "bold": Look(6.0, 4.0, 1.0, 2.6, 0.30, 0.06, "accent", "accent", False, "accent", False),
    "bubble": Look(15.0, 26.0, 0.5, 1.6, 0.10, 0.30, "accent", "accent", False, "plain", False),
    "elegant": Look(4.0, 5.0, 0.75, 1.0, 0.05, 0.12, "accent", "accent", False, "plain", True),
    "soft": Look(11.0, 20.0, 0.30, 1.2, 0.34, 0.30, "ambient", "accent", False, "plain", False),
    "flat": Look(3.0, 3.0, 0.0, 1.0, 0.0, 0.0, "accent", "own", False, "plain", False),
}
OF_GROUP = {"modern": "glass", "system": "glass", "neon": "neon", "hero": "bold", "anime": "bubble",
            "elegant": "elegant", "nature": "soft", "season": "soft", "classic": "flat"}


def look_of(palette):
    """The look chosen in the settings, or the one that belongs to the theme."""
    name = palette.get("donutStyle", "auto")
    return LOOKS.get(name) or LOOKS[OF_GROUP.get(palette.get("group"), "glass")]


def shape_of(look, count):
    """(gap, corner radius) for a wheel of ``count`` capsules; crowded wheels are finer."""
    return (look.gap * 0.67, look.radius * 0.77) if count > 8 else (look.gap, look.radius)


def _shades(palette, look):
    surface, accent = palette["surface"], palette["accent"]
    first = second = accent
    ambient = palette.get("ambient") if look.tint == "ambient" else None
    if ambient:
        first, second = (str(ambient[i % len(ambient)][0]) for i in (0, 1))
    return mix(first, surface, look.top), mix(second, surface, look.bottom)


def capsule_shades(palette, hover=0.0):
    """Top and bottom fill of a capsule; ``hover`` (0-1) moves both to the accent."""
    hover = max(0.0, min(1.0, hover))
    return tuple(mix(palette["accent"], shade, hover) for shade in _shades(palette, look_of(palette)))


@functools.lru_cache(maxsize=4096)
def ink(color, top, bottom):
    """``color``, adjusted until it is readable on both ends of the fill."""
    def worst(candidate):
        return min(contrast_ratio(candidate, top), contrast_ratio(candidate, bottom))
    color = readable_color(readable_color(color, top), bottom)
    if worst(color) < 4.5:
        color = max(("#000000", "#FFFFFF"), key=worst)
    return QColor(color)


def icon_color(palette, own, hover=0.0):
    hover = max(0.0, min(1.0, hover))
    base = palette["accentStrong"] if look_of(palette).icons == "accent" else own
    return mix(palette["onAccent"], base, hover)


def paint_capsule(painter, path, palette, hover=0.0, alpha=255):
    """Paint one capsule and return its two fill colors."""
    look = look_of(palette)
    hover = max(0.0, min(1.0, hover))
    top, bottom = capsule_shades(palette, hover)
    box = path.boundingRect()
    shade = QLinearGradient(QPointF(0, box.top()), QPointF(0, box.bottom()))
    for stop, color in ((0.0, top), (1.0, bottom)):
        color = QColor(color)
        color.setAlpha(alpha)
        shade.setColorAt(stop, color)
    edge = mix(palette["accent"], palette["border"], max(look.edge, hover))
    if look.glow:
        painter.setBrush(Qt.NoBrush)
        halo = QColor(palette["accent"])
        halo.setAlpha(46)
        painter.setPen(QPen(halo, look.width + 4.0))
        painter.drawPath(path)
    painter.setPen(QPen(QColor(edge), look.width + 0.6 * hover))
    painter.setBrush(QBrush(shade))
    painter.drawPath(path)
    return top, bottom


def hub_color(palette):
    return palette["accent"] if look_of(palette).hub == "accent" else palette["surface"]


def hub_text(palette):
    return palette["onAccent"] if look_of(palette).hub == "accent" else readable_color(palette["text"], palette["surface"])


def paint_rim(painter, center, inner, outer, palette):
    """Two hairline circles for the looks that have them."""
    if look_of(palette).rim:
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(palette["accent"]), 1.0))
        for radius in (inner, outer):
            painter.drawEllipse(center, radius, radius)


# How a look moves. enter: arrival of the wheel; ms: its length; stagger: 0 = all capsules at
# once, near 1 = one after the other. lift: px a capsule rises under the pointer in hover_ms.
Move = collections.namedtuple("Move", "enter ms stagger lift hover_ms curve")
MOVES = {
    "glass": Move("zoom", 250, 0.0, 7.0, 130, QEasingCurve.OutCubic),
    "neon": Move("flicker", 340, 0.45, 3.0, 70, QEasingCurve.OutQuad),
    "bold": Move("snap", 330, 0.35, 12.0, 170, QEasingCurve.OutBack),
    "bubble": Move("pop", 460, 0.60, 9.0, 260, QEasingCurve.OutBack),
    "elegant": Move("fan", 480, 0.75, 3.0, 260, QEasingCurve.InOutSine),
    "soft": Move("float", 420, 0.40, 6.0, 240, QEasingCurve.OutSine),
    "flat": Move("fade", 140, 0.0, 0.0, 80, QEasingCurve.Linear),
}
_NAME_OF_LOOK = {look: name for name, look in LOOKS.items()}


def look_name(palette):
    return _NAME_OF_LOOK[look_of(palette)]


def donut_move(palette):
    return MOVES[look_name(palette)]


def menu_move(palette):
    """The main menu follows the theme, also when the donut has a style of its own."""
    return MOVES[OF_GROUP.get(palette.get("group"), "glass")]


def eased(move, value):
    return QEasingCurve(move.curve).valueForProgress(max(0.0, min(1.0, value)))


def arrival(move, progress, index, count):
    """(opacity, distance from the middle in px, px below, scale) of a capsule that is still arriving."""
    part = max(0.0, min(1.0, progress * (1.0 + move.stagger) - move.stagger * index / float(max(1, count))))
    smooth = 1.0 - (1.0 - part) ** 4
    if move.enter == "flicker":
        # On, off and on again, like a tube that starts.
        return (1.0 if part >= 0.7 else 0.85 if int(part * 12 + index) % 3 == 1 else 0.12), 0.0, 0.0, 1.0
    if move.enter == "snap":
        return min(1.0, part * 2.5), -60.0 * (1.0 - eased(move, part)), 0.0, 1.0
    if move.enter == "pop":
        return min(1.0, part * 3.0), 0.0, 0.0, max(0.05, eased(move, part))
    if move.enter == "float":
        return smooth, 0.0, 26.0 * (1.0 - smooth), 1.0
    if move.enter == "zoom":
        return smooth, 0.0, 0.0, 0.84 + 0.16 * smooth
    return (part if move.enter == "fan" else smooth), 0.0, 0.0, 1.0
