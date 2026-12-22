# -*- coding: utf-8 -*-
# listen_player.py — RuscaLinux OS Apps 2.00.0 — GPL-3.0-or-later
#
# Il lettore dell'ascolto intensivo di RuscaEnglish: suona un pezzo di un
# file audio o video (una frase), a velocità normale o rallentata, senza
# cambiare l'altezza della voce.
#
#   * la catena dell'audio: uridecodebin → audioconvert → scaletempo →
#     audioconvert → audioresample → uscita audio;
#   * il video, se show_video è vero e c'è gtk4paintablesink (pacchetto
#     gstreamer1.0-gtk4, lo stesso di RuscaVision): un ramo queue →
#     videoconvert → gtk4paintablesink (dentro glsinkbin se c'è OpenGL), che
#     si aggiunge solo quando il file ha davvero un flusso video; la sua
#     immagine (un Gdk.Paintable) va alla finestra con on_video. Il ramo si
#     crea nel thread dell'interfaccia, in load(), e si collega dopo. Si
#     sceglie l'uscita video per nome, mai «autovideosink» né playbin: in un
#     sistema senza schermo un'uscita provata a caso può far cadere il
#     processo. Senza show_video, o senza il plugin, il video non si
#     decodifica nemmeno (autoplug-continue lo ferma prima del decodificatore)
#     e finisce in un fakesink; i sottotitoli del file mai;
#   * il pezzo si sceglie con un seek con inizio e fine: la catena si ferma
#     da sola alla fine (EOS) e si riparte con un nuovo seek, senza riaprire
#     il file;
#   * la velocità è il rate del seek; scaletempo (gstreamer1.0-plugins-good)
#     come filtro audio tiene la voce alla sua altezza: a 0,75× la frase è
#     più lenta, non più grave;
#   * solo file locali: l'indirizzo è sempre file://, costruito dal percorso.
#
# Per i test, RUSCAENGLISH_AUDIO_SINK sostituisce l'uscita audio (per
# esempio "fakesink sync=true", che rispetta i tempi senza suonare) e
# RUSCAENGLISH_VIDEO_SINK l'uscita video (on_video riceve allora None come
# immagine).
import os

import gi

gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst  # noqa: E402

MS = Gst.MSECOND
# Tipi «video/...» che sono contenitori (con dentro anche l'audio).
CONTAINERS = {"video/quicktime", "video/x-matroska", "video/webm", "video/mpegts",
              "video/x-msvideo", "video/x-flv", "video/x-ms-asf", "video/x-dv",
              "video/x-ms-wmv", "video/3gpp"}
NEEDED = ("uridecodebin", "audioconvert", "audioresample", "autoaudiosink", "fakesink")
VIDEO_SINK = "gtk4paintablesink"


class PlayerError(Exception):
    """key: chiave del testo da mostrare; detail: parole di GStreamer."""

    def __init__(self, key, detail=""):
        super().__init__(detail or key)
        self.key, self.detail = key, detail


def available():
    """GStreamer c'è e ha gli elementi che servono?"""
    # Secondo la versione dei binding, init_check restituisce (ok, argv) o ok.
    result = Gst.init_check(None)
    ok = result[0] if isinstance(result, tuple) else result
    return bool(ok and all(Gst.ElementFactory.find(n) for n in NEEDED))


def video_available():
    """Si può mostrare il video? (gtk4paintablesink e videoconvert)"""
    if os.environ.get("RUSCAENGLISH_VIDEO_SINK"):
        return bool(Gst.ElementFactory.find("videoconvert"))
    return bool(Gst.ElementFactory.find(VIDEO_SINK) and Gst.ElementFactory.find("videoconvert"))


def _make(name):
    element = Gst.ElementFactory.make(name, None)
    if element is None:
        raise PlayerError("err_no_gstreamer", name)
    return element


