#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# RuscaWriter — three-column writing editor for non-fiction
# Copyright (C) 2026  Nunzio Curcuruto
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""
EN: The Outline (Ctrl+Shift+L): every part, or chapter, as a list of its
    blocks, each shown by its first sentence. Reading only the first
    sentences tells whether the reasoning holds. Blocks are moved by
    dragging or with Alt+Up/Down, inside a part or into another one (their
    footnotes go with them); Enter opens the block in the editor; a new topic
    sentence is written at the bottom of each part. Every move can be undone
    from the notification. The text work is in model.py (split_blocks,
    move_block, outline).
IT: La Scaletta (Ctrl+Maiusc+L): ogni parte, o capitolo, come elenco dei
    suoi blocchi, ognuno mostrato con la sua prima frase. Leggendo solo le
    prime frasi si vede se il ragionamento regge. I blocchi si spostano
    trascinandoli o con Alt+Su/Giù, dentro una parte o in un'altra (le note
    li seguono); Invio apre il blocco nell'editor; in fondo a ogni parte si
    scrive una frase-tema nuova. Ogni spostamento si annulla dalla
    notifica. Il lavoro sul testo sta in model.py (split_blocks, move_block,
    outline).
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, GObject, Gtk, Pango  # noqa: E402

from .model import (outline, move_block, append_block,  # noqa: E402
                    block_start_line, count_words)

# un segno per tipo di blocco: si vede il ritmo del testo a colpo d'occhio
from . import review as rv  # noqa: E402

# famiglie di connettivi: ragionamento (verde), svolta (arancio), esempio e
# riformulazione (colore d'accento), aggiunta e ordine (grigio: un testo
# tutto grigio è un elenco, non un ragionamento)
SIGN_CLASS = {"cause": "success", "consequence": "success", "conclusion": "success",
              "contrast": "warning", "concession": "warning",
              "example": "accent", "reformulation": "accent",
              "addition": "dim-label", "order": "dim-label"}

KIND_MARK = {"heading": "§", "p": "¶", "list": "•", "quote": "❝",
             "table": "▦", "image": "▣", "code": "{ }", "math": "∑",
             "rule": "—", "other": "·"}


