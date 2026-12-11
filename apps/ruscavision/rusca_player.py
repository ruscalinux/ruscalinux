# -*- coding: utf-8 -*-
"""
RuscaVision — il lettore dei canali: GStreamer dentro un Gtk.MediaStream.

Copyright (C) 2026 Nunzio Curcuruto — https://www.ruscalinux.org
Licenza: GNU GPL 3.0 o successiva.

Perché non Gtk.MediaFile: fino a GTK 4.20 Gtk.MediaFile passava a GStreamer
l'indirizzo del file, e GStreamer apriva da sé la rete (HLS, RTSP…) o la
FIFO del digitale terrestre. Da GTK 4.22 Gtk.MediaFile apre il file con GIO
(`g_file_read`) e dà a GStreamer solo i byte (`giostreamsrc`): un elenco
HLS non può funzionare così (i pezzi del video hanno i loro indirizzi), un
indirizzo `https` che GIO non apre dà un flusso vuoto, e di una FIFO GIO
dice che è lunga 0 byte, quindi finisce subito.

Qui `playbin` riceve l'indirizzo vero, come prima, e disegna con
`gtk4paintablesink` (pacchetto gstreamer1.0-gtk4). Player è un
Gtk.MediaStream: Gtk.Video, i comandi del volume e i segnali che la
finestra usa (prepared, error, ended) restano quelli di prima, con
qualunque versione di GTK.

Il modulo non apre connessioni da sé: la rete la usa GStreamer, solo verso
l'indirizzo del canale scelto (specifiche, sezioni 1.11 e 11).
"""

import gi

