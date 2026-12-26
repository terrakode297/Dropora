# Third-party notices

Dropora (formerly Filee Classic) is a modified version of [Filee](https://github.com/KnifeLemon/Filee), Copyright (c) 2026 Myeonggu Kim (KnifeLemon) and Filee contributors. It was not written from scratch and is not an official Filee release.

Dropora is a combined application. Its root `LICENSE` applies AGPL-3.0-only to the application as distributed. The original Filee source attribution and MIT text are preserved in `LICENSES/FILEE-UPSTREAM-MIT.txt`.

The following components are part of the pinned Windows build. Their license texts and package notices are included under `LICENSES/`.

| Component | Pinned version | License / note |
| --- | ---: | --- |
| PyQt5 | 5.15.9 | GPL-3.0; see `LICENSES/GPL-3.0.txt` and `LICENSES/PYQT5-GPL3.txt`. [Source package](https://pypi.org/project/PyQt5/5.15.9/#files); PyQt also offers a separate commercial license. |
| Qt runtime (`PyQt5-Qt5`) | 5.15.2 | LGPL-3.0 and Qt component notices; see `LICENSES/LGPL-3.0.txt` and `LICENSES/QT-5.15.2-LICENSE.txt`. [Qt source archive](https://download.qt.io/archive/qt/5.15/5.15.2/). |
| PyQt5-sip | 12.11.1 | Riverbank SIP license; see `LICENSES/PYQT5-SIP-LICENSE.txt` and the copied package notices. |
| PyMuPDF / MuPDF | 1.22.5 | AGPL-3.0; see `LICENSES/PYMUPDF-COPYING.txt`. [Source package](https://pypi.org/project/PyMuPDF/1.22.5/); Artifex also offers a commercial license. |
| pdf2docx | 0.5.8 | GPL-3.0; see `LICENSES/PDF2DOCX-LICENSE.txt`. [Source package](https://pypi.org/project/pdf2docx/0.5.8/). This is the older pinned release, not a later release with different metadata. |
| 7-Zip Extra | 26.06 x64 | LGPL with BSD notices and an unRAR restriction; see `LICENSES/7ZIP-EXTRA-LICENSE.txt` and `engines/7zip/License.txt`. Exact source archives are linked on [7-Zip's download page](https://www.7-zip.org/download.html). |
| py7zr and codec modules | pinned in `requirements.txt` | LGPL and other package terms; see `LICENSES/PY7ZR-LICENSE.txt` and `LICENSES/python/`. |
| PyInstaller | 5.13.2 | GPL-2.0-or-later with its bootloader exception; see `LICENSES/PYINSTALLER-COPYING.txt`. |
| Python runtime | 3.8.10 x64 | PSF License; see `LICENSES/PYTHON-3.8.10-LICENSE.txt`. |

Other direct Python dependencies are:

| Component | Pinned version | Declared license |
| --- | ---: | --- |
| Pillow | 9.5.0 | HPND |
| pillow-heif | 0.13.1 | BSD-3-Clause |
| psd-tools | 1.9.28 | MIT |
| pywin32 | 306 | PSF |
| python-docx | 1.1.2 | MIT |
| OpenCV headless | 4.6.0.66 | MIT; required by pdf2docx. Its bundled third-party notices are copied from the wheel. The Windows wheel also contains an FFmpeg video I/O DLL under LGPL-2.1. |
| NumPy | 1.24.4 | BSD-3-Clause |
| qrcode | 7.4.2 | BSD |
| pyzstd | 0.15.10 | BSD-3-Clause |
| certifi | 2026.11.20 | MPL-2.0; root certificates, used unmodified |

The corresponding license and copyright files for the resolved Python build environment are copied under `LICENSES/python/`. The release environment is locked in `requirements-win7.lock.txt`; direct application dependencies are listed in `requirements.txt`.

LibreOffice, Microsoft Office/WPS, WinRAR, and the standalone FFmpeg executable used by Dropora's media tools are not bundled by this build. They are discovered or selected from the user's system and remain under their own licenses. On request, Dropora downloads the [gyan.dev FFmpeg essentials build](https://github.com/GyanD/codexffmpeg/releases) (GPL-3.0) 8.1, or 7.1.1 on Windows 7 and 8, straight from its publisher, checks its SHA-256, and stores it with its license in the user data folder.

The OpenCV wheel does bundle `opencv_videoio_ffmpeg460_64.dll`. OpenCV declares its bundled FFmpeg as LGPL-2.1. The DLL is pinned by OpenCV 4.6.0 at [opencv_3rdparty commit 65ec04d](https://github.com/opencv/opencv_3rdparty/tree/65ec04d4573dcdfa4531f0b9e67f35d8ffff873e/ffmpeg); the recorded FFmpeg library versions are libavcodec 58.134.100, libavformat 58.76.100, libavutil 56.70.100, and libswscale 5.9.100. The corresponding FFmpeg 4.4.2 source is available from [FFmpeg releases](https://ffmpeg.org/releases/ffmpeg-4.4.2.tar.xz), and the OpenCV adapter/build configuration is in [OpenCV 4.6.0's FFmpeg integration](https://github.com/opencv/opencv/blob/4.6.0/3rdparty/ffmpeg/ffmpeg.cmake). The LGPL text and OpenCV wheel's third-party notices are included under `LICENSES/python/`.

The previous `imageio-ffmpeg` package, which contained a GPL-enabled executable with undocumented corresponding-source packaging, is not in the lockfile or current build.

The v1.5.1 application payload excludes Microsoft Visual C++ and Universal CRT runtime DLLs. A compatible runtime must be installed separately from [Microsoft's official downloads](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). Windows 7 SP1 may also require the Universal CRT update. The application will not start if required system runtime files are missing. See [Microsoft's redistribution guidance](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files).

## Corresponding source

Before distributing any new binary, publish its matching Filee Classic source and build scripts, and keep the source revision, dependency lock, and binary release aligned. Source for 7-Zip is available from [7-zip.org](https://www.7-zip.org/); Qt 5.15.2, PyMuPDF, PyQt, pdf2docx, and Python package sources are available from their upstream links and package indexes. The `LICENSES/python/` directory carries notices copied from the pinned build environment.

## Release note

The combined application's AGPL-3.0-only terms apply to this repository revision and future releases. The previously published v1.0.2 assets were released before this licensing update and are not retroactively relicensed by this file.

## Color palettes

Only color values were adapted; some were adjusted for readable contrast. No logos, artwork, icons, or code were copied from these palette sources. System-style themes are not affiliated with or endorsed by the owners of the named systems.

| Theme | Palette source | License of source |
| --- | --- | --- |
| Tokyo Night | https://github.com/folke/tokyonight.nvim | Apache-2.0 |
| Gruvbox | https://github.com/morhetz/gruvbox | MIT |
| Rosé Pine | https://github.com/rose-pine/palette | MIT |
| Everforest | https://github.com/sainnhe/everforest | MIT |
| Kanagawa | https://github.com/rebelot/kanagawa.nvim | MIT |
| Solarized | https://github.com/altercation/solarized | MIT |
| Gaya KDE Plasma | https://github.com/KDE/breeze | see repository |
| Gaya Ubuntu | https://github.com/ubuntu/yaru | see repository |
| Gaya GNOME | https://github.com/GNOME/libadwaita | see repository |
| Gaya Linux Mint | https://github.com/linuxmint/mint-themes | see repository |

## OCR language data

`assets/tessdata/eng.traineddata` and `ind.traineddata` are the integer LSTM models of the [Tesseract OCR](https://github.com/tesseract-ocr/tessdata_best) project, Apache-2.0 ([license text](LICENSES/TESSDATA-APACHE-2.0.txt)). The unmodified files were taken from the npm packages `@tesseract.js-data/eng` and `@tesseract.js-data/ind` 1.0.0 (`4.0.0_best_int`). The Tesseract engine itself (Apache-2.0) is part of the bundled PyMuPDF/MuPDF binary.

## Background removal model

`assets/ai/u2netp.onnx` is the small U^2-Net model by Xuebin Qin et al. ([U-2-Net](https://github.com/xuebinqin/U-2-Net)), Apache-2.0 ([license text](LICENSES/TESSDATA-APACHE-2.0.txt)). The ONNX file was taken unmodified from the npm package `@rmbg/model-u2netp` 0.0.1 and runs in the bundled OpenCV.

## Optional engines (downloaded, not bundled)

Dropora downloads these programs only when the user asks for them, checks a pinned SHA-256, and runs them as separate programs. Each keeps its own license, stored beside it.

| Engine | License | Source |
| --- | --- | --- |
| FFmpeg | GPL-3.0 | gyan.dev builds |
| Ghostscript | AGPL-3.0 | conda-forge |
| Pandoc | GPL-2.0-or-later | conda-forge |
| ExifTool | Artistic or GPL (same terms as Perl) | npm `exiftool-vendored.exe` |

## Lucide icons

Interface icons in `filee_core/icons.py` come from Lucide 1.96.0 (https://lucide.dev), some of them derived from Feather.

```text
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
