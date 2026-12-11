"""RuscaLinux OS Apps — test di RuscaVision — 2.00.0 — GPL-3.0

Si controllano, senza interfaccia: la lettura degli elenchi M3U (anche quello
di Free-TV, con i suoi segni e le righe senza flusso), gli indirizzi
ammessi, i canali personali, i preferiti e le registrazioni programmate, lo
scaricamento di un elenco da un server HTTP locale (127.0.0.1) e la
registrazione con FFmpeg vero da un flusso HLS servito in locale, compresa
l'interruzione con «Ferma». Si controlla anche che la rete stia solo in
tv_net.py e che i testi usati esistano. Si lanciano dalla radice del
repository:
    python3 -m unittest tests/test_ruscavision.py

Il digitale terrestre si prova con un sintonizzatore finto: una cartella
/dev/dvb finta e tre programmi finti al posto di dvb-fe-tool, dvbv5-scan e
dvbv5-zap (che scrive pacchetti MPEG-TS al ritmo di un vero multiplex).

Il lettore (rusca_player.py) si prova con playbin vero e fakesink: un
canale HLS servito in locale, la FIFO del digitale terrestre e un indirizzo
che non esiste.

Senza PyGObject i test si saltano; senza FFmpeg si saltano quelli della
registrazione dei canali internet e del lettore, che saltano anche senza
GStreamer (plugin good e bad) e python3-gst-1.0.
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
TOOL = os.path.join(REPO, "apps", "ruscavision")
sys.path.insert(0, TOOL)

try:
    from gi.repository import GLib  # noqa: F401
    import tv_store as store
    import tv_net as net
    import rusca_record as record
    import rusca_dvb as dvb
except (ImportError, ValueError):
    store = net = record = dvb = None

try:
    import rusca_player as player
    from gi.repository import Gst
except (ImportError, ValueError):
    player = Gst = None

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
        self.assertEqual(record.safe_name("..."), "RuscaVision")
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



FAKE_FE = """#!/usr/bin/env python3
print("Device Fake DVB-T2 USB (/dev/dvb/adapter0/frontend0) capabilities:")
print("DVB API Version 5.11, Current v5 delivery system: DVBT")
print("Supported delivery systems: \\n    [DVBT]\\n     DVBT2")
"""
FAKE_SCAN = """#!/usr/bin/env python3
import sys
args = sys.argv[1:]
out = args[args.index("-o") + 1]
n = open(args[-1]).read().count("[CHANNEL]")
print("total", n)
for i in range(1, 4):
    print(f"Scanning frequency #{i} {474000000 + i * 8000000}", flush=True)
print("Service Rai 1, provider Rai: digital television", flush=True)
open(out, "w").write(open(sys.argv[0] + ".conf").read())
"""
FAKE_ZAP = """#!/usr/bin/env python3
import os, signal, sys, time
args = sys.argv[1:]
open(sys.argv[0] + ".log", "a").write(" ".join(args) + "\\n")
if "[" + args[-1] + "]" not in open(args[args.index("-c") + 1]).read():
    print("Can't find channel", file=sys.stderr)
    sys.exit(2)
signal.signal(signal.SIGINT, lambda *a: sys.exit(0))
packet = b"\\x47" + b"\\x00" * 187
try:
    while True:
        sys.stdout.buffer.write(packet * 200)
        sys.stdout.buffer.flush()
        time.sleep(0.05)
except BrokenPipeError:
    pass