gi.require_version("Gst", "1.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gst, Gtk  # noqa: E402

Gst.init(None)

SINK = "gtk4paintablesink"
FALLBACK_MS = 1500        # flussi live: attesa fra il primo flusso e «pronto»


class MissingElement(Exception):
    """Manca un elemento di GStreamer (il nome è in `element`)."""

    def __init__(self, element, package):
        super().__init__(f"GStreamer: {element} ({package})")
        self.element = element
        self.package = package


def stream_uri(url_or_path):
    """L'indirizzo da dare a playbin: un percorso (la FIFO) diventa file://."""
    if url_or_path.startswith("/"):
        return Gst.filename_to_uri(url_or_path)
    return url_or_path


class Player(Gtk.MediaStream):
    """Un canale: playbin con gtk4paintablesink, come Gtk.MediaStream.

    `video_sink` serve ai test (per esempio fakesink): senza, si usa
    gtk4paintablesink, dentro glsinkbin se la scheda grafica lo permette.
    """

    def __init__(self, uri, user_agent="", referrer="", video_sink=None):
        super().__init__()
        self.uri = stream_uri(uri)
        self.user_agent = user_agent
        self.referrer = referrer
        self.paintable = None
        self._paintable_ids = []
        self.playbin = Gst.ElementFactory.make("playbin", None)
        if self.playbin is None:
            raise MissingElement("playbin", "gstreamer1.0-plugins-base")
        if video_sink is None:
            video_sink = self._paintable_sink()
        self.playbin.set_property("video-sink", video_sink)
        self.playbin.set_property("uri", self.uri)
        self.playbin.connect("source-setup", self._on_source_setup)
        # Di solito il flusso è pronto quando playbin arriva in pausa (ha
        # letto l'inizio, quindi conosce audio e video). Con RTSP e gli altri
        # flussi «live» la pausa arriva prima dei dati: quando compaiono
        # audio o video si aspetta un attimo che arrivino tutti e due
        # (segnali dei thread di GStreamer, quindi idle_add).
        self._fallback = 0
        for signal in ("video-changed", "audio-changed"):
            self.playbin.connect(signal, lambda _p: GLib.idle_add(self._arm_fallback))
        self.bus = self.playbin.get_bus()
        self.bus.add_signal_watch()
        self._bus_id = self.bus.connect("message", self._on_message)
        self._prepared = False
        self._closed = False

    # ── video ─────────────────────────────────────────────────────────────
    def _paintable_sink(self):
        sink = Gst.ElementFactory.make(SINK, None)
        if sink is None:
            raise MissingElement(SINK, "gstreamer1.0-gtk4")
        self.paintable = sink.get_property("paintable")
        self._paintable_ids = [
            self.paintable.connect("invalidate-contents", lambda _p: self.invalidate_contents()),
            self.paintable.connect("invalidate-size", lambda _p: self.invalidate_size()),
        ]
        # Con OpenGL il video non passa dal processore (uso consigliato dal
        # plugin); senza, gtk4paintablesink lavora da solo.
        try:
            gl = self.paintable.get_property("gl-context")
        except TypeError:
            gl = None
        if gl is not None:
            bin_ = Gst.ElementFactory.make("glsinkbin", None)
            if bin_ is not None:
                bin_.set_property("sink", sink)
                return bin_
        return sink

    def do_snapshot(self, snapshot, width, height):
        if self.paintable is not None:
            self.paintable.snapshot(snapshot, width, height)

    def do_get_current_image(self):
        if self.paintable is not None:
            return self.paintable.get_current_image()
        return Gdk.Paintable.new_empty(0, 0)

    def do_get_intrinsic_width(self):
        return self.paintable.get_intrinsic_width() if self.paintable is not None else 0

    def do_get_intrinsic_height(self):
        return self.paintable.get_intrinsic_height() if self.paintable is not None else 0

    def do_get_intrinsic_aspect_ratio(self):
        return self.paintable.get_intrinsic_aspect_ratio() if self.paintable is not None else 0.0

    # ── comandi ───────────────────────────────────────────────────────────
    def do_play(self):
        if self._closed:
            return False
        return self.playbin.set_state(Gst.State.PLAYING) != Gst.StateChangeReturn.FAILURE

    def do_pause(self):
        if not self._closed:
            self.playbin.set_state(Gst.State.PAUSED)

    def do_seek(self, _timestamp):
        self.seek_failed()            # televisione in diretta: non si sposta

    def do_update_audio(self, muted, volume):
        if not self._closed:
            self.playbin.set_property("volume", max(0.0, min(1.0, volume)))
            self.playbin.set_property("mute", muted)

    def close(self):
        """Ferma GStreamer e libera il sintonizzatore, la rete e la FIFO."""
        if self._closed:
            return
        self._closed = True
        if self._fallback:
            GLib.source_remove(self._fallback)
            self._fallback = 0
        self.playbin.set_state(Gst.State.NULL)
        if self._bus_id:
            self.bus.disconnect(self._bus_id)
            self._bus_id = 0
        self.bus.remove_signal_watch()
        for handler in self._paintable_ids:
            self.paintable.disconnect(handler)
        self._paintable_ids = []

    # ── GStreamer ─────────────────────────────────────────────────────────
    def _on_source_setup(self, _playbin, source):
        """User agent e referrer del canale (#EXTVLCOPT), se l'elenco li dà."""
        names = {p.name for p in source.list_properties()}
        if self.user_agent and "user-agent" in names:
            source.set_property("user-agent", self.user_agent)
        if self.referrer and "extra-headers" in names:
            headers = Gst.Structure.new_empty("extra-headers")
            headers.set_value("Referer", self.referrer)
            source.set_property("extra-headers", headers)

    def _on_message(self, _bus, msg):
        if self._closed:
            return
        kind = msg.type
        if kind == Gst.MessageType.ERROR:
            err, debug = msg.parse_error()
            if debug:
                err = GLib.Error(f"{err.message}\n{debug}", err.domain, err.code)
            self.playbin.set_state(Gst.State.NULL)
            self.gerror(err)
        elif kind == Gst.MessageType.EOS:
            self.stream_ended()
        elif kind == Gst.MessageType.STATE_CHANGED and msg.src == self.playbin:
            _old, new, _pending = msg.parse_state_changed()
            if new in (Gst.State.PAUSED, Gst.State.PLAYING):
                self._prepare()

    def _arm_fallback(self):
        if not self._prepared and not self._closed and not self._fallback:
            self._fallback = GLib.timeout_add(FALLBACK_MS, self._fallback_done)
        return False

    def _fallback_done(self):
        self._fallback = 0
        return self._prepare()

    def _prepare(self):
        """Pronto quando playbin ha i flussi: la finestra mostra il video."""
        if self._prepared or self._closed:
            return False
        n_audio = self.playbin.get_property("n-audio")
        n_video = self.playbin.get_property("n-video")
        if n_audio == 0 and n_video == 0:
            return False              # non ha ancora letto niente: si aspetta
        self._prepared = True
        self.stream_prepared(n_audio > 0, n_video > 0, False, 0)
        return False
