# -*- coding: utf-8 -*-
"""
Conversions added in 1.5.0: e-books and XPS, e-mail, PDF cleaning and layout, private data in
pictures, AI background removal, and the Ghostscript and Pandoc formats. Each function writes
exactly the file it is given. Python 3.8 compatible.
"""

import email
import email.policy
import html
import io
import os
import re
import shutil
import tempfile
import zipfile

import fitz
from PIL import Image, ImageDraw

from . import win7_compat as wc
from .extra_actions import EXTRA_ACTIONS as ACTIONS, PANDOC_READERS

_ENGINE_NAMES = {"ghostscript": "Ghostscript", "pandoc": "Pandoc"}


def run(worker, action, source, target, cfg):
    """Runs one action for one file. ``worker`` offers cancelling, progress and hidden programs."""
    engine = ACTIONS[action][2]
    program = {"ghostscript": wc.find_ghostscript, "pandoc": wc.find_pandoc}[engine](cfg) if engine else ""
    if engine and not program:
        raise RuntimeError("{0} belum terpasang. Buka halaman Mesin lalu klik Pasang.".format(_ENGINE_NAMES[engine]))
    if action.startswith("doc_"):
        _pandoc(worker, program, source, ACTIONS[action][1], target)
    elif engine:
        _ghostscript(worker, program, action, source, target)
    elif action.startswith("mail_"):
        _mail(action, source, target)
    elif action in ("img_remove_bg", "img_white_bg"):
        with worker._open_image_any(source) as image:
            result = remove_background(image)
        if action == "img_white_bg":
            flat = Image.new("RGB", result.size, "white")
            flat.paste(result, mask=result.getchannel("A"))
            flat.save(target, "JPEG", quality=95, subsampling=0)
        else:
            result.save(target, "PNG")
    elif action == "img_hide_private":
        with worker._open_image_any(source) as image:
            hidden, count = hide_private(image)
        if not count:
            raise RuntimeError("Tidak ada email, nomor telepon, atau nomor kartu yang ditemukan.")
        hidden.save(target, "PNG")
    else:
        {"book_pdf": _book_pdf, "book_txt": _book_txt, "pdf_clean": clean_pdf, "pdf_raster": _raster_pdf,
         "pdf_clean_scan": _clean_scan, "pdf_2up": _two_up, "pdf_4up": _four_up}[action](
             source, target, worker._check_cancelled)


def _open(path):
    document = fitz.open(path)
    if document.needs_pass:
        document.close()
        raise RuntimeError("PDF terkunci. Buka password-nya dulu.")
    return document


# --- e-books and XPS -------------------------------------------------------
def _book_pdf(source, target, check):
    with fitz.open(source) as book:
        if book.is_reflowable:
            book.layout(rect=fitz.paper_rect("a5"), fontsize=11)
        check()
        outline = book.get_toc()
        with fitz.open("pdf", book.convert_to_pdf()) as pdf:
            if outline:
                pdf.set_toc([entry for entry in outline if 0 < entry[2] <= len(pdf)] if outline[0][0] == 1 else [])
            pdf.set_metadata({key: book.metadata.get(key) or "" for key in ("title", "author")})
            pdf.save(target, garbage=3, deflate=True)


def _book_txt(source, target, check):
    with fitz.open(source) as book, open(target, "w", encoding="utf-8") as out:
        for page in book:
            check()
            out.write(page.get_text("text"))


# --- e-mail ----------------------------------------------------------------
def _read_mail(source):
    with open(source, "rb") as stream:
        return email.message_from_binary_file(stream, policy=email.policy.default)


def _plain(markup):
    markup = re.sub(r"(?is)<(script|style|head)\b.*?</\1\s*>", "", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h[1-6])\s*>", "\n", markup)
    text = html.unescape(re.sub(r"(?s)<[^>]+>", "", markup))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(line.strip() for line in text.splitlines())).strip()