class SentencePlayer:
    """Un file aperto per volta. Le callback arrivano nel thread
    dell'interfaccia (dal bus di GStreamer, con il ciclo di GLib):
        on_state(playing)       True quando comincia, False quando finisce
        on_error(PlayerError)
        on_video(paintable, c'è) il file aperto ha un video da mostrare (c'è
                                vero, paintable il Gdk.Paintable o None con
                                un'uscita di prova) o no (None, False)
    show_video: si mostra il video dei file che ne hanno uno (vale dal
    load() successivo).
    """

    def __init__(self, on_state=None, on_error=None, on_video=None, show_video=False):
        if not available():
            raise PlayerError("err_no_gstreamer")
        self.on_state = on_state or (lambda playing: None)
        self.on_error = on_error or (lambda error: None)
        self.on_video = on_video or (lambda paintable, present: None)
        self.show_video = show_video
        self.pipeline = Gst.Pipeline.new("ruscaenglish-ascolto")
        self.source = None
        self.convert = _make("audioconvert")
        tempo = Gst.ElementFactory.make("scaletempo", None)
        self.keeps_pitch = tempo is not None
        chain = [self.convert] + ([tempo, _make("audioconvert")] if tempo else [])
        chain.append(_make("audioresample"))
        sink = os.environ.get("RUSCAENGLISH_AUDIO_SINK")
        chain.append(Gst.parse_launch(sink) if sink else _make("autoaudiosink"))
        for element in chain:
            self.pipeline.add(element)
        for a, b in zip(chain, chain[1:]):
            a.link(b)
        self.bus = self.pipeline.get_bus()
        self.bus.add_signal_watch()
        self._handler = self.bus.connect("message", self._on_message)
        self.path = None
        self._extras = []                # fakesink dei flussi che non si ascoltano
        self.has_audio = False
        self.has_video = False           # il ramo del video è collegato
        self._video = None               # (elementi del ramo, immagine) preparati in load()
        self._frame_ms = None            # immagine da mostrare appena il file è pronto
        self.ready = False               # file pronto (preroll finito)
        self.playing = False
        self._pending = None             # (inizio, fine, velocità) in attesa del preroll

    # ── comandi ───────────────────────────────────────────────────────────
    def load(self, path):
        """Apre un file locale; play() prima della fine dell'apertura parte
        appena il file è pronto."""
        self.stop()
        self.pipeline.set_state(Gst.State.NULL)
        if self.source is not None:
            self._drop_source()
        self.path, self.ready, self._pending, self.has_audio = path, False, None, False
        self.has_video, self._frame_ms = False, None
        self.on_video(None, False)
        self._video = self._video_branch() if self.show_video and video_available() else None
        self.source = _make("uridecodebin")
        self.source.set_property("uri", Gst.filename_to_uri(os.path.abspath(path)))
        self.source.connect("autoplug-continue", self._autoplug)
        self.source.connect("pad-added", self._pad_added)
        self.source.connect("no-more-pads", self._no_more_pads)
        self.pipeline.add(self.source)
        if self.pipeline.set_state(Gst.State.PAUSED) == Gst.StateChangeReturn.FAILURE:
            raise PlayerError("err_play", path)

    @staticmethod
    def _video_branch():
        """queue → videoconvert → uscita video, ancora fuori dalla catena.
        Restituisce (elementi, immagine)."""
        test = os.environ.get("RUSCAENGLISH_VIDEO_SINK")
        paintable = None
        if test:
            sink = Gst.parse_launch(test)
        else:
            inner = _make(VIDEO_SINK)
            paintable = inner.get_property("paintable")
            sink = inner
            # Con OpenGL il video non passa dal processore (come in RuscaVision).
            try:
                gl = paintable.get_property("gl-context")
            except TypeError:
                gl = None
            if gl is not None:
                wrapper = Gst.ElementFactory.make("glsinkbin", None)
                if wrapper is not None:
                    wrapper.set_property("sink", inner)
                    sink = wrapper
        queue = _make("queue")
        return [queue, _make("videoconvert"), sink], paintable

    def _drop_source(self):
        for element in self._extras:
            element.set_state(Gst.State.NULL)
            self.pipeline.remove(element)
        self._extras = []
        self.source.set_state(Gst.State.NULL)
        self.pipeline.remove(self.source)
        self.source = None

    def _autoplug(self, _bin, _pad, caps):
        """Si decodifica l'audio, e il video solo se lo si mostra: gli altri
        flussi (i sottotitoli, le copertine) si fermano qui. I contenitori
        (MP4, MKV...) hanno anche loro un tipo «video/...», e quelli invece
        si aprono."""
        if not caps or not caps.get_size():
            return True
        st = caps.get_structure(0)
        name = st.get_name()
        if name in CONTAINERS:
            return True
        if name == "video/mpeg" and st.has_field("systemstream"):
            if st.get_value("systemstream") is not False:
                return True
        if name.startswith("video/") and self._video is not None:
            return True
        return not name.startswith(("video/", "image/", "text/", "subpicture/",
                                    "application/x-ssa", "application/x-ass",
                                    "application/x-subtitle"))

    def _pad_added(self, _src, pad):
        caps = pad.get_current_caps() or pad.query_caps(None)
        name = caps.get_structure(0).get_name() if caps and caps.get_size() else ""
        target = self.convert.get_static_pad("sink")
        if name.startswith("audio/x-raw") and not target.is_linked():
            pad.link(target)
            self.has_audio = True
            return
        if name.startswith("video/x-raw") and self._video is not None and not self.has_video:
            elements, paintable = self._video
            for element in elements:
                self.pipeline.add(element)
                self._extras.append(element)
            for a, b in zip(elements, elements[1:]):
                a.link(b)
            for element in reversed(elements):
                element.sync_state_with_parent()
            if pad.link(elements[0].get_static_pad("sink")) == Gst.PadLinkReturn.OK:
                self.has_video = True
                GLib.idle_add(lambda: self.on_video(paintable, True) and False)
                return
        # Gli altri flussi (il video, una seconda traccia audio) finiscono
        # in un fakesink: un flusso non collegato fermerebbe il file.
        sink = _make("fakesink")
        sink.set_property("sync", False)
        sink.set_property("async", False)
        self.pipeline.add(sink)
        self._extras.append(sink)
        sink.sync_state_with_parent()
        pad.link(sink.get_static_pad("sink"))

    def _no_more_pads(self, _src):
        if not self.has_audio:
            GLib.idle_add(lambda: self._fail(PlayerError("err_no_audio", self.path or "")))
        elif self._video is not None and not self.has_video:
            self._video = None           # niente video nel file: il ramo non serve

    def _fail(self, error):
        self.pipeline.set_state(Gst.State.NULL)
        self.ready = False
        self._set_playing(False)
        self.on_error(error)
        return False

    def play(self, start_ms, end_ms, rate=1.0):
        """Suona da start_ms a end_ms, alla velocità rate (0,5–1,0)."""
        if self.path is None:
            return
        rate = max(0.5, min(1.0, float(rate)))
        if not self.ready:
            self._pending = (start_ms, end_ms, rate)
            return
        ok = self.pipeline.seek(rate, Gst.Format.TIME,
                               Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE,
                               Gst.SeekType.SET, int(start_ms) * MS,
                               Gst.SeekType.SET, int(end_ms) * MS)
        if not ok:
            self.on_error(PlayerError("err_play", self.path))
            return
        self.pipeline.set_state(Gst.State.PLAYING)
        self._set_playing(True)

    def show_frame(self, ms):
        """Con il video: mostra l'immagine al punto ms senza suonare (la
        prima immagine della frase). Se il file non è ancora pronto, appena
        lo è."""
        if self.path is None or self.playing:
            return
        if not self.ready:
            self._frame_ms = int(ms)
            return
        if self.has_video:
            self.pipeline.seek_simple(Gst.Format.TIME,
                                      Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE,
                                      int(ms) * MS)

    def stop(self):
        self._pending = None
        if self.playing:
            self.pipeline.set_state(Gst.State.PAUSED)
            self._set_playing(False)

    def duration_ms(self):
        ok, dur = self.pipeline.query_duration(Gst.Format.TIME)
        return int(dur // MS) if ok and dur > 0 else 0

    def close(self):
        self._pending = None
        self.pipeline.set_state(Gst.State.NULL)
        if self._handler:
            self.bus.disconnect(self._handler)
            self._handler = None
            self.bus.remove_signal_watch()
        if self.source is not None:
            self._drop_source()
        self.path, self.ready = None, False
        self.has_video, self._video = False, None
        self._set_playing(False)
        self.on_video(None, False)

    # ── messaggi di GStreamer ─────────────────────────────────────────────
    def _set_playing(self, value):
        if self.playing != value:
            self.playing = value
            self.on_state(value)

    def _on_message(self, _bus, msg):
        kind = msg.type
        if kind == Gst.MessageType.ASYNC_DONE and not self.ready and self.has_audio:
            self.ready = True
            if self._pending:
                start, end, rate = self._pending
                self._pending = None
                GLib.idle_add(lambda: self.play(start, end, rate) and False)
            elif self._frame_ms is not None:
                ms, self._frame_ms = self._frame_ms, None
                GLib.idle_add(lambda: self.show_frame(ms) and False)
        elif kind == Gst.MessageType.EOS:
            self.pipeline.set_state(Gst.State.PAUSED)
            self._set_playing(False)
        elif kind == Gst.MessageType.ERROR:
            err, debug = msg.parse_error()
            self._fail(PlayerError("err_play", f"{err.message}\n{debug or ''}".strip()))
