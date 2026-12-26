# -*- coding: utf-8 -*-
"""
HTTPS downloads that are verified before use: size limit, SHA-256, cancel, and
no partial file left behind. Python 3.8 compatible.
"""

import hashlib
import os
import ssl
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

USER_AGENT = "Dropora"


class DownloadError(Exception):
    """``code`` is a translation key suffix: network, http, size, hash, disk."""

    def __init__(self, code, detail=""):
        super(DownloadError, self).__init__(detail or code)
        self.code = code
        self.detail = detail


class Cancelled(Exception):
    pass


class _HttpsOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise URLError("redirect to an insecure address")
        return super(_HttpsOnly, self).redirect_request(req, fp, code, msg, headers, newurl)


def ssl_context():
    context = ssl.create_default_context()
    try:
        # Windows 7 often lacks newer root certificates.
        import certifi
        context.load_verify_locations(certifi.where())
    except (ImportError, OSError):
        pass
    return context


def open_url(url, timeout=20, headers=None):
    if urlsplit(url).scheme != "https":
        raise DownloadError("network", "https only")
    request = Request(url, headers=dict({"User-Agent": USER_AGENT}, **(headers or {})))
    return build_opener(_HttpsOnly(), HTTPSHandler(context=ssl_context())).open(request, timeout=timeout)


def fetch_text(url, limit=64 * 1024):
    try:
        with open_url(url) as response:
            data = response.read(limit + 1)
    except HTTPError as exc:
        raise DownloadError("http", str(exc.code))
    except (URLError, HTTPException, OSError) as exc:
        raise DownloadError("network", str(exc))
    if len(data) > limit:
        raise DownloadError("size")
    return data.decode("utf-8", "replace")


def download(url, target, sha256, progress=None, cancelled=None, max_bytes=1 << 30):
    """
    Saves ``url`` as ``target``. The file only appears under its final name
    after its SHA-256 matched. ``progress(done, total)``; total may be 0.
    """
    partial = "{0}.{1}.part".format(target, os.getpid())
    digest = hashlib.sha256()
    try:
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        with open_url(url) as response:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            with open(partial, "wb") as stream:
                while True:
                    if cancelled is not None and cancelled():
                        raise Cancelled()
                    block = response.read(256 * 1024)
                    if not block:
                        break
                    done += len(block)
                    if done > max_bytes:
                        raise DownloadError("size")
                    digest.update(block)
                    try:
                        stream.write(block)
                    except OSError as exc:
                        raise DownloadError("disk", str(exc))
                    if progress is not None:
                        progress(done, total)
        if total and done != total:
            raise DownloadError("network", "connection closed early")
        if digest.hexdigest().lower() != str(sha256).strip().lower():
            raise DownloadError("hash")
        os.replace(partial, target)
        return target
    except HTTPError as exc:
        raise DownloadError("http", str(exc.code))
    except (URLError, HTTPException, OSError) as exc:
        raise DownloadError("network", str(exc))
    finally:
        if os.path.exists(partial):
            try:
                os.remove(partial)
            except OSError:
                pass