def _mail_text(message):
    part = message.get_body(("plain", "html"))
    if part is None:
        return ""
    content = part.get_content()
    return _plain(content) if part.get_content_type() == "text/html" else content.strip()


def _mail(action, source, target):
    message = _read_mail(source)
    head = [(label, str(message.get(name) or "")) for label, name in
            (("Dari", "From"), ("Kepada", "To"), ("CC", "Cc"), ("Tanggal", "Date"), ("Subjek", "Subject"))]
    head = [(label, value) for label, value in head if value]
    attachments = [part for part in message.iter_attachments() if part.get_filename()]
    if action == "mail_files":
        if not attachments:
            raise RuntimeError("Email ini tidak punya lampiran.")
        used = set()
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            for part in attachments:
                # Only the last part of the name: an attachment never chooses its folder.
                name = re.split(r"[\\/]", part.get_filename())[-1].strip(". ") or "lampiran"
                stem, ext = os.path.splitext(name)
                number = 1
                while name.lower() in used:
                    number += 1
                    name = "{0} ({1}){2}".format(stem, number, ext)
                used.add(name.lower())
                payload = part.get_payload(decode=True)
                archive.writestr(name, payload if payload is not None else part.as_bytes())
        return
    text = _mail_text(message)
    names = ", ".join(part.get_filename() for part in attachments)
    if names:
        head.append(("Lampiran", names))
    if action == "mail_txt":
        with open(target, "w", encoding="utf-8") as out:
            out.write("\n".join("{0}: {1}".format(*row) for row in head) + "\n\n" + text + "\n")
        return
    rows = "".join("<p><b>{0}:</b> {1}</p>".format(html.escape(label), html.escape(value)) for label, value in head)
    # Text only: remote pictures and scripts in a message are never loaded or kept.
    body = "".join("<p>{0}</p>".format(html.escape(line) or "&#160;") for line in text.splitlines())
    if action == "mail_html":
        with open(target, "w", encoding="utf-8") as out:
            out.write('<!DOCTYPE html><html><head><meta charset="utf-8"><title>{0}</title></head><body>{1}<hr>{2}'
                      "</body></html>\n".format(html.escape(str(message.get("Subject") or "")), rows, body))
        return
    story = fitz.Story(html=rows + "<hr/>" + body, user_css="p {margin: 0 0 4px 0; font-size: 10.5px;}")
    data = io.BytesIO()
    writer = fitz.DocumentWriter(data)
    page = fitz.paper_rect("a4")
    more = 1
    while more:
        device = writer.begin_page(page)
        more, _filled = story.place(page + (54, 54, -54, -54))
        story.draw(device)
        writer.end_page()
    writer.close()
    with open(target, "wb") as out:
        out.write(data.getvalue())


# --- PDF -------------------------------------------------------------------
def clean_pdf(source, target, check=lambda: None):
    """Removes author data, notes, attachments, scripts and earlier versions, then checks the copy."""
    with _open(source) as pdf:
        if any(widget.field_type == fitz.PDF_WIDGET_TYPE_SIGNATURE and widget.is_signed
               for page in pdf for widget in page.widgets()):
            raise RuntimeError("PDF ini punya tanda tangan digital, yang akan rusak kalau dibersihkan.")
        for page in pdf:
            check()
            annotation = page.first_annot
            while annotation:
                annotation = page.delete_annot(annotation)
        pdf.scrub(attached_files=True, clean_pages=False, embedded_files=True, hidden_text=False, javascript=True,
                  metadata=True, redactions=False, remove_links=False, reset_fields=True, reset_responses=True,
                  thumbnails=True, xml_metadata=True)
        pdf.save(target, garbage=4, deflate=True, encryption=fitz.PDF_ENCRYPT_NONE)
    with fitz.open(target) as copy:
        left = [value for key, value in copy.metadata.items() if value and key not in ("format", "encryption")]
        if left or copy.embfile_count() or copy.get_xml_metadata() or any(page.first_annot for page in copy):
            raise RuntimeError("Sebagian data pribadi tidak bisa dihapus dari PDF ini.")


