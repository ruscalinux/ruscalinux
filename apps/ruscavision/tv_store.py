# -*- coding: utf-8 -*-
"""
RuscaVision — elenchi di canali, canali personali e preferiti (senza GTK).

Copyright (C) 2026 Nunzio Curcuruto — https://www.ruscalinux.org
Licenza: GNU GPL 3.0 o successiva.

Questo modulo legge e scrive solo file locali: non usa la rete (la usa
soltanto tv_net.py, per scaricare gli elenchi). Si prova senza interfaccia.

  * parse_m3u()      legge un elenco M3U/M3U8 (formato «extended M3U»);
  * to_m3u()         scrive i canali personali come M3U;
  * Channel          un canale: nome, indirizzo, gruppo, paese, segni;
  * Store            canali personali, preferiti e registrazioni programmate,
                     in ~/.local/share/ruscavision/ (file JSON, permessi 0600);
  * cache_path()     dove si conserva l'ultimo elenco scaricato, per usarlo
                     anche senza rete;
  * logo_cached()    i loghi dei canali già scaricati (o falliti), che si
                     scaricano una volta sola;
  * country_name()   il nome di un paese nella lingua dell'interfaccia, con i
                     dati di iso-codes (se ci sono).
"""
import gettext
import hashlib
import json
import os
import re
import time
import unicodedata
from dataclasses import dataclass, field

from gi.repository import GLib

APP = "ruscavision"
DATA_DIR = os.path.join(GLib.get_user_data_dir(), APP)
CACHE_DIR = os.path.join(GLib.get_user_cache_dir(), APP, "playlists")
LOGO_DIR = os.path.join(GLib.get_user_cache_dir(), APP, "logos")
LOGO_RETRY = 7 * 86400          # un logo che non si è scaricato si riprova dopo una settimana
CHANNELS_FILE = os.path.join(DATA_DIR, "channels.json")
FAVORITES_FILE = os.path.join(DATA_DIR, "favorites.json")
SCHEDULES_FILE = os.path.join(DATA_DIR, "schedules.json")
DVB_CONF = os.path.join(DATA_DIR, "dvb-channels.conf")   # canali del digitale terrestre (DVBV5)
DVB_GROUP = "dvb"
DVB_PREFIX = "dvb:"                 # indirizzo interno di un canale del digitale: «dvb:Rai 1»

# L'elenco predefinito: Free-TV/IPTV, solo canali gratuiti e legali
# (trasmessi in chiaro via DVB-T, DVB-S, analogico…). Non si include nel
# pacchetto: si scarica quando l'utente lo chiede, e si può togliere.
FREE_TV_NAME = "Free-TV"
FREE_TV_URL = "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlist.m3u8"
FREE_TV_HOME = "https://github.com/Free-TV/IPTV"

# Indirizzi che si possono guardare e registrare. Gli altri (file:, data:,
# javascript:…) si scartano: un elenco scaricato non deve poter far leggere
# file del computer al lettore o a FFmpeg.
STREAM_SCHEMES = ("http", "https", "rtsp", "rtmp", "rtmps")
PLAYLIST_SCHEMES = ("http", "https")
# Pagine web (YouTube, Twitch, Dailymotion): non sono flussi; si aprono nel browser.
WEB_HOSTS = ("youtube.com", "youtu.be", "twitch.tv", "dailymotion.com", "dai.ly")

# Segni dei nomi di Free-TV (lettere cerchiate dopo il nome).
FLAG_GEO, FLAG_SD = "geo", "sd"
_FLAGS = {"Ⓖ": FLAG_GEO, "Ⓢ": FLAG_SD}
_CIRCLED = re.compile(r"[Ⓐ-ⓩ]")
# Alcuni elenchi usano codici non ISO per il paese.
_COUNTRY_FIX = {"UK": "GB", "EN": "GB"}

MAX_NAME = 120
MAX_GROUP = 80


@dataclass
class Channel:
    name: str
    url: str
    group: str = ""
    country: str = ""          # codice ISO 3166-1 alpha-2, se l'elenco lo dice
    tvg_id: str = ""
    user_agent: str = ""       # #EXTVLCOPT:http-user-agent
    referrer: str = ""         # #EXTVLCOPT:http-referrer
    logo: str = ""             # tvg-logo: indirizzo http/https di un'immagine
    flags: tuple = ()
    mine: bool = False         # canale aggiunto a mano dall'utente
    dvb: bool = False          # canale del digitale terrestre (dal sintonizzatore)
    lcn: int = 0               # numero del canale nel digitale terrestre
    radio: bool = False        # servizio solo audio del digitale
    source: str = ""           # nome dell'elenco da cui viene

    @property
    def dvb_name(self):
        return self.url[len(DVB_PREFIX):] if self.dvb else ""

    @property
    def web(self):
        """Pagina web e non flusso: si apre nel browser e non si registra."""
        return is_web_page(self.url)

    @property
    def key(self):
        return self.url


