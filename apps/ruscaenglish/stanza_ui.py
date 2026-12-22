# -*- coding: utf-8 -*-
# stanza_ui.py — RuscaEnglish 2.00.0 — GPL-3.0-or-later
#
# «La stanza»: la pagina della serie nella finestra di RuscaEnglish.
#
#   * il disegno della stanza e dell'universo neuronale (Cairo): buia finché
#     manca il nome; un neurone acceso per ogni espressione capita e per
#     ogni parola del ripasso;
#   * la prima scena è quella che manca: che cosa importare per accendere
#     la stanza, e il nome del padrone di casa;
#   * le quattro tappe di ogni notte: la scena (scritta dal modello, letta
#     da Piper, ascoltata frase per frase nella pagina dell'ascolto),
#     «Che cosa vuol dire davvero?», il biglietto sulla scrivania, la
#     risposta a voce (Vosk); poi la notte finisce.
#
# Le parti pesanti non stanno qui: stanza_world.py (stato), stanza_script.py
# (richieste e controlli), stanza_voice.py (Piper), english_translate.py
# (llama-server), english_voice.py (Vosk).
import math
import os
import random

from gi.repository import Adw, GLib, Gtk

try:
    from . import english_translate as translate
    from . import english_voice as voice
    from . import rusca_models as models
    from . import stanza_script as script
    from . import stanza_voice as svoice
    from . import stanza_world as world
except ImportError:
    import english_translate as translate
    import english_voice as voice
    import rusca_models as models
    import stanza_script as script
    import stanza_voice as svoice
    import stanza_world as world

try:
    import listen_player as player
except (ImportError, ValueError):
    player = None

NODES = 180                      # i neuroni disegnati (i primi si accendono prima)
STEP_ICONS = {"scene": "audio-headphones-symbolic", "meaning": "dialog-question-symbolic",
              "note": "document-edit-symbolic", "voice": "audio-input-microphone-symbolic"}
NEEDS = {"need_llm": "llm", "need_piper": "piper", "need_vosk": "vosk"}


def scene_path(night):
    return os.path.join(world.state_dir(), "notti", f"notte-{int(night)}.wav")


def scene_key(night):
    return f"scena|{int(night)}"