def _picture_page(pdf, rect, image, quality=85):
    data = io.BytesIO()
    image.save(data, "JPEG", quality=quality)
    pdf.new_page(width=rect.width, height=rect.height).insert_image(
        fitz.Rect(0, 0, rect.width, rect.height), stream=data.getvalue())


def _page_image(page, dpi=200):
    longest = max(page.rect.width, page.rect.height) / 72.0
    pixels = page.get_pixmap(dpi=int(min(dpi, 7000 / max(longest, 0.1))), alpha=False)
    return Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)


def _raster_pdf(source, target, check):
    with _open(source) as pdf, fitz.open() as result:
        for page in pdf:
            check()
            _picture_page(result, page.rect, _page_image(page))
        result.save(target, deflate=True)


def tidy_scan(image):
    """Straightens a scanned page and turns its gray, uneven paper white."""
    import cv2
    import numpy
    gray = cv2.cvtColor(numpy.asarray(image.convert("RGB")), cv2.COLOR_RGB2GRAY)
    small = cv2.resize(gray, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    paper = cv2.medianBlur(cv2.dilate(small, numpy.ones((7, 7), numpy.uint8)), 21)
    paper = cv2.resize(paper, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_LINEAR)
    even = cv2.divide(gray, numpy.maximum(paper, 1), scale=255)

    # The tilt that lines the text rows up best has the sharpest row profile.
    ink = (cv2.resize(even, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_AREA) < 170).astype(numpy.uint8)
    center = (ink.shape[1] / 2.0, ink.shape[0] / 2.0)

    def sharpness(angle):
        turned = cv2.warpAffine(ink, cv2.getRotationMatrix2D(center, angle, 1), (ink.shape[1], ink.shape[0]),
                                flags=cv2.INTER_NEAREST)
        rows = turned.sum(axis=1, dtype=numpy.float64)
        return float(((rows[1:] - rows[:-1]) ** 2).sum())
    angle = max((step / 2.0 for step in range(-10, 11)), key=sharpness)
    angle = max((angle + step / 10.0 for step in range(-4, 5)), key=sharpness)
    if abs(angle) >= 0.15 and sharpness(angle) > sharpness(0) * 1.05:
        height, width = even.shape
        even = cv2.warpAffine(even, cv2.getRotationMatrix2D((width / 2.0, height / 2.0), angle, 1), (width, height),
                              flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
    # Paper to white, ink darker, with a soft edge in between.
    levels = numpy.clip((numpy.arange(256) - 60) * 255.0 / 150, 0, 255).astype(numpy.uint8)
    return Image.fromarray(cv2.LUT(even, levels))


def _clean_scan(source, target, check):
    with _open(source) as pdf, fitz.open() as result:
        for page in pdf:
            check()
            _picture_page(result, page.rect, tidy_scan(_page_image(page, 250)), 80)
        result.save(target, deflate=True)


def _per_sheet(source, target, check, columns, rows):
    with _open(source) as pdf, fitz.open() as result:
        first = pdf[0].rect
        sheet = fitz.paper_rect("a4")
        # Two upright pages fit side by side on a lying sheet, and the other way round.
        if (columns != rows) == (first.width <= first.height):
            sheet = fitz.Rect(0, 0, sheet.height, sheet.width)
        if columns != rows and first.width > first.height:
            columns, rows = rows, columns
        gap, margin = 12, 18
        width = (sheet.width - 2 * margin - (columns - 1) * gap) / columns
        height = (sheet.height - 2 * margin - (rows - 1) * gap) / rows
        for number in range(len(pdf)):
            check()
            slot = number % (columns * rows)
            if slot == 0:
                page = result.new_page(width=sheet.width, height=sheet.height)
            left = margin + (slot % columns) * (width + gap)
            top = margin + (slot // columns) * (height + gap)
            if pdf[number].get_contents():
                page.show_pdf_page(fitz.Rect(left, top, left + width, top + height), pdf, number)
        result.save(target, garbage=3, deflate=True)


def _two_up(source, target, check):
    _per_sheet(source, target, check, 2, 1)


def _four_up(source, target, check):
    _per_sheet(source, target, check, 2, 2)


# --- pictures --------------------------------------------------------------
_MAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_LONG_NUMBER = re.compile(r"\+?\d[\d ().-]{7,}\d")
_DATE = re.compile(r"^\d{1,4}[-./ ]\d{1,2}[-./ ]\d{1,4}$")


def private_spans(line):
    """(start, end) of e-mail addresses and of numbers long enough to be a phone, card or ID number."""
    found = [match.span() for match in _MAIL.finditer(line)]
    for match in _LONG_NUMBER.finditer(line):
        digits = re.sub(r"\D", "", match.group())
        if 9 <= len(digits) <= 19 and not _DATE.match(match.group().strip()):
            found.append(match.span())
    return found


def hide_private(image):
    """Black boxes over private data the text recognition finds. Returns (picture, number of boxes)."""
    from . import ocr
    picture = image.convert("RGB")
    count = 0
    draw = ImageDraw.Draw(picture)
    lines = {}
    for word in ocr.image_words(image):
        lines.setdefault(word[5:7], []).append(word)
    for words in lines.values():
        words.sort(key=lambda word: word[0])
        text, places = "", []
        for word in words:
            places.append((len(text), len(text) + len(word[4]), word))
            text += word[4] + " "
        for start, end in private_spans(text):
            hit = [word for left, right, word in places if left < end and right > start]
            pad = max(2, int(max(word[3] - word[1] for word in hit) * 0.12))
            draw.rectangle((min(w[0] for w in hit) - pad, min(w[1] for w in hit) - pad,
                            max(w[2] for w in hit) + pad, max(w[3] for w in hit) + pad), fill="black")
            count += 1
    return picture, count


_network = None


def ai_model():
    path = wc.get_resource_path(os.path.join("assets", "ai", "u2netp.onnx"))
    return path if os.path.isfile(path) else ""


def subject_mask(image):
    """How much of each pixel belongs to the subject, as a grayscale picture (U2-Net, small model)."""
    global _network
    import cv2
    import numpy
    if _network is None:
        path = ai_model()
        if not path:
            raise RuntimeError("Hapus latar AI tidak didukung di komputer ini, jadi tidak ikut dipasang.")
        # Read here, because OpenCV cannot open a path with letters outside the system code page.
        with open(path, "rb") as source:
            _network = cv2.dnn.readNetFromONNX(numpy.frombuffer(source.read(), numpy.uint8))
    small = numpy.asarray(image.convert("RGB").resize((320, 320), Image.LANCZOS), numpy.float32)
    small = (small / max(float(small.max()), 1.0) - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
    _network.setInput(small.transpose(2, 0, 1)[None].astype(numpy.float32))
    mask = _network.forward(_network.getUnconnectedOutLayersNames()[0])[0, 0]
    mask = (mask - mask.min()) / max(float(mask.max() - mask.min()), 1e-6)
    mask = numpy.clip((mask - 0.1) / 0.8, 0, 1)
    return Image.fromarray((mask * 255).astype(numpy.uint8)).resize(image.size, Image.BICUBIC)


def remove_background(image):
    result = image.convert("RGBA")
    mask = subject_mask(result)
    if mask.getextrema()[1] < 128:
        raise RuntimeError("AI tidak menemukan objek utama di foto ini.")
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        from PIL import ImageChops
        mask = ImageChops.multiply(mask, result.getchannel("A"))
    result.putalpha(mask)
    return result


# --- Ghostscript and Pandoc -------------------------------------------------
def _external(worker, command, source, extension, target):
    """Runs a program in a folder of its own with plain names, so any file name works."""
    with tempfile.TemporaryDirectory(prefix="dropora_") as folder:
        given = "in" + os.path.splitext(source)[1].lower()
        shutil.copyfile(source, os.path.join(folder, given))
        worker._run_subprocess_hidden(command(given, "out" + extension), cwd=folder, timeout_sec=900)
        made = os.path.join(folder, "out" + extension)
        if not os.path.isfile(made) or not os.path.getsize(made):
            raise RuntimeError("Konversi gagal: tidak ada hasil yang ditulis.")
        shutil.copyfile(made, target)


def _ghostscript(worker, program, action, source, target):
    options = {
        "ps_pdf": ["-sDEVICE=pdfwrite"], "pdf_to_eps": ["-sDEVICE=eps2write", "-dLastPage=1"],
        "ps_png": ["-sDEVICE=pngalpha", "-r300", "-dTextAlphaBits=4", "-dGraphicsAlphaBits=4", "-dLastPage=1"],
        "pdf_to_pdfa": ["-sDEVICE=pdfwrite", "-dPDFA=2", "-dPDFACompatibilityPolicy=1",
                        "-sColorConversionStrategy=RGB"],
    }[action]
    if os.path.splitext(source)[1].lower() == ".eps":
        options = options + ["-dEPSCrop"]
    if action == "pdf_to_pdfa":
        _pdfa(worker, program, options, source, target)
        return
    _external(worker, lambda given, made: [program, "-dSAFER", "-dBATCH", "-dNOPAUSE", "-q"] + options +
              ["-sOutputFile=" + made, given], source, ACTIONS[action][1], target)


_PDFA_DEF = """%!
[/_objdef {icc_PDFA} /type /stream /OBJ pdfmark
[{icc_PDFA} << /N 3 >> /PUT pdfmark
[{icc_PDFA} (srgb.icc) (r) file /PUT pdfmark
[/_objdef {OutputIntent_PDFA} /type /dict /OBJ pdfmark
[{OutputIntent_PDFA} << /Type /OutputIntent /S /GTS_PDFA1 /DestOutputProfile {icc_PDFA}
  /OutputConditionIdentifier (sRGB) >> /PUT pdfmark
[{Catalog} << /OutputIntents [ {OutputIntent_PDFA} ] >> /PUT pdfmark
"""


def _pdfa(worker, program, options, source, target):
    from PIL import ImageCms
    with _open(source):
        pass
    with tempfile.TemporaryDirectory(prefix="dropora_") as folder:
        shutil.copyfile(source, os.path.join(folder, "in.pdf"))
        with open(os.path.join(folder, "srgb.icc"), "wb") as out:
            out.write(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
        with open(os.path.join(folder, "def.ps"), "w") as out:
            out.write(_PDFA_DEF)
        worker._run_subprocess_hidden(
            [program, "-dSAFER", "--permit-file-read=srgb.icc", "-dBATCH", "-dNOPAUSE", "-q"] + options +
            ["-sOutputFile=out.pdf", "def.ps", "in.pdf"], cwd=folder, timeout_sec=900)
        made = os.path.join(folder, "out.pdf")
        marked = False
        if os.path.isfile(made):
            with fitz.open(made) as pdf:
                marked = "pdfaid" in pdf.get_xml_metadata() and "OutputIntents" in pdf.xref_get_keys(pdf.pdf_catalog())
        if not marked:
            raise RuntimeError("PDF ini tidak bisa dijadikan PDF/A.")
        shutil.copyfile(made, target)


def _pandoc(worker, program, source, extension, target):
    writer = {".tex": "latex", ".md": "gfm", ".html": "html"}.get(extension, extension[1:])
    reader = PANDOC_READERS.get(os.path.splitext(source)[1].lower())
    if reader is None:
        raise RuntimeError("Format ini tidak bisa dibaca Pandoc.")
    # A web page needs a title for its tab; other formats would show it in the text.
    title = ["--metadata", "pagetitle=" + os.path.splitext(os.path.basename(source))[0]] if extension == ".html" else []
    # The sandbox keeps a document from pulling in other files or web pages.
    _external(worker, lambda given, made: [program, "--sandbox", "--standalone", "-f", reader, "-t", writer] +
              title + ["-o", made, given],
              source, extension, target)