"""
CONF = """[Rai 2]
\tSERVICE_ID = 3402
\tVIDEO_PID = 513
\tAUDIO_PID = 660
\tFREQUENCY = 482000000
\tVCHANNEL = 2
[Rai 1]
\tSERVICE_ID = 3401
\tVIDEO_PID = 512
\tAUDIO_PID = 650 651
\tFREQUENCY = 482000000
\tVCHANNEL = 1
[Rai 1]
\tSERVICE_ID = 3501
\tVIDEO_PID = 612
\tAUDIO_PID = 750
\tFREQUENCY = 642000000
[Radio1]
\tSERVICE_ID = 3601
\tAUDIO_PID = 800
\tFREQUENCY = 482000000
\tVCHANNEL = 101
[Dati]
\tSERVICE_ID = 3701
\tFREQUENCY = 482000000
"""


@unittest.skipIf(dvb is None, "serve PyGObject")
class DvbTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "dev", "adapter0"))
        open(os.path.join(self.tmp, "dev", "adapter0", "frontend0"), "w").close()
        tables = os.path.join(self.tmp, "tables")
        os.makedirs(tables)
        with open(os.path.join(tables, "it-All"), "w") as f:
            f.write("# prova\n[CHANNEL]\n\tDELIVERY_SYSTEM = DVBT\n\tFREQUENCY = 177500000\n"
                    "\tBANDWIDTH_HZ = 7000000\n[CHANNEL]\n\tDELIVERY_SYSTEM = DVBT\n"
                    "\tFREQUENCY = 474000000\n\tBANDWIDTH_HZ = 8000000\n[CHANNEL]\n"
                    "\tDELIVERY_SYSTEM = DVBT\n\tFREQUENCY = 474000000\n\tBANDWIDTH_HZ = 8000000\n")
        open(os.path.join(tables, "it-Sicilia"), "w").close()
        open(os.path.join(tables, "uk-CrystalPalace"), "w").close()
        self.saved = {k: getattr(dvb, k) for k in
                      ("DVB_DIR", "TABLES_DIR", "DVBV5_SCAN", "DVBV5_ZAP", "DVB_FE_TOOL")}
        dvb.DVB_DIR = os.path.join(self.tmp, "dev")
        dvb.TABLES_DIR = tables
        for attr, name, text in (("DVB_FE_TOOL", "dvb-fe-tool", FAKE_FE),
                                 ("DVBV5_SCAN", "dvbv5-scan", FAKE_SCAN),
                                 ("DVBV5_ZAP", "dvbv5-zap", FAKE_ZAP)):
            path = os.path.join(self.tmp, name)
            with open(path, "w") as f:
                f.write(text.replace("#!/usr/bin/env python3", "#!" + sys.executable, 1))
            os.chmod(path, 0o755)
            setattr(dvb, attr, path)
        with open(dvb.DVBV5_SCAN + ".conf", "w") as f:
            f.write(CONF)
        self.conf = os.path.join(self.tmp, "channels.conf")
        with open(self.conf, "w") as f:
            f.write(dvb.write_conf(dvb.unique_services(dvb.parse_conf(CONF))))

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(dvb, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _wait(self, cond, seconds=10):
        end = time.time() + seconds
        while not cond() and time.time() < end:
            time.sleep(0.05)
        return cond()

    def test_conf(self):
        services = dvb.unique_services(dvb.parse_conf(CONF))
        self.assertEqual([(s.name, s.lcn, s.radio) for s in services],
                         [("Rai 1", 1, False), ("Rai 2", 2, False), ("Radio1", 101, True),
                          ("Rai 1 (2)", 0, False)])
        back = dvb.parse_conf(dvb.write_conf(services))
        self.assertEqual([s.name for s in back], [s.name for s in services])
        self.assertEqual(back[0].get("AUDIO_PID"), "650 651")
        self.assertEqual(dvb.clean_name("A[b]\nc"), "A b c")
        chans = store.dvb_channels(services)
        self.assertEqual(chans[0].url, "dvb:Rai 1")
        self.assertTrue(chans[0].dvb and chans[2].radio)

    def test_dvb_addresses(self):
        self.assertFalse(store.valid_stream_url("dvb:Rai 1"))
        self.assertTrue(store.valid_channel_url("dvb:Rai 1"))
        self.assertEqual(store.parse_m3u("#EXTINF:-1,X\ndvb:Rai 1\n"), [])
        now = time.time()
        s = store.Schedule.from_dict({"name": "Rai 1", "url": "dvb:Rai 1", "start": now,
                                      "end": now + 60, "id": "abc"})
        self.assertIsNotNone(s)

    def test_tables(self):
        tables = dvb.list_tables()
        self.assertIn(("uk-CrystalPalace", "GB", "CrystalPalace"), tables)
        self.assertEqual(dvb.default_table("IT", tables), "it-All")
        self.assertEqual(dvb.default_table("FR", tables), dvb.EUROPE)
        self.assertEqual(dvb.read_table("it-All"), [(177500000, 7000000), (474000000, 8000000)])
        europe = dvb.europe_frequencies()
        self.assertIn((474000000, 8000000), europe)
        self.assertIn((177500000, 7000000), europe)
        self.assertIn((858000000, 8000000), europe)
        text = dvb.initial_file([(474000000, 8000000)], t2=True)
        self.assertEqual(text.count("[CHANNEL]"), 2)
        self.assertIn("DELIVERY_SYSTEM = DVBT2", text)
        self.assertEqual(dvb.initial_file([(474000000, 8000000)], t2=False).count("[CHANNEL]"), 1)

    def test_adapters(self):
        self.assertEqual(dvb.list_adapters(),
                         [{"index": 0, "name": "Fake DVB-T2 USB", "systems": {"DVBT", "DVBT2"}}])

    def test_scan(self):
        done, progress = [], []
        scanner = dvb.Scanner(0, "it-All", True, os.path.join(self.tmp, "work"),
                              on_progress=lambda *a: progress.append(a),
                              on_done=lambda *a: done.append(a), emit=lambda f: f())
        scanner.start()
        self.assertEqual(scanner.total, 4)                # 2 frequenze × DVB-T e DVB-T2
        self.assertTrue(self._wait(lambda: done))
        error, services, _detail = done[0]
        self.assertIsNone(error)
        self.assertEqual(len(services), 4)
        self.assertIn((3, 4, 0), progress)
        self.assertIn((None, 4, 1), progress)

    def test_watch_and_record_one_tuner(self):
        tuners = dvb.Tuners(self.conf)
        tuners.adapters = [0]
        session = tuners.session_for("Rai 1")
        fifo = dvb.FifoSink(os.path.join(self.tmp, "live.ts"))
        session.add(fifo)
        got = []

        def reader():
            with open(fifo.path, "rb") as f:
                data = f.read(188 * 400)
                got.append(data)
        threading.Thread(target=reader, daemon=True).start()
        done = []
        rec = dvb.DvbRecorder(tuners, "Rai 1", os.path.join(self.tmp, "rec"),
                              on_done=lambda *a: done.append(a), emit=lambda f: f())
        rec.start()
        self.assertIs(rec.session, session)               # un solo dvbv5-zap
        with self.assertRaises(dvb.Busy) as cm:
            tuners.session_for("Rai 2")
        self.assertEqual(cm.exception.channel, "Rai 1")
        self.assertTrue(self._wait(lambda: got and rec.bytes > 188 * 500))
        self.assertEqual(got[0][:1], b"\x47")
        session.remove(fifo)
        fifo.close()
        self.assertFalse(session.stopping)                # la registrazione la tiene viva
        rec.stop()
        self.assertTrue(self._wait(lambda: done))
        error, path, _detail = done[0]
        self.assertIsNone(error)
        self.assertTrue(path.endswith(".ts") and os.path.getsize(path) % 188 == 0)
        self.assertTrue(self._wait(lambda: session.ended))
        other = tuners.session_for("Rai 2")               # il sintonizzatore è di nuovo libero
        self.assertTrue(self._wait(lambda: other.proc is not None))
        other.stop()
        self._wait(lambda: other.ended)
        with open(dvb.DVBV5_ZAP + ".log") as f:
            calls = f.read().splitlines()
        self.assertEqual(len(calls), 2)
        self.assertIn("-p -E -o - Rai 1", calls[0])

    def test_two_tuners(self):
        os.makedirs(os.path.join(self.tmp, "dev", "adapter1"))
        open(os.path.join(self.tmp, "dev", "adapter1", "frontend0"), "w").close()
        tuners = dvb.Tuners(self.conf)
        tuners.adapters = [a["index"] for a in dvb.list_adapters()]
        a = tuners.session_for("Rai 1")
        b = tuners.session_for("Rai 2")
        self.assertEqual((a.adapter, b.adapter), (0, 1))
        tuners.stop_all()
        self.assertTrue(self._wait(lambda: a.ended and b.ended))

    def test_unknown_channel(self):
        tuners = dvb.Tuners(self.conf)
        tuners.adapters = [0]
        done = []
        rec = dvb.DvbRecorder(tuners, "Non esiste", os.path.join(self.tmp, "rec"),
                              on_done=lambda *a: done.append(a), emit=lambda f: f())
        rec.start()
        self.assertTrue(self._wait(lambda: done))
        self.assertEqual(done[0][:2], ("err_rec_nothing", ""))
        self.assertEqual(os.listdir(os.path.join(self.tmp, "rec")), [])

    def test_fifo_never_blocks(self):
        fifo = dvb.FifoSink(os.path.join(self.tmp, "nessuno.ts"))
        fifo.write(b"\x47" * 188 * 1000)                  # nessun lettore: si scarta
        self.assertEqual(fifo.bytes, 0)
        fifo.close()
        self.assertFalse(os.path.exists(fifo.path))


def _gst_has(*names):
    return Gst is not None and all(Gst.ElementFactory.find(n) is not None for n in names)


@unittest.skipUnless(_gst_has("playbin", "fakesink", "hlsdemux", "tsdemux", "souphttpsrc") and FFMPEG,
                     "servono GStreamer (good e bad), python3-gst-1.0, GTK 4 e FFmpeg")
class PlayerTest(unittest.TestCase):
    """Il lettore (rusca_player.py) con playbin vero e fakesink al posto di
    gtk4paintablesink: un canale HLS servito in locale, la FIFO del digitale
    terrestre scritta come la scrive FifoSink, un indirizzo che non esiste.
    Con Gtk.MediaFile di GTK 4.22 i primi due non partivano."""

    @classmethod
    def setUpClass(cls):
        cls.src = tempfile.mkdtemp()
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc=size=160x120:rate=25", "-f", "lavfi", "-i", "sine=frequency=440",
                        "-t", "8", "-c:v", "mpeg2video", "-c:a", "mp2", "-f", "hls", "-hls_time", "2",
                        "-hls_list_size", "0", os.path.join(cls.src, "index.m3u8")], check=True)
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc=size=160x120:rate=25", "-f", "lavfi", "-i", "sine=frequency=440",
                        "-t", "10", "-c:v", "mpeg2video", "-c:a", "mp2", "-f", "mpegts",
                        os.path.join(cls.src, "mux.ts")], check=True)
        cls.server = _Server(cls.src)

    @classmethod
    def tearDownClass(cls):
        cls.server.close()
        shutil.rmtree(cls.src, ignore_errors=True)

    def _play(self, uri, seconds, writer=None, **kw):
        events = {}
        stream = player.Player(uri, video_sink=Gst.ElementFactory.make("fakesink", None), **kw)
        stream.connect("notify::prepared", lambda s, _p: s.is_prepared() and events.setdefault(
            "prepared", (s.has_audio(), s.has_video())))
        stream.connect("notify::error", lambda s, _p: s.get_error() and events.setdefault(
            "error", s.get_error().message))
        stream.connect("notify::ended", lambda s, _p: s.get_ended() and events.setdefault("ended", True))
        if writer is not None:
            threading.Thread(target=writer, daemon=True).start()
        loop = GLib.MainLoop()
        stream.play()
        GLib.timeout_add(int(seconds * 1000), loop.quit)
        loop.run()
        stream.close()
        stream.close()                    # due volte: non deve fallire
        return events

    def test_hls(self):
        events = self._play(self.server.url("index.m3u8"), 6,
                            user_agent="RuscaVision/test", referrer="https://example.org/")
        self.assertNotIn("error", events)
        self.assertEqual(events.get("prepared"), (True, True))

    def test_dvb_fifo(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        sink = dvb.FifoSink(os.path.join(folder, "live-1.ts"))
        data = _read_bytes(os.path.join(self.src, "mux.ts"))
        stop = threading.Event()

        def write():
            # Al ritmo di un multiplex, come dvbv5-zap: finché il lettore non
            # apre la FIFO, FifoSink scarta i pezzi (si guarda la diretta).
            i = 0
            while not stop.is_set():
                sink.write(data[i:i + 3948])
                i = (i + 3948) % (len(data) - len(data) % 3948)
                time.sleep(0.005)
        events = self._play(sink.path, 5, writer=write)
        stop.set()
        sink.close()
        self.assertNotIn("error", events)
        self.assertNotIn("ended", events)     # GTK 4.22: la FIFO «lunga 0 byte» finiva subito
        self.assertEqual(events.get("prepared"), (True, True))

    def test_missing_channel(self):
        events = self._play(self.server.url("manca.m3u8"), 4)
        self.assertIn("error", events)

    def test_missing_sink(self):
        old = player.SINK
        player.SINK = "ruscavision-sink-che-non-esiste"
        try:
            with self.assertRaises(player.MissingElement):
                player.Player(self.server.url("index.m3u8"))
        finally:
            player.SINK = old

    def test_uri(self):
        self.assertEqual(player.stream_uri("/run/user/1000/ruscavision/live-1.ts"),
                         "file:///run/user/1000/ruscavision/live-1.ts")
        self.assertEqual(player.stream_uri("https://example.org/a.m3u8"), "https://example.org/a.m3u8")

    def test_no_media_file(self):
        # Gtk.MediaFile (GTK 4.22) non riproduce HLS né la FIFO: non va usato.
        self.assertNotRegex(_read(os.path.join(TOOL, "ruscavision.py")), r"MediaFile\.new")


def _read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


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

    def test_network_only_in_tv_net(self):
        for name in os.listdir(TOOL):
            if name.endswith(".py") and name != "tv_net.py":
                with self.subTest(file=name):
                    self.assertEqual(self._imports(os.path.join(TOOL, name)) & self.NETWORK, set())
        self.assertIn("urllib", self._imports(os.path.join(TOOL, "tv_net.py")))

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
        b = _read(os.path.join(REPO, "apps", "ruscavox", "style.css"))
        self.assertEqual(a, b)

    def test_versions(self):
        conf = _read(os.path.join(REPO, "release.conf"))
        version = re.search(r'^VERSION="([^"]+)"', conf, re.M).group(1)
        self.assertIn(f'APP_VERSION = "{version}"', _read(os.path.join(TOOL, "ruscavision.py")))
        self.assertIn(f'VER="{version}"', _read(os.path.join(TOOL, "make-deb.sh")))


if __name__ == "__main__":
    unittest.main()
