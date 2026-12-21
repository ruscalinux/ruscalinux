from model_catalog import model_paths
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cultural study window.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import threading
from uuid import uuid4
from gi.repository import Gtk, Adw, GLib

from project_library import list_projects, corpus_databases, sources
from rusca_study import study_concept
from rusca_formation import validate_report, save_report


class StudyWindow(Adw.Window):

    def __init__(self, parent):
        super().__init__(
            transient_for=parent, modal=True,
            default_width=850, default_height=700,
        )
        self.report = None
        self.report_project = None
        self.saved = False
        self.busy = False
        self.selected = []
        self.projects = list_projects()

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(
            title="Studio e comprensione",
            subtitle="Formazione culturale",
        ))
        toolbar.add_top_bar(header)

        page = Adw.PreferencesPage()
        self.settings = Adw.PreferencesGroup(
            title="Sessione di studio"
        )
        self.project = Adw.ComboRow(title="Progetto")
        self.project.set_model(Gtk.StringList.new(
            [p.name for p in self.projects]
        ))
        self.settings.add(self.project)
        self.models = model_paths("llm")
        self.model = Adw.ComboRow(title="Modello generativo")
        self.model.set_model(Gtk.StringList.new(["Seleziona un modello"] + self.models))
        self.settings.add(self.model)

        self.concept = Adw.EntryRow(
            title="Concetto da approfondire"
        )
        self.settings.add(self.concept)
        page.add(self.settings)

        self.library = Adw.PreferencesGroup(
            title="Fonti documentali",
            description="Seleziona da una a quattro fonti",
        )
        page.add(self.library)

        self.results = Adw.PreferencesGroup(
            title="Risultato dello studio",
            description="Proposta non ancora approvata",
        )
        self.results.set_visible(False)
        self.result_page = Adw.PreferencesPage()
        self.result_page.add(self.results)

        self.stack = Adw.ViewStack()
        self.stack.add_titled(page, "setup", "Preparazione")
        self.stack.add_titled(
            self.result_page, "result", "Risultato"
        )

        switcher = Adw.ViewSwitcher()
        switcher.set_stack(self.stack)
        switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
        toolbar.add_top_bar(switcher)

        toolbar.set_content(self.stack)

        footer = Gtk.Box(spacing=12)
        footer.set_margin_top(12)
        footer.set_margin_bottom(12)
        footer.set_margin_start(16)
        footer.set_margin_end(16)

        self.status = Gtk.Label(label="Seleziona le fonti")
        self.status.set_hexpand(True)
        self.status.set_wrap(True)
        self.status.set_xalign(0)
        footer.append(self.status)

        self.start = Gtk.Button(label="Avvia studio")
        self.start.add_css_class("primary-action")
        self.start.connect("clicked", self.run_study)
        footer.append(self.start)
        self.save = Gtk.Button(label="Salva rapporto")
        self.save.add_css_class("primary-action")
        self.save.set_sensitive(False)
        self.save.connect("clicked", self.save_study)
        footer.append(self.save)
        self.save.set_visible(False)
        self.stack.connect(
            "notify::visible-child-name", self.update_actions
        )
        self.connect("close-request", self.protect_close)
        toolbar.add_bottom_bar(footer)

        self.set_content(toolbar)
        for theme in ("rusca-light", "rusca-dark"):
            if parent.has_css_class(theme):
                self.add_css_class(theme)

        self.project.connect(
            "notify::selected", self.refresh
        )
        self.refresh()

    def refresh(self, *args):
        for row, check, source in self.selected:
            self.library.remove(row)
        self.selected = []
        index = self.project.get_selected()
        if index >= len(self.projects):
            return

        for n, source in enumerate(
            sources(self.projects[index]), 1
        ):
            row = Adw.ExpanderRow(
                title=f"Unità {n} - {source['author']}",
                subtitle=source["title"],
            )
            row.set_use_markup(False)
            check = Gtk.CheckButton()
            row.add_prefix(check)
            label = Gtk.Label(label=source["content"])
            label.set_wrap(True)
            label.set_selectable(True)
            label.set_xalign(0)
            for side in ("top", "bottom", "start", "end"):
                getattr(label, f"set_margin_{side}")(16)
            row.add_row(label)
            self.library.add(row)
            self.selected.append((row, check, source))

    def run_study(self, *args):
        if self.busy:
            return

        if self.report is not None and not self.saved:
            self.stack.set_visible_child_name("result")
            self.status.set_text("Salva prima il rapporto corrente.")
            return

        concept = self.concept.get_text().strip()
        uids = [
            source["uid"]
            for row, check, source in self.selected
            if check.get_active()
        ]
        index = self.project.get_selected()

        if not concept or not 1 <= len(uids) <= 4:
            self.status.set_text(
                "Indica un concetto e seleziona 1-4 fonti."
            )
            return

        if index >= len(self.projects):
            return

        databases = corpus_databases(self.projects[index])
        if len(databases) != 1:
            self.status.set_text("Indice assente o ambiguo.")
            return

        selected = self.model.get_selected()
        if not 1 <= selected <= len(self.models):
            self.status.set_text("Seleziona un modello generativo.")
            return
        model = self.models[selected - 1]
        self.report_project = self.projects[index]
        self.report = None
        self.save.set_sensitive(False)
        self.busy = True
        self.settings.set_sensitive(False)
        self.library.set_sensitive(False)
        self.start.set_sensitive(False)
        self.results.set_visible(False)
        self.status.set_text("Studio in corso...")

        threading.Thread(
            target=self.worker,
            args=(databases[0], uids, concept, model),
            daemon=True,
        ).start()

    def worker(self, database, uids, concept, model):
        try:
            report = study_concept(database, uids, concept, model=model)
            card = validate_report(
                report, max_items=report["max_items"]
            )
            GLib.idle_add(self.completed, report, card, None)
        except Exception as error:
            GLib.idle_add(
                self.completed, None, None,
                f"{type(error).__name__}: {error}",
            )

    def completed(self, report, card, error):
        self.busy = False
        self.settings.set_sensitive(True)
        self.library.set_sensitive(True)
        self.start.set_sensitive(True)

        if error:
            self.status.set_text(f"Studio non riuscito: {error}")
            return False

        self.report = report
        self.saved = False
        self.save.set_sensitive(True)
        old = self.results
        old.set_visible(False)

        group = Adw.PreferencesGroup(
            title=card["concept"],
            description="Proposta culturale non approvata",
        )
        self.result_page.remove(old)
        self.result_page.add(group)
        self.results = group

        sections = [
            ("Definizione", card["definition"]),
            ("Caratteristiche", "\n\n".join(
                x["description"] + " [" + ", ".join(x["sources"]) + "]"
                for x in card["characteristics"]
            )),
            ("Distinzioni", "\n\n".join(
                x["description"] + " [" + ", ".join(x["sources"]) + "]"
                for x in card["distinctions"]
            )),
            ("Relazioni concettuali", "\n\n".join(
                x["predicate"] + ": " + x["target"] + "\n"
                + x["explanation"] + " [" + ", ".join(x["sources"]) + "]"
                for x in card["relations"]
            )),
            ("Incertezze", "\n\n".join(card["uncertainties"])),
            ("Riferimenti", ", ".join(card["sources"])),
        ]

        for title, content in sections:
            row = Adw.ExpanderRow(title=title)
            label = Gtk.Label(label=content or "Nessun elemento")
            label.set_wrap(True)
            label.set_selectable(True)
            label.set_xalign(0)
            for side in ("top", "bottom", "start", "end"):
                getattr(label, f"set_margin_{side}")(16)
            row.add_row(label)
            group.add(row)

        self.stack.set_visible_child_name("result")
        self.status.set_text("Studio completato - da esaminare")
        return False

    def save_study(self, *args):
        if self.busy or self.report is None:
            return

        path = self.report_project / "evaluations"
        path = path / f"study-{uuid4()}.json"

        try:
            digest = save_report(path, self.report)
        except Exception as error:
            self.status.set_text(f"Salvataggio non riuscito: {error}")
            return

        self.save.set_sensitive(False)
        self.saved = True
        self.save.set_tooltip_text(f"{path.name}\\nSHA-256: {digest}")
        self.status.set_text("Rapporto salvato - non approvato")

    def update_actions(self, *args):
        result = self.stack.get_visible_child_name() == "result"
        self.start.set_visible(not result)
        self.save.set_visible(result)

    def protect_close(self, *args):
        if self.busy:
            self.status.set_text("Attendi il termine dello studio.")
            return True
        if self.report is not None and not self.saved:
            self.stack.set_visible_child_name("result")
            self.status.set_text("Salva il rapporto prima di chiudere.")
            return True
        return False
