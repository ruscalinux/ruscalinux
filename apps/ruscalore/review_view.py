from model_catalog import model_paths
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cultural study review.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import threading
from uuid import uuid4
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib
from rusca_review import revise_study
from rusca_formation import validate_report, save_report, sha256_file


class ReviewWindow(Adw.Window):

    def __init__(self, parent, report, card):
        super().__init__(
            transient_for=parent,
            modal=True,
            default_width=1100,
            default_height=760,
        )

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(
            title="Esame culturale",
            subtitle=card["concept"],
        ))
        toolbar.add_top_bar(header)

        layout = Gtk.Paned(
            orientation=Gtk.Orientation.HORIZONTAL
        )
        layout.set_position(530)
        layout.set_wide_handle(True)

        left = Adw.PreferencesPage()
        self.study_page = left
        self.revision_group = None
        right = Adw.PreferencesPage()

        study = Adw.PreferencesGroup(
            title="Elaborazione culturale",
            description="Proposta non approvata",
        )
        left.add(study)

        self.section(study, "Definizione", card["definition"])

        for key, title in (
            ("characteristics", "Caratteristiche"),
            ("distinctions", "Distinzioni"),
            ("relations", "Relazioni concettuali"),
        ):
            lines = []
            for item in card[key]:
                text = item.get("description")
                if text is None:
                    text = (
                        item["predicate"] + ": " + item["target"]
                        + "\n" + item["explanation"]
                    )
                lines.append(
                    text + " [" + ", ".join(item["sources"]) + "]"
                )
            self.section(study, title, "\n\n".join(lines))

        self.section(
            study, "Incertezze",
            "\n\n".join(card["uncertainties"])
            or "Nessuna dichiarata"
        )

        evidence = Adw.PreferencesGroup(
            title="Fonti documentali",
            description="Testi conservati nel rapporto di studio",
        )
        right.add(evidence)

        for source in report["sources"]:
            self.section(
                evidence,
                source["reference"] + " — " + source["author"],
                source["content"],
                source["work"],
            )

        if report.get("revision", 1) > 1:
            history = Adw.PreferencesGroup(
                title="Storia formativa",
                description=f"Revisione {report['revision']}",
            )
            left.add(history)
            self.section(
                history,
                "Osservazioni critiche precedenti",
                chr(10).join(report.get("observations", [])),
            )

        layout.set_start_child(left)
        layout.set_end_child(right)
        body = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
        )
        layout.set_vexpand(True)
        body.append(layout)

        notes = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8,
        )
        notes.set_margin_start(24)
        notes.set_margin_end(24)
        notes.set_margin_bottom(16)

        title = Gtk.Label(label="Osservazioni critiche")
        title.add_css_class("title-4")
        title.set_xalign(0)
        notes.append(title)
        self.models = model_paths("llm")
        self.model = Gtk.DropDown.new_from_strings(["Seleziona un modello generativo"] + self.models)
        notes.append(self.model)

        hint = Gtk.Label(
            label="Indica le imprecisioni e gli aspetti da approfondire."
        )
        hint.add_css_class("dim-label")
        hint.set_xalign(0)
        hint.set_wrap(True)
        notes.append(hint)

        self.observations = Gtk.TextView()
        self.observations.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)

        for side in ("top", "bottom", "left", "right"):
            getattr(self.observations, f"set_{side}_margin")(12)

        scroll = Gtk.ScrolledWindow()
        scroll.set_min_content_height(110)
        scroll.set_policy(
            Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC
        )
        scroll.add_css_class("card")
        scroll.set_child(self.observations)
        notes.append(scroll)

        body.append(Gtk.Separator())
        self.busy = False
        self.revision = None

        actions = Gtk.Box(spacing=12)
        self.status = Gtk.Label(label="Studio non approvato")
        self.status.set_hexpand(True)
        self.status.set_xalign(0)
        self.status.set_wrap(True)
        actions.append(self.status)

        self.spinner = Gtk.Spinner()
        actions.append(self.spinner)

        self.revise = Gtk.Button(label="Richiedi revisione")
        self.revise.add_css_class("primary-action")
        self.revise.connect("clicked", self.request_revision)
        actions.append(self.revise)

        self.keep = Gtk.Button(label="Conserva revisione")
        self.keep.add_css_class("primary-action")
        self.keep.set_visible(False)
        self.keep.connect("clicked", self.save_revision)
        actions.append(self.keep)

        self.discard = Gtk.Button(label="Scarta revisione")
        self.discard.set_visible(False)
        self.discard.connect("clicked", self.discard_revision)
        actions.append(self.discard)
        self.acquire_button = Gtk.Button(
            label="Acquisisci definizione"
        )
        self.acquire_button.connect("clicked", self.open_acquisition)
        actions.append(self.acquire_button)

        notes.append(actions)

        self.connect("close-request", self.protect_close)
        body.append(notes)
        toolbar.set_content(body)
        self.set_content(toolbar)

        for theme in ("rusca-light", "rusca-dark"):
            if parent.has_css_class(theme):
                self.add_css_class(theme)

    def section(self, group, title, content, subtitle=""):
        row = Adw.ExpanderRow(
            title=title, subtitle=subtitle
        )
        row.set_use_markup(False)

        label = Gtk.Label(label=content or "Nessun elemento")
        label.set_wrap(True)
        label.set_selectable(True)
        label.set_xalign(0)

        for side in ("top", "bottom", "start", "end"):
            getattr(label, f"set_margin_{side}")(16)

        row.add_row(label)
        group.add(row)

    def request_revision(self, *args):
        if self.busy or self.revision is not None:
            return

        buffer = self.observations.get_buffer()
        text = buffer.get_text(
            buffer.get_start_iter(), buffer.get_end_iter(), True
        ).strip()

        if not text or len(text) > 4000:
            self.status.set_text("Inserisci osservazioni da 1 a 4000 caratteri.")
            return

        if len(self.databases) != 1:
            self.status.set_text("Indice documentale assente o ambiguo.")
            return

        selected = self.model.get_selected()
        if not 1 <= selected <= len(self.models):
            self.status.set_text("Seleziona un modello generativo.")
            return
        model = self.models[selected - 1]
        self.busy = True
        self.revise.set_sensitive(False)
        self.observations.set_editable(False)
        self.spinner.start()
        self.status.set_text("Revisione in corso...")

        threading.Thread(
            target=self.revision_worker,
            args=(text, model), daemon=True,
        ).start()

    def revision_worker(self, text, model):
        try:
            report = revise_study(
                self.databases[0],
                self.previous_path,
                text,
                expected_sha256=self.expected_sha256,
                model=model,
            )
            validate_report(report)
            GLib.idle_add(self.revision_done, report, None)
        except Exception as error:
            GLib.idle_add(
                self.revision_done, None,
                f"{type(error).__name__}: {error}"
            )

    def revision_done(self, report, error):
        self.busy = False
        self.spinner.stop()

        if error:
            self.revise.set_sensitive(True)
            self.observations.set_editable(True)
            self.status.set_text(f"Revisione non riuscita: {error}")
            return False

        self.show_revision(validate_report(report))
        self.revision = report
        self.revise.set_visible(False)
        self.keep.set_visible(True)
        self.discard.set_visible(True)
        self.status.set_text("Revisione completata - da esaminare")
        return False

    def protect_close(self, *args):
        if self.busy or self.revision is not None:
            self.status.set_text("Elaborazione in corso o revisione da conservare.")
            return True
        return False

    def save_revision(self, *args):
        if self.busy or self.revision is None:
            return

        path = self.previous_path.parent / f"study-{uuid4()}.json"

        try:
            if sha256_file(self.previous_path) != self.expected_sha256:
                raise ValueError("Rapporto originale modificato.")
            saved_digest = save_report(path, self.revision)
            if sha256_file(path) != saved_digest:
                raise ValueError("Integrità della revisione non verificata.")
        except Exception as error:
            self.status.set_text(f"Salvataggio non riuscito: {error}")
            return

        self.revision = None
        self.keep.set_sensitive(False)
        self.discard.set_visible(False)
        self.previous_path = path
        self.expected_sha256 = saved_digest
        self.status.set_text(
            "Revisione conservata - disponibile per l'acquisizione"
        )

    def discard_revision(self, *args):
        if self.busy:
            return

        self.revision = None
        self.keep.set_visible(False)
        self.discard.set_visible(False)
        self.revise.set_visible(True)
        self.revise.set_sensitive(True)
        self.observations.set_editable(True)
        if self.revision_group is not None:
            self.study_page.remove(self.revision_group)
            self.revision_group = None
        self.status.set_text("Revisione scartata")

    def show_revision(self, card):
        group = Adw.PreferencesGroup(
            title="Elaborazione revisionata",
            description="Nuova proposta culturale non approvata",
        )
        self.study_page.add(group)
        self.revision_group = group

        self.section(group, "Definizione", card["definition"])

        for key, title in (
            ("characteristics", "Caratteristiche"),
            ("distinctions", "Distinzioni"),
            ("relations", "Relazioni concettuali"),
        ):
            lines = []
            for item in card[key]:
                text = item.get("description")
                if text is None:
                    text = (
                        item["predicate"] + ": " + item["target"]
                        + chr(10) + item["explanation"]
                    )
                lines.append(
                    text + " [" + ", ".join(item["sources"]) + "]"
                )
            self.section(group, title, (chr(10)*2).join(lines))

        self.section(
            group, "Incertezze",
            (chr(10)*2).join(card["uncertainties"])
            or "Nessuna dichiarata"
        )


    def open_acquisition(self, *args):
        if self.busy or self.revision is not None:
            self.status.set_text("Concludi prima la revisione.")
            return

        if len(self.databases) != 1:
            self.status.set_text("Indice documentale assente o ambiguo.")
            return

        from acquisition_view import AcquisitionWindow
        from rusca_acquisition import prepare_definition
        import json

        try:
            prepared = prepare_definition(
                self.databases[0], self.previous_path,
                self.expected_sha256
            )
            from hashlib import sha256
            payload = self.previous_path.read_bytes()
            if sha256(payload).hexdigest() != self.expected_sha256:
                raise ValueError("Rapporto modificato.")
            report = json.loads(payload)
            card = validate_report(report)
            if card["definition"] != prepared["definition"]:
                raise ValueError("Definizione non corrispondente.")

            window = AcquisitionWindow(self, prepared, report)
            window.present()
        except Exception as error:
            self.status.set_text(f"Acquisizione non disponibile: {error}")
