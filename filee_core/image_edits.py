# -*- coding: utf-8 -*-
"""Small, repeatable image edits used by presets: center crop, turn, flip, grayscale, background."""

import re

from PIL import Image, ImageChops, ImageOps

# id -> (label, width, height); "circle" and "size" are handled separately.
SHAPES = (
    ("", "Tidak dipotong", 0, 0), ("1:1", "1 : 1 (Persegi)", 1, 1), ("4:5", "4 : 5", 4, 5),
    ("3:4", "3 : 4", 3, 4), ("2:3", "2 : 3", 2, 3), ("4:3", "4 : 3", 4, 3), ("3:2", "3 : 2", 3, 2),
    ("16:9", "16 : 9", 16, 9), ("9:16", "9 : 16", 9, 16), ("circle", "Lingkaran", 1, 1),
    ("size", "Ukuran tepat...", 0, 0),
)
TURNS = ((0, "Tidak diputar"), (90, "90° ke kanan"), (180, "180°"), (270, "90° ke kiri"))
FLIPS = (("", "Tidak dibalik"), ("h", "Kiri dan kanan"), ("v", "Atas dan bawah"))
_TRANSPOSE = {90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}


def sanitize(raw):
    raw = raw if isinstance(raw, dict) else {}

    def side(key):
        try:
            return max(1, min(20000, int(raw.get(key))))
        except (TypeError, ValueError):
            return 800
    background = str(raw.get("background") or "")
    return {
        "shape": raw.get("shape") if raw.get("shape") in [row[0] for row in SHAPES] else "",
        "width": side("width"), "height": side("height"),
        "rotate": raw.get("rotate") if raw.get("rotate") in _TRANSPOSE else 0,
        "flip": raw.get("flip") if raw.get("flip") in ("h", "v") else "",
        "gray": bool(raw.get("gray")),
        "background": background if re.match(r"^#[0-9a-fA-F]{6}$", background) else "",
    }


def is_active(edits):
    return bool(edits and (edits["shape"] or edits["rotate"] or edits["flip"] or edits["gray"]
                           or edits["background"]))


def _center_crop(image, ratio):
    width, height = image.size
    if width > height * ratio:
        width = max(1, int(round(height * ratio)))
    else:
        height = max(1, int(round(width / ratio)))
    left, top = (image.width - width) // 2, (image.height - height) // 2
    return image.crop((left, top, left + width, top + height))


def _has_alpha(image):
    return image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info


def apply(image, edits):
    """Edits in the order a person would do them: turn, flip, cut, recolor, fill."""
    if not is_active(edits):
        return image
    info = dict(image.info)
    if _has_alpha(image) or edits["shape"] == "circle":
        image = image.convert("RGBA")
    elif image.mode not in ("RGB", "L", "CMYK"):
        image = image.convert("RGB")
    if edits["rotate"]:
        image = image.transpose(_TRANSPOSE[edits["rotate"]])
    if edits["flip"]:
        image = image.transpose(Image.FLIP_LEFT_RIGHT if edits["flip"] == "h" else Image.FLIP_TOP_BOTTOM)
    if edits["shape"] == "size":
        size = (edits["width"], edits["height"])
        image = _center_crop(image, size[0] / float(size[1])).resize(size, Image.LANCZOS)
    elif edits["shape"]:
        _id, _label, width, height = next(row for row in SHAPES if row[0] == edits["shape"])
        image = _center_crop(image, width / float(height))
    if edits["gray"]:
        alpha = image.getchannel("A") if image.mode == "RGBA" else None
        image = ImageOps.grayscale(image)
        if alpha is not None:
            image.putalpha(alpha)
            image = image.convert("RGBA")
    if edits["shape"] == "circle":
        from .crop_tool import circle_mask
        image.putalpha(ImageChops.multiply(image.getchannel("A"), circle_mask(*image.size)))
    if edits["background"] and image.mode == "RGBA":
        flat = Image.new("RGB", image.size, edits["background"])
        flat.paste(image, mask=image.getchannel("A"))
        image = flat
    for key in ("icc_profile", "dpi", "exif"):
        # An RGB color profile is invalid for a grayscale image.
        if key in info and not (key == "icc_profile" and edits["gray"]):
            image.info[key] = info[key]
    return image
