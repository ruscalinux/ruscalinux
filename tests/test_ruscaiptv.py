"""RuscaLinux OS Apps — test di RuscaIPTV — 1.99.3 — GPL-3.0

Si controllano, senza interfaccia: la lettura degli elenchi M3U (anche quello
di Free-TV, con i suoi segni e le righe senza flusso), gli indirizzi
ammessi, i canali personali, i preferiti e le registrazioni programmate, lo
scaricamento di un elenco da un server HTTP locale (127.0.0.1) e la
registrazione con FFmpeg vero da un flusso HLS servito in locale, compresa
l'interruzione con «Ferma». Si controlla anche che la rete stia solo in
iptv_net.py e che i testi usati esistano. Si lanciano dalla radice del
repository:
    python3 -m unittest tests/test_ruscaiptv.py

Senza PyGObject i test si saltano; senza FFmpeg si saltano quelli della
registrazione.
"""

import ast
import functools
import http.server
import json
import os
import random
import re
import shutil
import socket
import socketserver
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(REPO, "apps", "ruscaiptv")
sys.path.insert(0, TOOL)

try:
    from gi.repository import GLib  # noqa: F401
    import iptv_store as store
    import iptv_net as net
    import rusca_record as record
except (ImportError, ValueError):
    store = net = record = None

FFMPEG = shutil.which("ffmpeg")
# PNG di 1 × 1 pixel
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00"
       b"\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7"
       b"5\x81\x84\x00\x00\x00\x00IEND\xaeB`\x82")

FREE_TV = """#EXTM3U x-tvg-url="https://example.org/epg.xml.gz"
#EXTINF:-1 tvg-name="Rai 1" tvg-logo="https://i.imgur.com/x.png" tvg-id="Rai1.it" tvg-chno="1" tvg-country="IT" group-title="Italy",Rai 1
https://d3k8wzt41aflvx.cloudfront.net/RAI1/Live.m3u8
#EXTINF:-1 tvg-name="Rai 1" tvg-id="Rai1.it" tvg-country="IT" group-title="Italy",Rai 1 Ⓖ
https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=2606803&output=7
#EXTINF:-1 tvg-name="Kanali 7" tvg-country="AL" group-title="Albania",Kanali 7 Ⓢ
https://fe.tring.al/delta/105/out/u/1200_1.m3u8
#EXTINF:-1 tvg-name="ABC News Albania" tvg-country="AL" group-title="Albania",ABC News Albania Ⓣ
https://www.twitch.tv/abcnewsal
#EXTINF:-1 tvg-name="Euronews" tvg-country="AL" group-title="Albania",Euronews Albania Ⓨ
https://www.youtube.com/@EuronewsAlbania/live
#EXTINF:-1 tvg-name="WOWOW" tvg-country="JP" group-title="日本 / Japan",WOWOWライブ
[NO PUBLIC STREAM]
#EXTINF:-1 tvg-name="BBC" tvg-country="UK" group-title="UK",BBC One Ⓖ
https://vs-hls.example.co.uk/bbc_one/index.m3u8
#EXTINF:-1 group-title="News",France 24
https://static.france24.com/live/F24_EN_HI_HLS/live_web.m3u8
#EXTINF:-1 group-title="News",Copia
https://static.france24.com/live/F24_EN_HI_HLS/live_web.m3u8
"""


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_a):
        pass


class _Server:
    """Server HTTP su 127.0.0.1 che serve una cartella, in un thread."""

    def __init__(self, folder, handler=None):
        handler = handler or functools.partial(_Quiet, directory=folder)
        socketserver.TCPServer.allow_reuse_address = True
        self.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def url(self, path):
        return f"http://127.0.0.1:{self.port}/{path}"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


