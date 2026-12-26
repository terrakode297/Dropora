# -*- coding: utf-8 -*-
"""
Text recognition with the Tesseract engine inside PyMuPDF, using the Indonesian and
English language files in ``assets/tessdata``. Nothing is sent anywhere and nothing
has to be installed. Python 3.8 compatible.
"""

import ctypes
import os

import fitz
from PIL import Image

from .win7_compat import get_resource_path

LANGUAGE = "ind+eng"
DPI = 300
# Recognition works best near 300 DPI; larger images only take longer.
_MAX_SIDE = 5000
_MIN_SIDE = 1400


def _ansi_safe(path):
    """Tesseract opens files with the ANSI API; use the short name when it cannot express the path."""
    if os.name != "nt":
        return path
    try:
        path.encode("mbcs", "strict")
        if path.encode("mbcs").decode("mbcs") == path:
            return path
    except UnicodeError:
        pass
    size = ctypes.windll.kernel32.GetShortPathNameW(path, None, 0)
    if size:
        buffer = ctypes.create_unicode_buffer(size)
        ctypes.windll.kernel32.GetShortPathNameW(path, buffer, size)
        return buffer.value
    return path


def data_dir():
    folder = get_resource_path(os.path.join("assets", "tessdata"))
    return folder if all(os.path.isfile(os.path.join(folder, name + ".traineddata"))
                         for name in LANGUAGE.split("+")) else ""


def available():
    return bool(data_dir())


def _recognize(pixmap):
    """One-page document: the picture plus invisible, correctly placed text."""
    folder = data_dir()
    if not folder:
        raise RuntimeError("Data bahasa OCR tidak ditemukan. Pasang ulang Dropora.")
    if pixmap.alpha:
        pixmap = fitz.Pixmap(pixmap, 0)
    if pixmap.colorspace is None or pixmap.colorspace.n not in (1, 3):
        pixmap = fitz.Pixmap(fitz.csRGB, pixmap)
    return fitz.open("pdf", pixmap.pdfocr_tobytes(compress=False, language=LANGUAGE, tessdata=_ansi_safe(folder)))


def _page_text(page):
    return page.get_text("text", sort=True).strip()


def _text_only(document):
    page = document[0]
    for image in page.get_images(full=True):
        page.delete_image(image[0])
    return document


def _pixmap_of(image):
    """Pillow image -> pixmap at a size the engine reads well."""
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        flat = Image.new("RGB", rgba.size, "white")
        flat.paste(rgba, mask=rgba.getchannel("A"))
        image = flat
    elif image.mode != "RGB":
        image = image.convert("RGB")
    longest = max(image.size)
    factor = _MAX_SIDE / float(longest) if longest > _MAX_SIDE else (2.0 if longest < _MIN_SIDE else 1.0)
    if factor != 1.0:
        image = image.resize((max(1, int(image.width * factor)), max(1, int(image.height * factor))), Image.LANCZOS)
    pixmap = fitz.Pixmap(fitz.csRGB, image.width, image.height, image.tobytes(), False)
    pixmap.set_dpi(DPI, DPI)
    return pixmap


def image_text(image):
    document = _recognize(_pixmap_of(image))
    try:
        return _page_text(document[0])
    finally:
        document.close()


def image_words(image):
    """[(x0, y0, x1, y1, word, block, line, number)] in pixels of the picture."""
    document = _recognize(_pixmap_of(image))
    try:
        page = document[0]
        scale_x, scale_y = image.width / page.rect.width, image.height / page.rect.height
        return [(x0 * scale_x, y0 * scale_y, x1 * scale_x, y1 * scale_y) + tuple(rest)
                for x0, y0, x1, y1, *rest in page.get_text("words")]
    finally:
        document.close()


def image_to_pdf(image, image_bytes, out_path, dpi=150):
    """Searchable PDF: the untouched picture with invisible text over it. Returns the text found."""
    layer = _recognize(_pixmap_of(image))
    result = fitz.open()
    try:
        text = _page_text(layer[0])
        page = result.new_page(width=image.width * 72.0 / dpi, height=image.height * 72.0 / dpi)
        page.insert_image(page.rect, stream=image_bytes)
        if text:
            page.show_pdf_page(page.rect, _text_only(layer), 0, keep_proportion=False)
        result.save(out_path, garbage=3, deflate=True)
        return text
    finally:
        layer.close()
        result.close()


def _page_layer(page):
    longest = max(page.rect.width, page.rect.height) / 72.0
    return _recognize(page.get_pixmap(dpi=int(max(72, min(DPI, _MAX_SIDE / max(longest, 0.1)))), alpha=False))


def _open_pdf(path):
    document = fitz.open(path)
    if document.needs_pass:
        document.close()
        raise RuntimeError("PDF terkunci. Buka password-nya dulu.")
    return document


def pdf_to_searchable(path, out_path, on_page=None):
    """Adds text to scanned pages only; pages that already have text stay as they are."""
    document = _open_pdf(path)
    read = 0
    try:
        for index in range(len(document)):
            if on_page is not None:
                on_page(index, len(document))
            page = document[index]
            if _page_text(page):
                continue
            layer = _page_layer(page)
            try:
                if not _page_text(layer[0]):
                    continue
                rotation = page.rotation
                page.set_rotation(0)
                page.wrap_contents()
                page.show_pdf_page(page.rect, _text_only(layer), 0, keep_proportion=False, rotate=rotation)
                page.set_rotation(rotation)
                read += 1
            finally:
                layer.close()
        document.save(out_path, garbage=3, deflate=True)
        return read
    finally:
        document.close()


def pdf_text(path, on_page=None):
    """Text of every page; pages without text are recognized."""
    document = _open_pdf(path)
    try:
        pages = []
        for index in range(len(document)):
            if on_page is not None:
                on_page(index, len(document))
            text = _page_text(document[index])
            if not text:
                layer = _page_layer(document[index])
                text = _page_text(layer[0])
                layer.close()
            pages.append(text)
        return pages
    finally:
        document.close()
