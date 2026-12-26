# -*- coding: utf-8 -*-
"""File types and actions of extra_ops, kept apart because they are needed at start-up."""

BOOK_EXTS = {".epub", ".mobi", ".fb2", ".xps", ".oxps"}
MAIL_EXTS = {".eml"}
POSTSCRIPT_EXTS = {".eps", ".ps", ".ai"}
# What Pandoc reads, by extension.
PANDOC_READERS = {
    ".md": "markdown", ".markdown": "markdown", ".html": "html", ".htm": "html", ".tex": "latex", ".rst": "rst",
    ".org": "org", ".docx": "docx", ".odt": "odt", ".rtf": "rtf", ".epub": "epub", ".ipynb": "ipynb",
    ".textile": "textile",
}
# action -> (suffix of the file name, extension, engine it needs or "")
EXTRA_ACTIONS = {
    "book_pdf": ("", ".pdf", ""), "book_txt": ("", ".txt", ""),
    "mail_pdf": ("", ".pdf", ""), "mail_html": ("", ".html", ""), "mail_txt": ("", ".txt", ""),
    "mail_files": ("_lampiran", ".zip", ""),
    "pdf_clean": ("_bersih", ".pdf", ""), "pdf_raster": ("_gambar", ".pdf", ""),
    "pdf_clean_scan": ("_rapi", ".pdf", ""), "pdf_2up": ("_2hal", ".pdf", ""), "pdf_4up": ("_4hal", ".pdf", ""),
    "img_hide_private": ("_aman", ".png", ""),
    "img_remove_bg": ("_tanpa_latar", ".png", ""), "img_white_bg": ("_latar_putih", ".jpg", ""),
    "pdf_to_pdfa": ("_pdfa", ".pdf", "ghostscript"), "pdf_to_eps": ("", ".eps", "ghostscript"),
    "ps_pdf": ("", ".pdf", "ghostscript"), "ps_png": ("", ".png", "ghostscript"),
    "doc_docx": ("", ".docx", "pandoc"), "doc_odt": ("", ".odt", "pandoc"), "doc_epub": ("", ".epub", "pandoc"),
    "doc_html": ("", ".html", "pandoc"), "doc_tex": ("", ".tex", "pandoc"), "doc_md": ("", ".md", "pandoc"),
}