def is_web_page(url):
    host = re.sub(r"^[a-z0-9+.-]+://", "", (url or "").lower()).split("/")[0].split(":")[0]
    return any(host == h or host.endswith("." + h) for h in WEB_HOSTS)


def url_scheme(url):
    m = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*)://", (url or "").strip())
    return m.group(1).lower() if m else ""


def valid_stream_url(url):
    url = (url or "").strip()
    return (url_scheme(url) in STREAM_SCHEMES and len(url) < 4096
            and not any(c.isspace() or ord(c) < 32 for c in url))


def is_dvb_url(url):
    return (url or "").startswith(DVB_PREFIX) and len(url) > len(DVB_PREFIX)


def valid_channel_url(url):
    """Indirizzo di un canale salvato (preferiti, programmate): un flusso o
    un canale del digitale. Gli elenchi M3U non possono dare «dvb:»."""
    return valid_stream_url(url) or is_dvb_url(url)


def valid_playlist_url(url):
    url = (url or "").strip()
    return (url_scheme(url) in PLAYLIST_SCHEMES and len(url) < 4096
            and not any(c.isspace() or ord(c) < 32 for c in url))


def valid_logo_url(url):
    return valid_playlist_url(url)


def clean_text(text, limit):
    """Testo da mostrare: senza caratteri di controllo, spazi compatti."""
    text = "".join(c for c in (text or "") if unicodedata.category(c)[0] != "C")
    return re.sub(r"\s+", " ", text).strip()[:limit]


def split_flags(title):
    """«Rai 1 Ⓖ» → («Rai 1», ("geo",)). Le lettere cerchiate si tolgono tutte."""
    flags = tuple(dict.fromkeys(_FLAGS[c] for c in title if c in _FLAGS))
    return _CIRCLED.sub("", title).strip(), flags


# ── M3U ──────────────────────────────────────────────────────────────────────
_ATTR = re.compile(r'([A-Za-z0-9_-]+)="([^"]*)"')


def _extinf(line):
    """#EXTINF:-1 attr="x" …,Titolo → (attributi, titolo). La virgola che
    separa il titolo è la prima fuori dalle virgolette."""
    body = line.split(":", 1)[1] if ":" in line else ""
    quoted = False
    for i, c in enumerate(body):
        if c == '"':
            quoted = not quoted
        elif c == "," and not quoted:
            head, title = body[:i], body[i + 1:]
            break
    else:
        head, title = body, ""
    return {k.lower(): v for k, v in _ATTR.findall(head)}, title.strip()


def parse_m3u(text, source=""):
    """Canali di un elenco M3U. Le righe che non sono indirizzi validi
    (per esempio «[NO PUBLIC STREAM]» di Free-TV) si saltano, come gli
    indirizzi ripetuti. Non solleva eccezioni, qualunque testo riceva."""
    channels, seen = [], set()
    attrs, title, opts, group_line = None, "", {}, ""
    for raw in (text or "").splitlines():
        line = raw.strip().lstrip("﻿")
        if not line:
            continue
        if line.upper().startswith("#EXTINF"):
            attrs, title = _extinf(line)
            opts, group_line = {}, ""
            continue
        if line.upper().startswith("#EXTVLCOPT:"):
            key, _sep, value = line[11:].partition("=")
            opts[key.strip().lower()] = value.strip()
            continue
        if line.upper().startswith("#EXTGRP:"):
            group_line = line[8:].strip()
            continue
        if line.startswith("#"):
            continue
        url = line
        if not valid_stream_url(url) or url in seen:
            attrs, title, opts, group_line = None, "", {}, ""
            continue
        a = attrs or {}
        name, flags = split_flags(title or a.get("tvg-name", ""))
        name = clean_text(name, MAX_NAME) or clean_text(url.rsplit("/", 1)[-1], MAX_NAME) or url
        logo = (a.get("tvg-logo", "") or "").strip()
        country = clean_text(a.get("tvg-country", ""), 8).upper().split(";")[0].split(",")[0]
        country = _COUNTRY_FIX.get(country, country)
        channels.append(Channel(
            name=name, url=url,
            group=clean_text(a.get("group-title", "") or group_line, MAX_GROUP),
            country=country if re.fullmatch(r"[A-Z]{2}", country) else "",
            tvg_id=clean_text(a.get("tvg-id", ""), 120),
            user_agent=clean_text(opts.get("http-user-agent", ""), 300),
            referrer=clean_text(opts.get("http-referrer", ""), 600),
            logo=logo if valid_logo_url(logo) else "",
            flags=flags, source=source))
        seen.add(url)
        attrs, title, opts, group_line = None, "", {}, ""
    return channels