class OutlineMixin:
    """Metodi della finestra per la scaletta. Si aspetta dalla finestra:
    self.project, self.current, self.t(), center_stack, toasts e i metodi
    di _build_ui() per caricare un capitolo."""

    # ---- costruzione --------------------------------------------------------
    def _build_outline_page(self):
        self._outline_mode = False
        self._outline_rows = {}
        self._outline_entries = {}
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                      margin_start=24, margin_end=24, margin_top=12,
                      margin_bottom=24)
        self.outline_hint = Gtk.Label(xalign=0, wrap=True)
        self.outline_hint.add_css_class("dim-label")
        box.append(self.outline_hint)
        self.outline_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        box.append(self.outline_box)
        clamp = Adw.Clamp(maximum_size=820, child=box)
        sw = Gtk.ScrolledWindow(vexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(clamp)
        self._outline_sw = sw
        return sw

    # ---- entrare e uscire ---------------------------------------------------
    def on_toggle_outline(self, *_):
        if self._outline_mode:
            self._leave_outline()
            return
        self._commit_current()
        if getattr(self, "_preview_mode", False):
            self._preview_mode = False
            self._sync_preview_button()
        self._outline_mode = True
        self._render_outline()
        self.center_stack.set_visible_child_name("outline")
        self.center_title.set_text(self.t("mi_outline"))
        self._update_essay_strip()
        self._update_format_actions()
        self._focus_outline_row(self._outline_first_row_of_current())

    def _leave_outline(self):
        self._outline_mode = False
        self.center_stack.set_visible_child_name("editor")
        self.center_title.set_text(self._chapter_title(self.current)
                                   if self.current is not None else self.t("col_text"))
        self._update_essay_strip()
        self._update_format_actions()
        self.text_view.grab_focus()

    def _outline_first_row_of_current(self):
        if self.current is None:
            return None
        idx = self.project.chapters.index(self.current) \
            if self.current in self.project.chapters else -1
        return (idx, 0)

    # ---- disegno ------------------------------------------------------------
    def _render_outline(self):
        child = self.outline_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.outline_box.remove(child)
            child = nxt
        self._outline_rows = {}
        self._outline_entries = {}
        self.outline_hint.set_text(self.t("outline_hint"))
        for ci, ch in enumerate(self.project.chapters):
            if ch.is_cover:
                continue
            self.outline_box.append(self._outline_part(ci, ch))

    def _outline_part(self, ci, ch):
        part = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        head = Gtk.Box(spacing=12)
        title = Gtk.Label(label=self._chapter_title(ch), xalign=0, hexpand=True,
                          ellipsize=Pango.EllipsizeMode.END)
        title.add_css_class("title-4")
        head.append(title)
        words = Gtk.Label(label=self.t("outline_words", n=count_words(ch.text)))
        words.add_css_class("dim-label")
        words.add_css_class("numeric")
        head.append(words)
        part.append(head)
        if getattr(ch, "purpose", ""):
            purpose = Gtk.Label(label=ch.purpose, xalign=0, wrap=True)
            purpose.add_css_class("dim-label")
            part.append(purpose)

        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("boxed-list")
        empty = Gtk.Label(label=self.t("outline_empty"), wrap=True,
                          margin_top=12, margin_bottom=12, margin_start=12,
                          margin_end=12)
        empty.add_css_class("dim-label")
        lb.set_placeholder(empty)
        lang = rv.review_lang(self.project)
        for bi, item in enumerate(outline(ch.text)):
            if item["kind"] == "p":
                item["function"] = rv.opening_function(item["first"], lang)
            row = self._outline_row(ci, bi, item)
            lb.append(row)
            self._outline_rows[(ci, bi)] = row
        lb.connect("row-activated", lambda _lb, row: self._outline_open(*row._rw_pos))
        # lasciato sull'elenco (non su una riga): va in fondo alla parte
        drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        drop.connect("drop", lambda _t, value, _x, _y, c=ci:
                     self._outline_drop(value, c, None))
        lb.add_controller(drop)
        part.append(lb)

        entry = Gtk.Entry(placeholder_text=self.t("outline_new_topic"))
        entry.update_property([Gtk.AccessibleProperty.LABEL],
                              [self.t("outline_new_topic")])
        entry.connect("activate", lambda e, c=ci: self._outline_new_topic(c, e))
        part.append(entry)
        self._outline_entries[ci] = entry
        return part

    def _outline_row(self, ci, bi, item):
        row = Gtk.ListBoxRow(activatable=True)
        row._rw_pos = (ci, bi)
        row._rw_first = item["first"]
        box = Gtk.Box(spacing=12, margin_start=12, margin_end=12,
                      margin_top=8, margin_bottom=8)
        indent = max(0, item["level"] - 2) * 16 if item["kind"] == "heading" else 0
        box.set_margin_start(12 + indent)
        mark = Gtk.Label(label=KIND_MARK.get(item["kind"], "·"), width_chars=3,
                         valign=Gtk.Align.START)
        mark.add_css_class("dim-label")
        box.append(mark)
        text = Gtk.Label(label=item["first"], xalign=0, wrap=True, hexpand=True,
                         wrap_mode=Pango.WrapMode.WORD_CHAR, lines=3,
                         ellipsize=Pango.EllipsizeMode.END)
        if item["kind"] == "heading":
            text.add_css_class("heading")
        box.append(text)
        func = item.get("function")
        if func:
            # la segnaletica: il connettivo che apre il paragrafo, con un
            # colore per famiglia (il nome resta scritto: il colore non basta)
            sign = Gtk.Label(label=self.t(f"fn_{func}"), valign=Gtk.Align.START)
            sign.add_css_class("caption")
            sign.add_css_class("rw-sign")
            sign.add_css_class(SIGN_CLASS.get(func, "dim-label"))
            sign.set_tooltip_text(self.t("outline_sign_tip"))
            row._rw_sign = func
            box.append(sign)
        if item["kind"] != "heading":
            words = Gtk.Label(label=str(item["words"]), valign=Gtk.Align.START)
            words.add_css_class("dim-label")
            words.add_css_class("numeric")
            box.append(words)
        row.set_child(box)
        row.set_tooltip_text(self.t("outline_row_tip"))
        row.update_property([Gtk.AccessibleProperty.LABEL], [item["first"]])

        src = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
        src.connect("prepare", lambda *_a, p=(ci, bi):
                    Gdk.ContentProvider.new_for_value(f"{p[0]}:{p[1]}"))
        row.add_controller(src)
        drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        drop.connect("drop", lambda _t, value, _x, _y, p=(ci, bi):
                     self._outline_drop(value, p[0], p[1]))
        row.add_controller(drop)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._outline_key, row)
        row.add_controller(keys)
        return row

    # ---- comandi ------------------------------------------------------------
    def _outline_key(self, _ctl, keyval, _code, state, row):
        if not state & Gdk.ModifierType.ALT_MASK:
            return False
        if keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up):
            self._outline_step(*row._rw_pos, -1)
            return True
        if keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down):
            self._outline_step(*row._rw_pos, +1)
            return True
        return False

    def _content_indices(self):
        return [i for i, ch in enumerate(self.project.chapters) if not ch.is_cover]

    def _outline_step(self, ci, bi, direction):
        """Alt+Su/Giù: un posto più su o più giù; dal primo blocco di una
        parte si passa in fondo alla parte prima, dall'ultimo in cima alla
        dopo."""
        n = len(outline(self.project.chapters[ci].text))
        parts = self._content_indices()
        k = parts.index(ci)
        if direction < 0:
            if bi > 0:
                self._outline_move(ci, bi, ci, bi - 1)
            elif k > 0:
                self._outline_move(ci, bi, parts[k - 1], None)
        else:
            if bi < n - 1:
                self._outline_move(ci, bi, ci, bi + 2)
            elif k < len(parts) - 1:
                self._outline_move(ci, bi, parts[k + 1], 0)

    def _outline_drop(self, value, dst_ci, dst_bi):
        try:
            sci, sbi = (int(x) for x in str(value).split(":"))
        except ValueError:
            return False
        if not (0 <= sci < len(self.project.chapters)):
            return False
        GLib.idle_add(lambda: (self._outline_move(sci, sbi, dst_ci, dst_bi), False)[1])
        return True

    def _outline_move(self, sci, sbi, dci, dbi):
        """Sposta il blocco sbi della parte sci prima del blocco dbi della
        parte dci (None = in fondo). Un passo solo, annullabile dalla
        notifica. Restituisce la posizione nuova (parte, blocco) o None."""
        chs = self.project.chapters
        before = {sci: chs[sci].text, dci: chs[dci].text}
        if sci == dci:
            n = len(outline(chs[sci].text))
            if dbi is None:
                dbi = n
            target = dbi - 1 if dbi > sbi else dbi
            if target == sbi:
                return None
            new = move_block(chs[sci].text, sbi, None, target)
            if new == chs[sci].text:
                return None
            chs[sci].text = new
            pos = (sci, target)
        else:
            a, b = move_block(chs[sci].text, sbi, chs[dci].text, dbi)
            chs[sci].text, chs[dci].text = a, b
            pos = (dci, len(outline(b)) - 1 if dbi is None else dbi)
        self._outline_after_change(before, pos)
        toast = Adw.Toast(title=self.t("outline_moved"),
                          button_label=self.t("outline_undo"))
        toast.connect("button-clicked", lambda _t: self._outline_restore(before, (sci, sbi)))
        self.toasts.add_toast(toast)
        self._last_outline_toast = toast
        return pos

    def _outline_restore(self, texts, pos):
        for ci, text in texts.items():
            if 0 <= ci < len(self.project.chapters):
                self.project.chapters[ci].text = text
        self._outline_after_change(texts, pos)

    def _outline_after_change(self, changed, focus):
        """Dopo un cambio: il capitolo aperto si ricarica se è fra quelli
        toccati, la lista dei capitoli e i conteggi si aggiornano, la
        scaletta si ridisegna con il fuoco sul blocco spostato."""
        if self.current is not None and self.current in [
                self.project.chapters[i] for i in changed]:
            self._loading = True
            self.text_buffer.set_text(self.current.text)
            self._loading = False
            self._highlight_markdown()
        self._mark_dirty()
        self._update_wordcount()
        if self._outline_mode:
            self._render_outline()
            self._focus_outline_row(focus)

    def _focus_outline_row(self, pos):
        row = self._outline_rows.get(pos) if pos else None
        if row is not None:
            GLib.idle_add(lambda: (row.grab_focus(), False)[1])

    def _outline_new_topic(self, ci, entry):
        text = entry.get_text().strip()
        if not text:
            return
        ch = self.project.chapters[ci]
        before = {ci: ch.text}
        ch.text = append_block(ch.text, text)
        entry.set_text("")
        self._outline_after_change(before, (ci, len(outline(ch.text)) - 1))
        # il fuoco torna sulla casella della stessa parte, per scrivere la
        # frase dopo
        entry = self._outline_entries.get(ci)
        if entry is not None:
            GLib.idle_add(lambda: (entry.grab_focus(), False)[1])

    def _outline_open(self, ci, bi):
        """Invio o doppio clic: l'editor, con il cursore all'inizio del
        blocco."""
        self._leave_outline()
        self._select_row(self._index_to_row(ci))
        line = block_start_line(self.project.chapters[ci].text, bi)
        if line is not None:
            buf = self.text_buffer
            res = buf.get_iter_at_line(line)
            it = res[1] if isinstance(res, tuple) else res
            if it is not None:
                buf.place_cursor(it)
                self.text_view.scroll_to_mark(buf.get_insert(), 0.1, True, 0.0, 0.2)