@unittest.skipIf(store is None, "serve PyGObject")
class M3UTest(unittest.TestCase):
    def test_free_tv(self):
        chans = store.parse_m3u(FREE_TV, "Free-TV")
        names = [c.name for c in chans]
        # «[NO PUBLIC STREAM]» e l'indirizzo ripetuto si saltano
        self.assertEqual(names, ["Rai 1", "Rai 1", "Kanali 7", "ABC News Albania",
                                 "Euronews Albania", "BBC One", "France 24"])
        rai, rai_geo, kanali, twitch, yt, bbc, f24 = chans
        self.assertEqual((rai.group, rai.country, rai.tvg_id, rai.flags), ("Italy", "IT", "Rai1.it", ()))
        self.assertEqual(rai_geo.flags, (store.FLAG_GEO,))
        self.assertEqual(kanali.flags, (store.FLAG_SD,))
        self.assertTrue(twitch.web and yt.web)
        self.assertFalse(rai.web)
        self.assertEqual(bbc.country, "GB")             # «UK» non è un codice ISO
        self.assertEqual(f24.country, "")
        self.assertTrue(all(c.source == "Free-TV" for c in chans))
        self.assertEqual(rai.logo, "https://i.imgur.com/x.png")
        self.assertEqual(rai_geo.logo, "")

    def test_logo_addresses(self):
        text = ('#EXTINF:-1 tvg-logo="file:///etc/passwd",A\nhttp://a.example/1\n'
                '#EXTINF:-1 tvg-logo="javascript:x",B\nhttp://a.example/2\n'
                '#EXTINF:-1 tvg-logo=" https://l.example/b.png ",C\nhttp://a.example/3\n')
        self.assertEqual([c.logo for c in store.parse_m3u(text)], ["", "", "https://l.example/b.png"])

    def test_unsafe_addresses_are_dropped(self):
        text = ("#EXTM3U\n#EXTINF:-1,Locale\nfile:///etc/passwd\n"
                "#EXTINF:-1,Script\njavascript:alert(1)\n#EXTINF:-1,Dati\ndata:text/plain,x\n"
                "#EXTINF:-1,Spazi\nhttp://a b/c\n#EXTINF:-1,Buono\nrtsp://cam.example/s\n"
                "#EXTINF:-1,Rtmp\nrtmp://live.example/app/key\n")
        self.assertEqual([c.name for c in store.parse_m3u(text)], ["Buono", "Rtmp"])

    def test_extended_lines(self):
        text = ("﻿#EXTM3U\r\n#EXTINF:-1 tvg-name=\"A, B\" group-title=\"X, Y\",Titolo, con virgola\r\n"
                "#EXTVLCOPT:http-user-agent=Mozilla/5.0 Prova\r\n#EXTVLCOPT:http-referrer=https://ref.example/\r\n"
                "http://s.example/a.m3u8\r\n#EXTINF:-1,Senza gruppo\r\n#EXTGRP:Dal gruppo\r\nhttp://s.example/b.ts\r\n"
                "http://s.example/senza-titolo.m3u8\n")
        a, b, c = store.parse_m3u(text)
        self.assertEqual((a.name, a.group), ("Titolo, con virgola", "X, Y"))
        self.assertEqual((a.user_agent, a.referrer), ("Mozilla/5.0 Prova", "https://ref.example/"))
        self.assertEqual((b.name, b.group, b.user_agent), ("Senza gruppo", "Dal gruppo", ""))
        self.assertEqual(c.name, "senza-titolo.m3u8")

    def test_control_characters(self):
        text = "#EXTINF:-1 group-title=\"G\x1b[31m\",Nome\x07 ‮ strano\nhttp://x.example/a\n"
        (ch,) = store.parse_m3u(text)
        self.assertNotRegex(ch.name + ch.group, r"[\x00-\x1f‮]")

    def test_never_fails(self):
        rnd = random.Random(7)
        pieces = ["#EXTM3U", "#EXTINF:-1", ",", '"', "group-title=", "http://a/", "\n", "#EXTVLCOPT:",
                  "=", "Ⓖ", "\x00", "file:///", "[NO PUBLIC STREAM]", " "]
        for _ in range(300):
            text = "".join(rnd.choice(pieces) for _ in range(rnd.randint(0, 60)))
            for ch in store.parse_m3u(text):
                self.assertTrue(store.valid_stream_url(ch.url))

    def test_round_trip(self):
        chans = [store.Channel(name='Mio "canale", 1', url="http://x.example/a.m3u8", group="Casa",
                               user_agent="UA", referrer="https://r.example/",
                               logo="https://l.example/a.png", mine=True)]
        back = store.parse_m3u(store.to_m3u(chans))
        self.assertEqual(len(back), 1)
        self.assertEqual((back[0].url, back[0].group, back[0].user_agent, back[0].referrer),
                         ("http://x.example/a.m3u8", "Casa", "UA", "https://r.example/"))
        self.assertEqual(back[0].logo, "https://l.example/a.png")
        self.assertIn("Mio", back[0].name)

    def test_groups_and_search(self):
        chans = store.parse_m3u(FREE_TV)
        codes = store.group_countries(chans)
        self.assertEqual(codes.get("Italy"), "IT")
        self.assertEqual(codes.get("UK"), "GB")
        self.assertNotIn("News", codes)
        self.assertEqual(store.search_key("Télé Ü"), "tele u")
        self.assertEqual(store.group_label("News", None), "News")

    def test_urls(self):
        self.assertTrue(store.valid_playlist_url("https://raw.githubusercontent.com/x.m3u8"))
        self.assertFalse(store.valid_playlist_url("rtsp://x/y"))
        self.assertFalse(store.valid_playlist_url("file:///home/x.m3u"))
        self.assertTrue(store.is_web_page("https://m.youtube.com/watch?v=1"))
        self.assertFalse(store.is_web_page("https://notyoutube.com/a.m3u8"))