def _m3u_value(text):
    return clean_text(text, 300).replace('"', "'").replace(",", " ")


def to_m3u(channels):
    """Elenco M3U dei canali, leggibile da qualunque lettore IPTV."""
    lines = ["#EXTM3U"]
    for ch in channels:
        attrs = f'tvg-name="{_m3u_value(ch.name)}"'
        if ch.group:
            attrs += f' group-title="{_m3u_value(ch.group)}"'
        if ch.country:
            attrs += f' tvg-country="{ch.country}"'
        if ch.logo and '"' not in ch.logo:
            attrs += f' tvg-logo="{ch.logo}"'
        lines.append(f"#EXTINF:-1 {attrs},{clean_text(ch.name, MAX_NAME)}")
        if ch.user_agent:
            lines.append(f"#EXTVLCOPT:http-user-agent={ch.user_agent}")
        if ch.referrer:
            lines.append(f"#EXTVLCOPT:http-referrer={ch.referrer}")
        lines.append(ch.url)
    return "\n".join(lines) + "\n"


# ── Gruppi e paesi ───────────────────────────────────────────────────────────
_ISO_JSON = "/usr/share/iso-codes/json/iso_3166-1.json"
_iso_names = None
_iso_tr = None


def _iso():
    global _iso_names, _iso_tr
    if _iso_names is None:
        _iso_names = {}
        try:
            with open(_ISO_JSON, encoding="utf-8") as f:
                for c in json.load(f).get("3166-1", []):
                    _iso_names[c["alpha_2"]] = (c.get("common_name") or c["name"], c.get("flag", ""))
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            _iso_tr = gettext.translation("iso_3166-1", "/usr/share/locale",
                                          languages=_ui_languages())
        except OSError:
            _iso_tr = gettext.NullTranslations()
    return _iso_names, _iso_tr


def _ui_languages():
    out = []
    for name in GLib.get_language_names():
        base = name.split(".")[0].split("@")[0]
        if base not in ("C", "POSIX") and base not in out:
            out.append(base)
    return out or ["en"]


def country_name(code):
    """«IT» → «🇮🇹 Italia» (nella lingua dell'interfaccia), o "" se ignoto."""
    names, tr = _iso()
    if code not in names:
        return ""
    name, flag = names[code]
    local = tr.gettext(name)
    return f"{flag} {local}".strip()


def group_countries(channels):
    """Gruppo → paese: il paese della maggior parte dei suoi canali, se è
    almeno l'80 %. «News» e gli altri gruppi tematici non hanno paese."""
    counts = {}
    for ch in channels:
        counts.setdefault(ch.group, {})
        if ch.country:
            counts[ch.group][ch.country] = counts[ch.group].get(ch.country, 0) + 1
    totals = {}
    for ch in channels:
        totals[ch.group] = totals.get(ch.group, 0) + 1
    out = {}
    for group, by in counts.items():
        if by:
            code, n = max(by.items(), key=lambda kv: kv[1])
            if n >= 0.8 * totals[group]:
                out[group] = code
    return out


def group_label(group, code):
    """Il nome di un gruppo da mostrare: il paese tradotto, se il gruppo è un
    paese, altrimenti il nome dell'elenco."""
    if code:
        label = country_name(code)
        if label:
            return label
    return group


def user_country():
    """Paese della lingua di sistema: it_IT → IT. Serve a proporre per primo
    il gruppo dei canali del proprio paese."""
    names = list(GLib.get_language_names()) + [
        os.environ.get(k, "") for k in ("LC_ALL", "LC_TIME", "LANG")]
    for name in names:
        m = re.match(r"^[a-z]{2,3}_([A-Z]{2})", name or "")
        if m:
            return m.group(1)
    return ""


