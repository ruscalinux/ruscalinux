# -*- coding: utf-8 -*-
"""
RuscaVision — scaricamento degli elenchi di canali.

Copyright (C) 2026 Nunzio Curcuruto — https://www.ruscalinux.org
Licenza: GNU GPL 3.0 o successiva.

È l'unico modulo di RuscaVision che usa la rete (specifiche, sezione 11):
scarica un elenco M3U da un indirizzo http o https scelto dall'utente
(l'elenco predefinito è quello di Free-TV), quando l'utente lo chiede o una
volta al giorno se l'ha permesso, e i loghi dei canali indicati
dall'elenco (tvg-logo), una volta sola, se l'utente non li ha spenti. Non manda nulla oltre alla richiesta:
niente identificativi, niente cookie, niente statistiche.

La visione e la registrazione dei canali non passano di qui: le fanno
GStreamer e FFmpeg, collegandosi direttamente all'emittente.
"""
import ssl
import urllib.error
import urllib.request

import tv_store as store

MAX_BYTES = 20 * 1024 * 1024        # un elenco di canali non è mai così grande
TIMEOUT = 30
MAX_LOGO_BYTES = 2 * 1024 * 1024
LOGO_TIMEOUT = 15
# Wikimedia, da cui vengono molti loghi, chiede uno user agent con un contatto.
USER_AGENT = "RuscaVision/1.99.3 (RuscaLinux; https://www.ruscalinux.org/)"


class FetchError(Exception):
    """Errore con una chiave di traduzione e il dettaglio tecnico."""

    def __init__(self, key, detail=""):
        super().__init__(detail or key)
        self.key = key
        self.detail = detail


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Segue i reindirizzamenti solo verso http e https."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not store.valid_playlist_url(newurl):
            raise FetchError("err_fetch_redirect", newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener():
    ctx = ssl.create_default_context()
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx), _Redirects())


def _download(url, limit, timeout, too_big_key, cancelled=lambda: False):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "*/*", "Accept-Encoding": "identity"})
    chunks, size = [], 0
    try:
        with _opener().open(req, timeout=timeout) as resp:
            while True:
                if cancelled():
                    raise FetchError("cancelled")
                block = resp.read(256 * 1024)
                if not block:
                    break
                size += len(block)
                if size > limit:
                    raise FetchError(too_big_key)
                chunks.append(block)
    except FetchError:
        raise
    except urllib.error.HTTPError as e:
        raise FetchError("err_fetch_http", f"HTTP {e.code} {e.reason}")
    except (urllib.error.URLError, OSError, ValueError) as e:
        reason = getattr(e, "reason", e)
        raise FetchError("err_fetch_network", str(reason))
    return b"".join(chunks)


def fetch_logo(url):
    """Scarica il logo di un canale: solo PNG, JPEG, GIF o WebP, al massimo
    2 MB. Restituisce i byte o solleva FetchError."""
    if not store.valid_logo_url(url):
        raise FetchError("err_bad_logo")
    data = _download(url, MAX_LOGO_BYTES, LOGO_TIMEOUT, "err_bad_logo")
    if not store.image_kind(data):
        raise FetchError("err_bad_logo")
    return data


def fetch_playlist(url, cancelled=lambda: False):
    """Scarica l'elenco e lo restituisce come testo. Solleva FetchError."""
    if not store.valid_playlist_url(url):
        raise FetchError("err_bad_playlist_url", url)
    text = _download(url, MAX_BYTES, TIMEOUT, "err_fetch_too_big",
                     cancelled).decode("utf-8", errors="replace")
    if "#EXTINF" not in text.upper() and not store.parse_m3u(text):
        raise FetchError("err_not_playlist")
    return text