@unittest.skipIf(store is None, "serve PyGObject")
class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = {k: getattr(store, k) for k in
                      ("DATA_DIR", "CHANNELS_FILE", "FAVORITES_FILE", "SCHEDULES_FILE", "CACHE_DIR",
                       "LOGO_DIR")}
        store.DATA_DIR = os.path.join(self.tmp, "data")
        store.CHANNELS_FILE = os.path.join(store.DATA_DIR, "channels.json")
        store.FAVORITES_FILE = os.path.join(store.DATA_DIR, "favorites.json")
        store.SCHEDULES_FILE = os.path.join(store.DATA_DIR, "schedules.json")
        store.CACHE_DIR = os.path.join(self.tmp, "cache")
        store.LOGO_DIR = os.path.join(self.tmp, "logos")

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(store, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_own_channels(self):
        s = store.Store()
        s.add_mine("Uno", "http://x.example/1.m3u8", "Casa")
        s.add_mine("Due", "rtsp://cam.example/2", logo="https://l.example/2.png")
        with self.assertRaises(ValueError):
            s.add_mine("Logo", "http://x.example/9", logo="file:///etc/passwd")
        with self.assertRaises(ValueError):
            s.add_mine("Tre", "file:///etc/passwd")
        with self.assertRaises(ValueError):
            s.add_mine("  ", "http://x.example/3")
        s.add_mine("Uno bis", "http://x.example/1.m3u8")           # stesso indirizzo: aggiorna
        self.assertEqual([c.name for c in store.Store().mine], ["Uno bis", "Due"])
        self.assertEqual(store.Store().mine[1].logo, "https://l.example/2.png")
        mode = stat.S_IMODE(os.stat(store.CHANNELS_FILE).st_mode)
        self.assertEqual(mode, 0o600)
        s.toggle_favorite("http://x.example/1.m3u8")
        s.replace_mine("http://x.example/1.m3u8", "Uno", "http://x.example/nuovo.m3u8")
        self.assertEqual(store.Store().favorites, ["http://x.example/nuovo.m3u8"])
        with self.assertRaises(ValueError):
            s.replace_mine("rtsp://cam.example/2", "Due", "http://x.example/nuovo.m3u8")
        index, ch = s.remove_mine("rtsp://cam.example/2")
        self.assertEqual(len(store.Store().mine), 1)
        s.restore_mine(index, ch)
        self.assertEqual([c.name for c in store.Store().mine], ["Uno", "Due"])
        self.assertEqual(s.import_m3u(FREE_TV), 7)
        self.assertEqual(s.import_m3u(FREE_TV), 0)
        self.assertTrue(all(c.mine for c in store.Store().mine))

    def test_broken_files(self):
        os.makedirs(store.DATA_DIR)
        for f in (store.CHANNELS_FILE, store.FAVORITES_FILE, store.SCHEDULES_FILE):
            with open(f, "w") as fh:
                fh.write("{non json")
        s = store.Store()
        self.assertEqual((s.mine, s.favorites, s.schedules), ([], [], []))
        with open(store.CHANNELS_FILE, "w") as fh:
            json.dump([{"name": "X", "url": "file:///etc/passwd"}, "testo", {"name": "Y", "url": "http://y/z"}], fh)
        self.assertEqual([c.name for c in store.Store().mine], ["Y"])

    def test_schedules(self):
        now = time.time()
        s = store.Store()
        a = store.Schedule(name="A", url="http://x/a", start=now + 60, end=now + 120)
        b = store.Schedule(name="B", url="http://x/b", start=now - 60, end=now + 60)
        c = store.Schedule(name="C", url="http://x/c", start=now - 120, end=now - 60)
        d = store.Schedule(name="D", url="http://x/d", start=now - 120, end=now + 60, state="recording")
        s.schedules = [a, b, c, d]
        s.save_schedules()
        self.assertEqual((a.due(now), b.due(now), c.due(now)), (None, "start", "missed"))
        back = store.Store().schedules
        self.assertEqual([x.name for x in back], ["A", "B", "C", "D"])
        self.assertEqual(back[3].state, "failed")      # il programma si era chiuso a metà
        self.assertIsNone(store.Schedule.from_dict({"name": "E", "url": "file:///x", "start": 1, "end": 2}))
        self.assertIsNone(store.Schedule.from_dict({"name": "E", "url": "http://x", "start": 2, "end": 1}))

    def test_logo_cache(self):
        url = "https://i.example/logo.png"
        self.assertEqual(store.logo_cached(url), (False, None))
        store.write_logo(url, PNG)
        self.assertEqual(store.logo_cached(url), (True, PNG))
        other = "https://i.example/rotto.png"
        store.write_logo(other, None)                 # non scaricabile: non si riprova subito
        self.assertEqual(store.logo_cached(other), (True, None))
        old = time.time() - store.LOGO_RETRY - 10
        os.utime(store.logo_path(other) + ".none", (old, old))
        self.assertEqual(store.logo_cached(other), (False, None))
        self.assertEqual(stat.S_IMODE(os.stat(store.LOGO_DIR).st_mode), 0o700)
        self.assertEqual(store.image_kind(PNG), "png")
        self.assertEqual(store.image_kind(b"<svg xmlns='http://www.w3.org/2000/svg'/>"), "")
        self.assertEqual(store.image_kind(b"\xff\xd8\xff\xe0rest"), "jpeg")

    def test_cache(self):
        url = "https://example.org/list.m3u8"
        self.assertIsNone(store.cache_age(url))
        store.write_cached(url, FREE_TV)
        self.assertEqual(store.read_cached(url), FREE_TV)
        self.assertLess(store.cache_age(url), 5)
        self.assertEqual(stat.S_IMODE(os.stat(store.CACHE_DIR).st_mode), 0o700)


@unittest.skipIf(store is None, "serve PyGObject")
class NetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        with open(os.path.join(self.tmp, "list.m3u8"), "w", encoding="utf-8") as f:
            f.write(FREE_TV)
        with open(os.path.join(self.tmp, "page.html"), "w") as f:
            f.write("<html>non un elenco</html>")
        with open(os.path.join(self.tmp, "logo.png"), "wb") as f:
            f.write(PNG)
        with open(os.path.join(self.tmp, "big.png"), "wb") as f:
            f.write(PNG + b"\0" * (3 * 1024 * 1024))
        self.server = _Server(self.tmp)

    def tearDown(self):
        self.server.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_fetch(self):
        text = net.fetch_playlist(self.server.url("list.m3u8"))
        self.assertEqual(len(store.parse_m3u(text)), 7)

    def test_errors(self):
        for url, key in ((self.server.url("manca.m3u8"), "err_fetch_http"),
                         (self.server.url("page.html"), "err_not_playlist"),
                         ("file:///etc/passwd", "err_bad_playlist_url"),
                         ("http://127.0.0.1:1/x.m3u8", "err_fetch_network")):
            with self.subTest(url=url):
                with self.assertRaises(net.FetchError) as cm:
                    net.fetch_playlist(url)
                self.assertEqual(cm.exception.key, key)

    def test_logo(self):
        self.assertEqual(net.fetch_logo(self.server.url("logo.png")), PNG)
        for url, key in ((self.server.url("page.html"), "err_bad_logo"),
                         (self.server.url("big.png"), "err_bad_logo"),
                         (self.server.url("manca.png"), "err_fetch_http"),
                         ("file:///etc/passwd", "err_bad_logo")):
            with self.subTest(url=url):
                with self.assertRaises(net.FetchError) as cm:
                    net.fetch_logo(url)
                self.assertEqual(cm.exception.key, key)

    def test_too_big(self):
        old = net.MAX_BYTES
        net.MAX_BYTES = 100
        try:
            with self.assertRaises(net.FetchError) as cm:
                net.fetch_playlist(self.server.url("list.m3u8"))
            self.assertEqual(cm.exception.key, "err_fetch_too_big")
        finally:
            net.MAX_BYTES = old

    def test_redirect_to_file_refused(self):
        class Redirect(_Quiet):
            def do_GET(self):
                self.send_response(302)
                self.send_header("Location", "file:///etc/passwd")
                self.end_headers()
        server = _Server(None, Redirect)
        try:
            with self.assertRaises(net.FetchError) as cm:
                net.fetch_playlist(server.url("x"))
            self.assertIn(cm.exception.key, ("err_fetch_redirect", "err_fetch_http", "err_fetch_network"))
        finally:
            server.close()


@unittest.skipIf(store is None, "serve PyGObject")
class RecordCommandTest(unittest.TestCase):
    def test_command(self):
        cmd = record.build_command("https://x.example/a.m3u8", "/tmp/o.mkv.part", "mkv", 90.7,
                                   "UA/1", "https://ref.example/")
        self.assertIn("-protocol_whitelist", cmd)
        whitelist = cmd[cmd.index("-protocol_whitelist") + 1].split(",")
        self.assertNotIn("file", whitelist)
        self.assertEqual(cmd[cmd.index("-c") + 1], "copy")
        self.assertEqual(cmd[cmd.index("-t") + 1], "90")
        self.assertEqual(cmd[cmd.index("-f") + 1], "matroska")
        self.assertEqual(cmd[cmd.index("-user_agent") + 1], "UA/1")
        self.assertEqual(cmd[cmd.index("-referer") + 1], "https://ref.example/")
        self.assertLess(cmd.index("-user_agent"), cmd.index("-i"))
        rtsp = record.build_command("rtsp://cam/s", "o.part", "ts", None, "UA")
        self.assertNotIn("-user_agent", rtsp)
        self.assertNotIn("-t", rtsp)
        self.assertEqual(rtsp[rtsp.index("-rtsp_transport") + 1], "tcp")
        self.assertEqual(rtsp[rtsp.index("-f") + 1], "mpegts")
        with self.assertRaises(ValueError):
            record.build_command("file:///etc/passwd", "o.part")

    def test_names(self):
        self.assertEqual(record.safe_name("../Rai/1: \x00 «HD»?"), "Rai 1 «HD»")
        self.assertEqual(record.safe_name("..."), "RuscaIPTV")
        tmp = tempfile.mkdtemp()
        try:
            first = record.unique_path(tmp, "a", "mkv")
            open(first, "w").close()
            open(os.path.join(tmp, "a (2).mkv.part"), "w").close()
            self.assertEqual(os.path.basename(record.unique_path(tmp, "a", "mkv")), "a (3).mkv")
        finally:
            shutil.rmtree(tmp)

    def test_progress(self):
        state = {"seconds": 0, "bytes": 0}
        for line in ("frame=10", "out_time_us=2500000", "total_size=4096", "out_time_ms=x"):
            self.assertFalse(record.parse_progress(line, state))
        self.assertTrue(record.parse_progress("progress=continue", state))
        self.assertEqual(state, {"seconds": 2.5, "bytes": 4096})


@unittest.skipIf(store is None or FFMPEG is None, "servono PyGObject e FFmpeg")
class RecordTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = tempfile.mkdtemp()
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc=size=160x120:rate=25", "-f", "lavfi", "-i", "sine=frequency=440",
                        "-t", "6", "-c:v", "mpeg2video", "-c:a", "mp2", "-f", "hls", "-hls_time", "2",
                        "-hls_list_size", "0", os.path.join(cls.src, "index.m3u8")], check=True)
        cls.server = _Server(cls.src)
        cls.old = record.FFMPEG
        record.FFMPEG = FFMPEG

    @classmethod
    def tearDownClass(cls):
        record.FFMPEG = cls.old
        cls.server.close()
        shutil.rmtree(cls.src, ignore_errors=True)

    def setUp(self):
        self.out = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.out, ignore_errors=True)

    def _record(self, url, **kw):
        done = []
        rec = record.Recorder("Canale/di prova", url, self.out, emit=lambda f: f(),
                              on_done=lambda *a: done.append(a), **kw)
        return rec, done

    def _wait(self, done, seconds=40):
        end = time.time() + seconds
        while not done and time.time() < end:
            time.sleep(0.1)
        self.assertTrue(done, "la registrazione non è finita")
        return done[0]

    def _duration(self, path):
        out = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-show_entries",
                              "format=duration", "-of", "default=nw=1:nk=1", path],
                             capture_output=True, text=True)
        return float(out.stdout.strip() or 0)

    def test_record_with_length(self):
        rec, done = self._record(self.server.url("index.m3u8"), duration=3)
        rec.start()
        error, path, _detail = self._wait(done)
        self.assertIsNone(error)
        self.assertTrue(path.endswith(".mkv") and os.path.isfile(path))
        self.assertTrue(os.path.basename(path).startswith("Canale di prova — "))
        self.assertEqual([f for f in os.listdir(self.out) if f.endswith(".part")], [])
        if shutil.which("ffprobe"):
            self.assertAlmostEqual(self._duration(path), 3, delta=1)

    def test_nothing_recorded(self):
        rec, done = self._record(self.server.url("manca.m3u8"))
        rec.start()
        error, path, _detail = self._wait(done)
        self.assertEqual((error, path), ("err_rec_nothing", ""))
        self.assertEqual(os.listdir(self.out), [])

    def test_stop_live(self):
        """Un flusso senza fine (FFmpeg che trasmette in tempo reale): «Ferma»
        chiude il file in modo pulito."""
        with socket.socket() as sock:       # una porta libera
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}/live.ts"
        live = subprocess.Popen([FFMPEG, "-loglevel", "error", "-re", "-f", "lavfi", "-i",
                                 "testsrc=size=160x120:rate=25", "-c:v", "mpeg2video", "-f", "mpegts",
                                 "-listen", "1", url], stdin=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        try:
            time.sleep(1.0)
            rec, done = self._record(url, fmt="ts")
            rec.start()
            # FFmpeg analizza i primi 5 s del flusso prima di scrivere.
            end = time.time() + 20
            while rec.seconds < 1 and time.time() < end:
                time.sleep(0.2)
            self.assertTrue(rec.running)
            rec.stop()
            error, path, detail = self._wait(done, 25)
            self.assertIsNone(error, detail)
            self.assertTrue(path.endswith(".ts"))
            self.assertGreater(os.path.getsize(path), 1000)
        finally:
            live.kill()
            live.wait()


@unittest.skipIf(store is None, "serve PyGObject")
class RulesTest(unittest.TestCase):
    NETWORK = {"urllib", "http", "socket", "requests", "ssl", "ftplib", "smtplib", "telnetlib"}

    def _imports(self, path):
        tree = ast.parse(_read(path))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module.split(".")[0])
        return names

    def test_network_only_in_iptv_net(self):
        for name in os.listdir(TOOL):
            if name.endswith(".py") and name != "iptv_net.py":
                with self.subTest(file=name):
                    self.assertEqual(self._imports(os.path.join(TOOL, name)) & self.NETWORK, set())
        self.assertIn("urllib", self._imports(os.path.join(TOOL, "iptv_net.py")))

    def test_no_shell(self):
        for name in os.listdir(TOOL):
            if name.endswith(".py"):
                text = _read(os.path.join(TOOL, name))
                self.assertNotIn("shell=True", text)
                self.assertNotIn("os.system", text)

    def test_texts_exist(self):
        en = json.loads(_read(os.path.join(TOOL, "lang", "en.json")))
        src = "".join(_read(os.path.join(TOOL, n)) for n in os.listdir(TOOL) if n.endswith(".py"))
        used = set(re.findall(r"""_\(["']([a-z0-9_]+)["']""", src))
        used |= set(re.findall(r'"(err_[a-z_]+)"', src)) - {"err_fetch"}
        used |= {f"state_{s}" for s in ("waiting", "recording", "done", "missed", "failed")}
        used |= {f"theme_{t}" for t in ("system", "light", "dark")}
        self.assertEqual(sorted(used - set(en)), [])

    def test_identical_style(self):
        a = _read(os.path.join(TOOL, "style.css"))
        b = _read(os.path.join(REPO, "apps", "ruscatranscriber", "style.css"))
        self.assertEqual(a, b)

    def test_versions(self):
        conf = _read(os.path.join(REPO, "release.conf"))
        version = re.search(r'^VERSION="([^"]+)"', conf, re.M).group(1)
        self.assertIn(f'APP_VERSION = "{version}"', _read(os.path.join(TOOL, "ruscaiptv.py")))
        self.assertIn(f'VER="{version}"', _read(os.path.join(TOOL, "make-deb.sh")))


if __name__ == "__main__":
    unittest.main()