def search_key(text):
    """Testo per la ricerca: minuscolo e senza accenti («Télé» trova «tele»)."""
    text = unicodedata.normalize("NFKD", (text or "").casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


# ── Cache degli elenchi ──────────────────────────────────────────────────────
def cache_path(url):
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
    return os.path.join(CACHE_DIR, digest + ".m3u8")


def cache_age(url):
    """Secondi dall'ultimo scaricamento, o None se non c'è."""
    try:
        return max(0.0, time.time() - os.path.getmtime(cache_path(url)))
    except OSError:
        return None


def read_cached(url):
    try:
        with open(cache_path(url), encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def write_cached(url, text):
    os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
    path = cache_path(url)
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def dvb_channels(services):
    """Canali dai servizi del sintonizzatore (rusca_dvb.Service)."""
    return [Channel(name=s.name, url=DVB_PREFIX + s.name, group=DVB_GROUP, dvb=True,
                    lcn=s.lcn, radio=s.radio, source="DVB") for s in services]


def read_dvb_conf():
    try:
        with open(DVB_CONF, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def write_dvb_conf(text):
    os.makedirs(os.path.dirname(DVB_CONF), mode=0o700, exist_ok=True)
    tmp = DVB_CONF + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, DVB_CONF)


def logo_path(url):
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:32]
    return os.path.join(LOGO_DIR, digest)


def logo_cached(url):
    """(True, byte) se il logo è in cache; (True, None) se di recente non si
    è potuto scaricare; (False, None) se va scaricato."""
    path = logo_path(url)
    try:
        with open(path + ".img", "rb") as f:
            return True, f.read()
    except OSError:
        pass
    try:
        if time.time() - os.path.getmtime(path + ".none") < LOGO_RETRY:
            return True, None
    except OSError:
        pass
    return False, None


def write_logo(url, data):
    """Salva il logo (byte dell'immagine) o, con data None, il fallimento."""
    os.makedirs(LOGO_DIR, mode=0o700, exist_ok=True)
    path = logo_path(url) + (".img" if data else ".none")
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(data or b"")
    os.replace(tmp, path)


def image_kind(data):
    """Formato di un'immagine dai primi byte: png, jpeg, gif, webp o "".
    Altri formati (SVG compreso) non si accettano."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return ""


def read_local_playlist(path, limit=20 * 1024 * 1024):
    """Elenco su disco (scelto dall'utente). Al massimo `limit` byte."""
    with open(path, "rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError("too big")
    return data.decode("utf-8", errors="replace")


# ── Dati dell'utente ─────────────────────────────────────────────────────────
def _read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


class Store:
    """Canali personali, preferiti e registrazioni programmate."""

    def __init__(self):
        self.mine = []
        for item in _read_json(CHANNELS_FILE, []):
            if not isinstance(item, dict):
                continue
            url = str(item.get("url", "")).strip()
            name = clean_text(str(item.get("name", "")), MAX_NAME)
            if valid_stream_url(url) and name and all(c.url != url for c in self.mine):
                self.mine.append(Channel(
                    name=name, url=url, group=clean_text(str(item.get("group", "")), MAX_GROUP),
                    user_agent=clean_text(str(item.get("user_agent", "")), 300),
                    referrer=clean_text(str(item.get("referrer", "")), 600),
                    logo=str(item.get("logo", "")) if valid_logo_url(str(item.get("logo", ""))) else "",
                    mine=True))
        self.favorites = [u for u in _read_json(FAVORITES_FILE, []) if isinstance(u, str)]
        self.schedules = [s for s in (Schedule.from_dict(d) for d in _read_json(SCHEDULES_FILE, []))
                          if s is not None]

    # canali personali
    def save_mine(self):
        _write_json(CHANNELS_FILE, [
            {"name": c.name, "url": c.url, "group": c.group,
             "user_agent": c.user_agent, "referrer": c.referrer, "logo": c.logo}
            for c in self.mine])

    def add_mine(self, name, url, group="", user_agent="", referrer="", logo=""):
        """Aggiunge (o aggiorna, se l'indirizzo c'è già) un canale personale."""
        url = (url or "").strip()
        name = clean_text(name, MAX_NAME)
        if not valid_stream_url(url):
            raise ValueError("url")
        if not name:
            raise ValueError("name")
        logo = (logo or "").strip()
        if logo and not valid_logo_url(logo):
            raise ValueError("logo")
        ch = Channel(name=name, url=url, group=clean_text(group, MAX_GROUP),
                     user_agent=clean_text(user_agent, 300),
                     referrer=clean_text(referrer, 600), logo=logo, mine=True)
        for i, old in enumerate(self.mine):
            if old.url == url:
                self.mine[i] = ch
                break
        else:
            self.mine.append(ch)
        self.save_mine()
        return ch

    def replace_mine(self, old_url, name, url, group="", user_agent="", referrer="", logo=""):
        """Modifica un canale personale (anche l'indirizzo)."""
        url = (url or "").strip()
        if not valid_stream_url(url):
            raise ValueError("url")
        if not clean_text(name, MAX_NAME):
            raise ValueError("name")
        logo = (logo or "").strip()
        if logo and not valid_logo_url(logo):
            raise ValueError("logo")
        if url != old_url and any(c.url == url for c in self.mine):
            raise ValueError("duplicate")
        for i, old in enumerate(self.mine):
            if old.url == old_url:
                self.mine[i] = Channel(name=clean_text(name, MAX_NAME), url=url,
                                       group=clean_text(group, MAX_GROUP),
                                       user_agent=clean_text(user_agent, 300),
                                       referrer=clean_text(referrer, 600), logo=logo,
                                       mine=True)
                if old_url in self.favorites and url != old_url:
                    self.favorites[self.favorites.index(old_url)] = url
                    self.save_favorites()
                self.save_mine()
                return self.mine[i]
        raise KeyError(old_url)

    def remove_mine(self, url):
        """Toglie un canale personale; restituisce (posizione, canale) per Annulla."""
        for i, ch in enumerate(self.mine):
            if ch.url == url:
                del self.mine[i]
                self.save_mine()
                return i, ch
        return None

    def restore_mine(self, index, ch):
        if all(c.url != ch.url for c in self.mine):
            self.mine.insert(min(index, len(self.mine)), ch)
            self.save_mine()

    def import_m3u(self, text):
        """Canali di un file M3U aggiunti ai personali; restituisce quanti."""
        added = 0
        known = {c.url for c in self.mine}
        for ch in parse_m3u(text):
            if ch.url in known:
                continue
            ch.mine, ch.source, ch.flags = True, "", ()
            self.mine.append(ch)
            known.add(ch.url)
            added += 1
        if added:
            self.save_mine()
        return added

    # preferiti
    def save_favorites(self):
        _write_json(FAVORITES_FILE, self.favorites)

    def is_favorite(self, url):
        return url in self.favorites

    def toggle_favorite(self, url):
        if url in self.favorites:
            self.favorites.remove(url)
        else:
            self.favorites.append(url)
        self.save_favorites()
        return url in self.favorites

    # registrazioni programmate
    def save_schedules(self):
        _write_json(SCHEDULES_FILE, [s.to_dict() for s in self.schedules])


@dataclass
class Schedule:
    """Una registrazione programmata: canale, inizio e fine (secondi epoch)."""
    name: str
    url: str
    start: float
    end: float
    user_agent: str = ""
    referrer: str = ""
    state: str = "waiting"     # waiting, recording, done, missed, failed
    ident: str = field(default_factory=lambda: hashlib.sha256(
        f"{time.time()}{os.getpid()}{os.urandom(8).hex()}".encode()).hexdigest()[:12])

    def to_dict(self):
        return {"name": self.name, "url": self.url, "start": self.start, "end": self.end,
                "user_agent": self.user_agent, "referrer": self.referrer,
                "state": self.state, "id": self.ident}

    @staticmethod
    def from_dict(d):
        try:
            s = Schedule(name=clean_text(str(d["name"]), MAX_NAME), url=str(d["url"]),
                         start=float(d["start"]), end=float(d["end"]),
                         user_agent=clean_text(str(d.get("user_agent", "")), 300),
                         referrer=clean_text(str(d.get("referrer", "")), 600),
                         state=str(d.get("state", "waiting")), ident=str(d.get("id", ""))[:24])
        except (KeyError, TypeError, ValueError):
            return None
        if not valid_channel_url(s.url) or s.end <= s.start or not s.ident:
            return None
        if s.state == "recording":       # il programma si era chiuso a metà
            s.state = "failed"
        if s.state not in ("waiting", "done", "missed", "failed"):
            s.state = "waiting"
        return s

    def due(self, now):
        """Che cosa fare adesso: "start" (con i secondi che restano), "missed" o None."""
        if self.state != "waiting":
            return None
        if now >= self.end:
            return "missed"
        if now >= self.start:
            return "start"
        return None