class Universe(Gtk.DrawingArea):
    """La stanza vista dalla porta: una finestra con la luna, la scrivania e,
    al centro, l'universo neuronale. Le posizioni dei neuroni sono sempre le
    stesse (seme fisso)."""

    def __init__(self):
        super().__init__(content_height=240, hexpand=True)
        rng = random.Random(1926)
        self.nodes = []
        for i in range(NODES):
            # Una spirale larga con un po' di disordine: i primi al centro.
            a = i * 2.39996 + rng.uniform(-0.3, 0.3)
            r = 0.08 + 0.9 * math.sqrt(i / NODES) + rng.uniform(-0.03, 0.03)
            self.nodes.append((math.cos(a) * r, math.sin(a) * r * 0.62, rng.random()))
        self.lit = 0
        self.awake = False
        self.colors = [(0.36, 0.78, 0.62), (0.95, 0.75, 0.35), (0.85, 0.42, 0.62)]
        self.set_draw_func(self._draw)
        self.update_property([Gtk.AccessibleProperty.LABEL], [""])

    def show(self, lit, awake, colors, description):
        self.lit, self.awake = lit, awake
        self.colors = colors or self.colors
        self.update_property([Gtk.AccessibleProperty.LABEL], [description])
        self.queue_draw()

    def _draw(self, _area, cr, w, h):
        # La stanza: buio blu, una finestra con la luna, la scrivania.
        cr.set_source_rgb(0.05, 0.06, 0.12)
        cr.rectangle(0, 0, w, h)
        cr.fill()
        cr.set_source_rgb(0.10, 0.12, 0.22)
        cr.rectangle(w * 0.07, h * 0.12, w * 0.13, h * 0.42)
        cr.fill()
        cr.set_source_rgb(0.85, 0.86, 0.78)
        cr.arc(w * 0.155, h * 0.24, min(w, h) * 0.035, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(0.12, 0.09, 0.08)
        cr.rectangle(w * 0.68, h * 0.70, w * 0.26, h * 0.06)
        cr.fill()
        cr.rectangle(w * 0.70, h * 0.76, w * 0.02, h * 0.2)
        cr.rectangle(w * 0.90, h * 0.76, w * 0.02, h * 0.2)
        cr.fill()
        # L'universo neuronale.
        cx, cy, s = w * 0.5, h * 0.46, min(w * 0.36, h * 0.62)
        pts = [(cx + x * s, cy + y * s, j) for x, y, j in self.nodes]
        lit = min(self.lit, NODES) if self.awake else 0
        cr.set_line_width(1)
        for i in range(1, lit):
            x0, y0, _ = pts[i]
            x1, y1, _ = pts[int(i * 0.62)]
            r, g, b = self.colors[i % len(self.colors)]
            cr.set_source_rgba(r, g, b, 0.25)
            cr.move_to(x0, y0)
            cr.line_to(x1, y1)
            cr.stroke()
        for i, (x, y, j) in enumerate(pts):
            if i < lit:
                r, g, b = self.colors[i % len(self.colors)]
                glow = 3 + 3 * j
                cr.set_source_rgba(r, g, b, 0.18)
                cr.arc(x, y, glow * 2, 0, 2 * math.pi)
                cr.fill()
                cr.set_source_rgba(r, g, b, 0.95)
                cr.arc(x, y, 1.6 + j, 0, 2 * math.pi)
                cr.fill()
            else:
                cr.set_source_rgba(0.5, 0.55, 0.75, 0.10 if self.awake else 0.05)
                cr.arc(x, y, 1.2, 0, 2 * math.pi)
                cr.fill()
        # I tre, quando la stanza è accesa: tre luci intorno all'universo.
        if self.awake:
            for k, (r, g, b) in enumerate(self.colors[:3]):
                a = -math.pi / 2 + k * 2 * math.pi / 3
                x, y = cx + math.cos(a) * s * 1.08, cy + math.sin(a) * s * 0.5
                for rad, alpha in ((16, 0.12), (9, 0.3), (4, 0.9)):
                    cr.set_source_rgba(r, g, b, alpha)
                    cr.arc(x, y, rad, 0, 2 * math.pi)
                    cr.fill()


class RoomPage(Gtk.ScrolledWindow):
    """La pagina «La stanza». win è la finestra di RuscaEnglish: da lì
    arrivano il modello scelto, il traduttore (llama-server), Vosk, il
    ripasso e la pagina dell'ascolto."""

    def __init__(self, win, tr, lang):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        self.win, self._, self.lang = win, tr, lang
        self.chars = world.characters()
        self.exprs = world.expressions()
        self.state = world.load_state()
        self.renderer = svoice.Renderer(on_progress=self._on_render_progress)
        self.repeater = voice.Repeater(self._on_heard_partial, self._on_heard)
        self.room_player = None
        self.busy = ""                       # che cosa sta facendo, o ""
        self.dialog = None
        self._build()

    # ── costruzione ──────────────────────────────────────────────────────
    def _build(self):
        _ = self._
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        back = Gtk.Button(action_name="win.back", halign=Gtk.Align.START)
        back.set_child(Adw.ButtonContent(icon_name="go-previous-symbolic", label=_("back")))
        back.add_css_class("flat")
        box.append(back)
        frame = Gtk.Frame(child=None)
        frame.add_css_class("card")
        frame.set_overflow(Gtk.Overflow.HIDDEN)
        self.universe = Universe()
        frame.set_child(self.universe)
        box.append(frame)

        head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.title = Gtk.Label(xalign=0, wrap=True)
        self.title.add_css_class("title-2")
        self.clue = Gtk.Label(xalign=0, wrap=True)
        self.clue.add_css_class("dim-label")
        self.neurons = Gtk.Label(xalign=0)
        self.neurons.add_css_class("caption")
        self.neurons.add_css_class("dim-label")
        for w in (self.title, self.clue, self.neurons):
            head.append(w)
        box.append(head)

        self.dark = Adw.PreferencesGroup(title=_("room_dark_title"),
                                         description=_("room_dark_desc"))
        self._dark_rows = []

        self.who = Adw.PreferencesGroup(title=_("room_who_title"),
                                        description=_("room_who_desc"))
        self.name_row = Adw.EntryRow(title=_("room_name"), show_apply_button=True)
        self.name_row.connect("apply", lambda r: self.set_name(r.get_text()))
        self.who.add(self.name_row)
        box.append(self.who)

        self.steps = Adw.PreferencesGroup(title=_("room_tonight"))
        self.step_rows = {}
        for step in world.STEPS:
            row = Adw.ActionRow(title=_(f"step_{step}"), subtitle=_(f"step_{step}_sub"),
                                activatable=True, subtitle_lines=0)
            icon = Gtk.Image(icon_name=STEP_ICONS[step])
            row.add_prefix(icon)
            mark = Gtk.Image(icon_name="object-select-symbolic")
            mark.add_css_class("success")
            row.add_suffix(mark)
            row.connect("activated", lambda _r, s=step: self.open_step(s))
            self.steps.add(row)
            self.step_rows[step] = (row, mark)
        box.append(self.steps)

        self.status = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        self.spinner = Adw.Spinner() if hasattr(Adw, "Spinner") else Gtk.Spinner(spinning=True)
        self.status_label = Gtk.Label(wrap=True)
        self.status_label.add_css_class("dim-label")
        self.status.append(self.spinner)
        self.status.append(self.status_label)
        box.append(self.status)

        self.end_btn = Gtk.Button(halign=Gtk.Align.CENTER)
        self.end_btn.add_css_class("pill")
        self.end_btn.add_css_class("suggested-action")
        self.end_btn.connect("clicked", lambda _b: self.finish_night())
        box.append(self.end_btn)
        box.append(self.dark)

        clamp = Adw.Clamp(maximum_size=720, child=box, margin_top=18, margin_bottom=24,
                          margin_start=12, margin_end=12)
        self.set_child(clamp)

    # ── stato ────────────────────────────────────────────────────────────
    def requirements(self):
        llm = bool(self.win.cfg["llm_model"]) and bool(translate.engine.find_binary())
        piper_ok = svoice.available() and bool(svoice.english_voices())
        return world.requirements(self.win.voice_missing is None, llm, piper_ok)

    def save(self):
        try:
            world.save_state(self.state)
        except OSError as e:
            self.win.toasts.add_toast(Adw.Toast(title=self._("save_error") + f": {e}", timeout=6))

    def refresh(self):
        _ = self._
        reqs = self.requirements()
        equipped = world.lit(reqs)
        awake = bool(self.state["name"])
        plan = world.night_plan(self.state["night"])
        night = world.tonight(self.state)
        n = world.neurons(self.state, self.win.review)
        self.universe.show(n, awake, [tuple(c["color"]) for c in self.chars],
                           _("room_universe", n=n))
        self.title.set_label(_("room_night", n=plan["n"],
                               title=world.localized(plan["title"], self.lang)))
        clue = world.localized(plan.get("clue"), self.lang)
        self.clue.set_label(clue)
        self.clue.set_visible(bool(clue) and awake)
        self.neurons.set_label(_("room_neurons", n=n))
        # Che cosa manca per accendere la stanza.
        for row in self._dark_rows:
            self.dark.remove(row)
        self._dark_rows = []
        tips = world.suggestions()
        extra = {"need_piper": " · ".join(f"{name}: {v}" for name, v in tips["voices"]),
                 "need_vosk": " · ".join(tips["vosk"])}
        for key, ok in reqs:
            if ok:
                continue
            sub = _(f"{key}_sub")
            if extra.get(key):
                sub += "\n" + _("room_suggested", names=extra[key])
            row = Adw.ActionRow(title=_(key), subtitle=GLib.markup_escape_text(sub),
                                subtitle_lines=0)
            btn = Gtk.Button(label=_("manage_models"), valign=Gtk.Align.CENTER)
            btn.connect("clicked", lambda _b, k=NEEDS[key]: models.open_manager(k))
            row.add_suffix(btn)
            self.dark.add(row)
            self._dark_rows.append(row)
        self.dark.set_visible(not equipped)
        self.who.set_visible(not awake)
        named = awake
        self.steps.set_visible(named)
        for step, (row, mark) in self.step_rows.items():
            done = step in night["done"]
            mark.set_visible(done)
            ready = not self.busy and (step in ("scene", "meaning") or bool(night["script"]))
            if step == "voice":
                ready = ready and world.voice_enabled(reqs)
            if step == "scene":
                cached = night.get("audio") and os.path.isfile(scene_path(self.state["night"]))
                can_play = self.win.player is not None and (cached or dict(reqs)["need_piper"])
                row.set_title(_("step_scene" if can_play else "read_scene"))
                row.set_subtitle(_("step_scene_sub" if can_play else "read_sub"))
            if step == "note":
                row.set_subtitle(_("step_note_sub" if dict(reqs)["need_llm"] else "note_local"))
            row.set_sensitive(ready)
        self.status.set_visible(bool(self.busy))
        self.status_label.set_label(self.busy)
        complete = named and world.night_complete(self.state, world.voice_enabled(reqs))
        self.end_btn.set_visible(complete and not self.busy)
        self.end_btn.set_label(_("room_next_night", n=self.state["night"] + 1))

    def set_name(self, name):
        name = " ".join(name.split())[:40]
        if not name:
            return
        self.state["name"] = name
        if not self.state["started"]:
            self.state["started"] = int(GLib.get_real_time() // 1_000_000)
        self.save()
        self.refresh()

    def _set_busy(self, text):
        self.busy = text
        self.refresh()

    def _llm(self, body, on_done):
        """Una richiesta al modello locale (lo stesso della traduzione)."""
        if self.win.translator.running:
            self.win.toasts.add_toast(Adw.Toast(title=self._("room_busy"), timeout=3))
            return False
        self.win.translator.translate(self.win.cfg["llm_model"], self.win.cfg["llm_gpu"],
                                      body, on_done)
        return True

    def _fail(self, heading, error):
        self._set_busy("")
        detail = f"{self._(error.key)} {getattr(error, 'detail', '')}".strip()
        self.win._show_error(heading, detail, log=True)

    # ── le tappe ─────────────────────────────────────────────────────────
    def open_step(self, step):
        if self.busy:
            return
        {"scene": self.scene, "meaning": self.meaning, "note": self.note,
         "voice": self.voice}[step]()

    # 1. La scena.
    def scene(self):
        night = world.tonight(self.state)
        path = scene_path(self.state["night"])
        if self.win.player is not None and night.get("audio") and os.path.isfile(path):
            self._open_scene(path, night["audio"])
            return
        if night["script"]:
            self._present_scene(night["script"])
            return
        plan = world.night_plan(self.state["night"])
        exprs = world.pick_expressions(self.state, self.exprs)
        self.save()
        if not dict(self.requirements())["need_llm"]:
            night["script"] = world.local_scene(plan, exprs)
            night["question"] = night["script"][-1][1]
            self.save()
            self._present_scene(night["script"])
            return
        body = script.scene_request(plan, self.chars, exprs, self.state)
        if self._llm(body, lambda e, t: self._on_scene(e, t, body, plan, exprs, True)):
            self._set_busy(self._("room_writing"))

    def _on_scene(self, error, text, body, plan, exprs, retry):
        if error is not None:
            self._fail(self._("room_scene_failed"), error)
            return
        # Le battute di altri (un narratore, «Scene 1») si tolgono senza
        # chiedere una nuova versione.
        lines = [(who, said) for who, said in script.parse_script(text, self.chars) if who]
        problems = script.check_script(lines, exprs)
        if problems and retry:
            self.win._on_log("stanza: " + "; ".join(problems))
            again = script.retry_request(body, text, problems)
            if self._llm(again, lambda e, t: self._on_scene(e, t, body, plan, exprs, False)):
                return
        if len(lines) < script.MIN_LINES:
            self._set_busy("")
            self.win._show_error(self._("room_scene_failed"), self._("room_scene_bad"), log=True)
            return
        night = world.tonight(self.state)
        night["script"] = [[who, said] for who, said in lines]
        night["question"] = script.final_question(lines, plan["lead"])
        self.save()
        self._present_scene(night["script"])

    def _audio_available(self):
        return self.win.player is not None and dict(self.requirements())["need_piper"]

    def _present_scene(self, lines):
        if self._audio_available():
            self._render(lines)
        else:
            self._set_busy("")
            self._read_scene(lines)

    def _read_scene(self, lines):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_top=16, margin_bottom=24, margin_start=24, margin_end=24)
        for who, text in lines:
            name = Gtk.Label(label=world.character(self.chars, who)["name"], xalign=0)
            name.add_css_class("heading")
            box.append(name)
            box.append(Gtk.Label(label=text, xalign=0, wrap=True, selectable=True))
        done = Gtk.Button(label=self._("scene_done"), halign=Gtk.Align.END)
        done.add_css_class("suggested-action")
        done.connect("clicked", lambda _b: self._finish_reading())
        box.append(done)
        self._dialog(self._("read_scene"), box)

    def _finish_reading(self):
        world.mark_done(self.state, "scene")
        self.save()
        self.close_dialog()

    def is_current_audio(self):
        return self.win.media == scene_path(self.state["night"])

    def complete_audio(self):
        if self.is_current_audio():
            world.mark_done(self.state, "scene")
            self.save()
            self.win.show_room()

    def _render(self, lines):
        voices = svoice.assign(self.chars, svoice.english_voices())
        paces = {c["id"]: c.get("pace", 1.0) for c in self.chars}
        self._set_busy(self._("room_voices", done=0, n=len(lines)))
        self.renderer.render([tuple(x) for x in lines], voices, paces,
                             scene_path(self.state["night"]), self._on_rendered)

    def _on_render_progress(self, done, total):
        if self.busy:
            self._set_busy(self._("room_voices", done=done, n=total))

    def _on_rendered(self, error, segments):
        if error is not None:
            if error.key == "cancelled":
                self._set_busy("")
                return
            self._set_busy("")
            self.win.toasts.add_toast(Adw.Toast(title=self._("audio_fallback"), timeout=6))
            self._read_scene(world.tonight(self.state)["script"])
            return
        night = world.tonight(self.state)
        night["audio"] = [list(s) for s in segments]
        self.save()
        self._set_busy("")
        self._open_scene(scene_path(self.state["night"]), night["audio"])

    def _open_scene(self, path, segments):
        plan = world.night_plan(self.state["night"])
        self.win.open_scene(path, segments, scene_key(self.state["night"]),
                            self._("room_night", n=plan["n"],
                                   title=world.localized(plan["title"], self.lang)))

    # 2. Che cosa vuol dire davvero?
    def meaning(self):
        exprs = world.pick_expressions(self.state, self.exprs)
        self.save()
        quiz = {"i": 0, "exprs": exprs, "right": 0}
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=12,
                      margin_bottom=24, margin_start=24, margin_end=24)
        counter = Gtk.Label(xalign=0)
        counter.add_css_class("dim-label")
        expr_label = Gtk.Label(xalign=0, wrap=True)
        expr_label.add_css_class("title-1")
        example = Gtk.Label(xalign=0, wrap=True, selectable=True)
        example.add_css_class("title-4")
        ask = Gtk.Label(label=self._("meaning_ask"), xalign=0, wrap=True)
        choices = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        answer = Gtk.Label(xalign=0, wrap=True, selectable=True)
        nxt = Gtk.Button(label=self._("meaning_next"), halign=Gtk.Align.END)
        nxt.add_css_class("suggested-action")
        nxt.add_css_class("pill")
        for w in (counter, expr_label, example, ask, choices, answer, nxt):
            box.append(w)

        def show():
            e = quiz["exprs"][quiz["i"]]
            counter.set_label(self._("meaning_counter", i=quiz["i"] + 1, n=len(quiz["exprs"])))
            expr_label.set_label(e["text"])
            example.set_label(e["examples"][0])
            answer.set_label("")
            nxt.set_visible(False)
            child = choices.get_first_child()
            while child is not None:
                following = child.get_next_sibling()
                choices.remove(child)
                child = following
            options = [(True, world.localized(e["meaning"], self.lang)),
                       (False, world.localized(e["trap"], self.lang))]
            random.shuffle(options)
            for right, text in options:
                b = Gtk.Button(label=text)
                b.get_child().set_wrap(True)
                b.connect("clicked", lambda _b, r=right: choose(r))
                choices.append(b)

        def choose(right):
            e = quiz["exprs"][quiz["i"]]
            child = choices.get_first_child()
            while child is not None:
                child.set_sensitive(False)
                child = child.get_next_sibling()
            meaning = world.localized(e["meaning"], self.lang)
            verdict = self._("meaning_right") if right else self._("meaning_wrong")
            answer.set_label(f"{verdict}\n{self._('meaning_is', meaning=meaning)}\n"
                             f"{self._('register_' + e['register'])} · "
                             f"{self._('variety_' + e['variety'])}\n«{e['examples'][1]}»")
            if right:
                world.learn(self.state, e["id"])
                quiz["right"] += 1
            else:
                # Sbagliata: va anche nel ripasso, con la sua frase d'esempio.
                self.win.add_text_card(e["text"], e["examples"][0])
            self.save()
            nxt.set_visible(True)

        def advance(_b):
            quiz["i"] += 1
            if quiz["i"] < len(quiz["exprs"]):
                show()
                return
            world.mark_done(self.state, "meaning")
            self.save()
            self.close_dialog()
            self.refresh()
            self.win.toasts.add_toast(Adw.Toast(title=self._(
                "meaning_done", right=quiz["right"], n=len(quiz["exprs"])), timeout=4))
        nxt.connect("clicked", advance)
        show()
        self._dialog(self._("step_meaning"), box)

    def _dialog(self, title, child, on_closed=None):
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(
            child=child, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True))
        view.add_top_bar(Adw.HeaderBar())
        dialog = Adw.Dialog(title=title, content_width=560, child=view)
        self.dialog = dialog

        def closed(_d=None):
            if self.dialog is not dialog:
                return
            self.dialog = None
            if on_closed:
                on_closed()
            self.refresh()
        dialog.connect("closed", closed)
        dialog.ruscaenglish_closed = closed
        dialog.present(self.win)
        return dialog

    def close_dialog(self):
        """Chiude il dialogo aperto. «closed» non arriva se il dialogo si
        chiude mentre si sta ancora aprendo: la pulizia si fa comunque."""
        dialog = self.dialog
        if dialog is not None:
            dialog.force_close()
            dialog.ruscaenglish_closed()

    # 3. Il biglietto sulla scrivania.
    def note(self):
        plan = world.night_plan(self.state["night"])
        lead = world.character(self.chars, plan["lead"])
        night = world.tonight(self.state)
        if not dict(self.requirements())["need_llm"]:
            self._note_dialog(lead, night["note"] or night["question"] or self._("room_default_question"))
            return
        if night["note"]:
            self._note_dialog(lead, night["note"])
            return
        body = script.note_request(lead, plan, self.state)
        if self._llm(body, lambda e, t: self._on_note(e, t, lead)):
            self._set_busy(self._("room_note_writing", name=lead["name"]))

    def _on_note(self, error, text, lead):
        if error is not None:
            self._fail(self._("room_note_failed"), error)
            return
        world.tonight(self.state)["note"] = text.strip()
        self.save()
        self._set_busy("")
        self._note_dialog(lead, text.strip())

    def _note_dialog(self, lead, note):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=12,
                      margin_bottom=24, margin_start=24, margin_end=24)
        frm = Gtk.Label(label=self._("note_from", name=lead["name"]), xalign=0)
        frm.add_css_class("heading")
        text = Gtk.Label(label=note, xalign=0, wrap=True, selectable=True)
        text.add_css_class("title-4")
        reply = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=8, bottom_margin=8,
                             left_margin=8, right_margin=8, height_request=120)
        reply.update_property([Gtk.AccessibleProperty.LABEL], [self._("note_reply")])
        reply.add_css_class("card")
        hint = Gtk.Label(label=self._("note_reply"), xalign=0)
        hint.add_css_class("dim-label")
        send = Gtk.Button(label=self._("note_send"), halign=Gtk.Align.END)
        send.add_css_class("suggested-action")
        send.add_css_class("pill")
        result = Gtk.Label(xalign=0, wrap=True, selectable=True, use_markup=True)
        for w in (frm, text, hint, reply, send, result):
            box.append(w)

        local = not dict(self.requirements())["need_llm"]
        if local:
            send.set_label(self._("note_save"))
            reply.get_buffer().set_text(world.tonight(self.state).get("local_answer", ""))

        def deliver(_b):
            buf = reply.get_buffer()
            answer = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).strip()
            if not answer:
                reply.grab_focus()
                return
            if local:
                world.tonight(self.state)["local_answer"] = answer
                world.mark_done(self.state, "note")
                self.save()
                self.close_dialog()
                return
            body = script.correct_request(lead, note, answer, self.lang, self.state)
            if self._llm(body, lambda e, t: corrected(e, t, answer)):
                send.set_sensitive(False)
                result.set_label(self._("room_reading", name=lead["name"]))

        def corrected(error, raw, answer):
            send.set_sensitive(True)
            if error is not None:
                result.set_label("")
                self._fail(self._("room_note_failed"), error)
                return
            data = script.parse_correction(raw, answer)
            parts = []
            if data["corrections"]:
                parts.append(f"<b>{GLib.markup_escape_text(self._('note_corrections'))}</b>")
                for c in data["corrections"]:
                    parts.append(f"<s>{GLib.markup_escape_text(c['wrong'])}</s> → "
                                 f"<b>{GLib.markup_escape_text(c['right'])}</b>"
                                 + (f": {GLib.markup_escape_text(c['why'])}" if c["why"] else ""))
                    self.win.add_text_card(c["right"], c["right"])
            else:
                parts.append(f"<b>{GLib.markup_escape_text(self._('note_perfect'))}</b>")
            if data["reply"]:
                parts.append(f"\n<b>{GLib.markup_escape_text(lead['name'])}:</b> "
                             + GLib.markup_escape_text(data["reply"]))
            result.set_markup("\n".join(parts))
            world.add_note(self.state, lead["id"], answer, data["reply"], data["corrections"])
            world.remember(self.state, lead["id"], data["fact"])
            world.mark_done(self.state, "note")
            self.save()
        send.connect("clicked", deliver)
        self._dialog(self._("step_note"), box)

    # 4. La risposta a voce.
    def voice(self):
        plan = world.night_plan(self.state["night"])
        lead = world.character(self.chars, plan["lead"])
        night = world.tonight(self.state)
        question = night["question"] or self._("room_default_question")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=12,
                      margin_bottom=24, margin_start=24, margin_end=24)
        who = Gtk.Label(label=self._("voice_asks", name=lead["name"]), xalign=0)
        who.add_css_class("heading")
        q = Gtk.Label(label=question, xalign=0, wrap=True, selectable=True)
        q.add_css_class("title-3")
        buttons = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        hear = Gtk.Button()
        hear.set_child(Adw.ButtonContent(icon_name="media-playback-start-symbolic",
                                         label=self._("voice_hear")))
        hear.add_css_class("pill")
        speak = Gtk.Button()
        self.speak_content = Adw.ButtonContent(icon_name="audio-input-microphone-symbolic",
                                               label=self._("voice_answer"))
        speak.set_child(self.speak_content)
        speak.add_css_class("pill")
        speak.add_css_class("suggested-action")
        hear.set_visible(self._audio_available())
        buttons.append(hear)
        buttons.append(speak)
        self.voice_heard = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.voice_reply = Gtk.Label(xalign=0, wrap=True, selectable=True, use_markup=True)
        for w in (who, q, buttons, self.voice_heard, self.voice_reply):
            box.append(w)
        self._voice_ctx = {"lead": lead, "question": question}
        hear.connect("clicked", lambda _b: self.say(lead, [question], "domanda"))
        speak.connect("clicked", lambda _b: self._toggle_listen())
        self._dialog(self._("step_voice"), box, on_closed=self.repeater.cancel)

    def _toggle_listen(self):
        if self.repeater.running:
            self.repeater.stop()
            return
        self._stop_room_player()
        self.repeater.start(self.win.cfg["vosk_model"], 20000)
        self.speak_content.set_icon_name("media-playback-stop-symbolic")
        self.speak_content.set_label(self._("repeat_listening"))
        self.voice_heard.set_label(self._("repeat_speak"))

    def _on_heard_partial(self, text):
        if self.repeater.running and text and self.dialog is not None:
            self.voice_heard.set_label(self._("heard", text=text))

    def _on_heard(self, error, text):
        if self.dialog is None:
            return
        self.speak_content.set_icon_name("audio-input-microphone-symbolic")
        self.speak_content.set_label(self._("voice_answer"))
        if error is not None:
            self.voice_heard.set_label("")
            if error.key != "cancelled":
                self.win._show_error(self._(error.key), error.detail)
            return
        if not text.strip():
            self.voice_heard.set_label(self._("heard_nothing"))
            return
        self.voice_heard.set_label(self._("heard", text=text))
        ctx = self._voice_ctx
        body = script.answer_request(ctx["lead"], ctx["question"], text, self.lang, self.state)
        if self._llm(body, lambda e, t: self._on_reaction(e, t, ctx["lead"])):
            self.voice_reply.set_label(self._("room_reading", name=ctx["lead"]["name"]))

    def _on_reaction(self, error, raw, lead):
        if error is not None:
            if self.dialog is not None:
                self.voice_reply.set_label("")
            self._fail(self._("room_voice_failed"), error)
            return
        data = script.parse_answer(raw)
        world.remember(self.state, lead["id"], data["fact"])
        world.mark_done(self.state, "voice")
        self.save()
        if self.dialog is None:
            return
        text = f"<b>{GLib.markup_escape_text(lead['name'])}:</b> " + \
            GLib.markup_escape_text(data["reply"])
        if data["tip"]:
            text += "\n<i>" + GLib.markup_escape_text(data["tip"]) + "</i>"
        self.voice_reply.set_markup(text)
        if data["reply"]:
            self.say(lead, [data["reply"]], "risposta")

    def say(self, c, texts, name):
        """Un personaggio dice qualcosa con la sua voce (Piper), qui nella
        stanza: si scrive un WAV breve e si suona."""
        if self.renderer.running or player is None or not self._audio_available():
            return
        voices = svoice.assign(self.chars, svoice.english_voices())
        out = os.path.join(world.state_dir(), "notti", f"{name}-{self.state['night']}.wav")
        lines = [(c["id"], t) for t in texts if t]

        def done(error, segments):
            if error is not None:
                if error.key != "cancelled":
                    self.win._show_error(self._(error.key), error.detail)
                return
            try:
                if self.room_player is None:
                    self.room_player = player.SentencePlayer()
                self.room_player.load(out)
                self.room_player.play(0, segments[-1][1] + svoice.GAP_MS, 1.0)
            except player.PlayerError as e:
                self.win._show_error(self._(e.key), e.detail)
        self.renderer.render(lines, voices, {c["id"]: c.get("pace", 1.0)}, out, done)

    def _stop_room_player(self):
        if self.room_player is not None:
            self.room_player.stop()

    # ── fine della notte ─────────────────────────────────────────────────
    def finish_night(self):
        if not world.night_complete(self.state, world.voice_enabled(self.requirements())):
            return
        # La scena della notte passata resta: si può riascoltare dai Recenti.
        world.next_night(self.state)
        self.save()
        self.refresh()
        self.win.toasts.add_toast(Adw.Toast(title=self._("room_night_ends"), timeout=4))

    def close(self):
        self.renderer.cancel()
        self.renderer.wait(3)
        self.repeater.close()
        if self.room_player is not None:
            self.room_player.close()
            self.room_player = None
