# SPDX-License-Identifier: GPL-3.0-or-later
"""RuscaLore graphical generation workspace."""

import os
import sys
import threading
from pathlib import Path

from gi.repository import Gtk, Adw, GLib, Gio

ENGINE_SRC = Path(__file__).resolve().parent.parent / "ruscalore-engine" / "src"
sys.path.insert(0, str(ENGINE_SRC))

from rusca_runtime import NeuralSession
from markdown_view import MarkdownView
from rusca_documental import answer_documental
from rusca_formative_answer import answer_formative
import project_library
from project_library import corpus_databases


class PromptView(Gtk.Box):

    def reload_projects(self):
        if self.busy:
            return
        names = [p.name for p in project_library.list_projects()]
        if names != self.projects:
            self.projects = names
            self.project.set_model(Gtk.StringList.new(names))

    def __init__(self):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=16,
        )

        self.set_margin_top(24)
        self.set_margin_bottom(24)
        self.set_margin_start(24)
        self.set_margin_end(24)

        self.busy = False

        header = Gtk.Box(spacing=12)

        icon = Gtk.Image.new_from_icon_name(
            "computer-symbolic"
        )
        icon.set_pixel_size(40)
        icon.add_css_class("brand-icon")
        header.append(icon)

        model = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=4,
        )
        model.set_hexpand(True)

        title = Gtk.Label(label="Modelli locali")
        title.add_css_class("title-2")
        title.set_xalign(0)
        model.append(title)

        subtitle = Gtk.Label(
            label="Modello linguistico locale"
        )
        subtitle.add_css_class("dim-label")
        subtitle.set_xalign(0)
        model.append(subtitle)

        header.append(model)

        self.spinner = Gtk.Spinner()
        header.append(self.spinner)

        self.append(header)
        self.append(Gtk.Separator())

        options = Gtk.Box(spacing=12)

        self.mode = Gtk.DropDown.new_from_strings(
            ["Libera", "Documentale", "Formativa"]
        )
        self.mode.set_hexpand(True)
        options.append(self.mode)

        self.projects = sorted(
            p.name for p in project_library.list_projects()
        )

        self.project = Gtk.DropDown.new_from_strings(
            self.projects
        )
        self.project.set_hexpand(True)
        self.project.set_sensitive(False)
        options.append(self.project)

        self.mode.connect(
            "notify::selected",
            lambda *_: self.project.set_sensitive(
                self.mode.get_selected() in (1, 2)
                and not self.busy
            ),
        )

        self.append(options)
        self.model_paths = {}
        for kind, label in (("llm", "Generazione"), ("embedding", "Embedding")):
            row = Gtk.Box(spacing=12)
            row.append(Gtk.Label(label=label))
            dropdown = Gtk.DropDown.new_from_strings(["Seleziona un modello"])
            dropdown.set_hexpand(True)
            self.model_paths[kind] = None
            row.append(dropdown)
            choose = Gtk.Button(label="Sfoglia…")
            choose.connect("clicked", self.choose_model, kind, dropdown)
            row.append(choose)
            self.append(row)


        self.status = Gtk.Label(
            label="Pronto per una nuova elaborazione"
        )
        self.status.set_xalign(0)
        self.status.set_wrap(True)
        self.status.add_css_class("dim-label")
        self.append(self.status)

        self.response = MarkdownView()

        self.response.set_text(
            "Benvenuto in RuscaLore.\n\n"
            "Scrivi una domanda per iniziare "
            "a esplorare la conoscenza."
        )

        response_scroll = Gtk.ScrolledWindow()
        response_scroll.set_vexpand(True)
        response_scroll.set_policy(
            Gtk.PolicyType.NEVER,
            Gtk.PolicyType.AUTOMATIC,
        )
        response_scroll.add_css_class("card")
        response_scroll.set_child(self.response)

        self.append(response_scroll)

        actions = Gtk.Box(spacing=8)

        self.copy_button = Gtk.Button(
            tooltip_text="Copia risposta Markdown",
            icon_name="edit-copy-symbolic",
        )
        self.copy_button.set_sensitive(False)
        self.copy_button.connect(
            "clicked", self.copy_response
        )
        actions.append(self.copy_button)

        self.clear_button = Gtk.Button(
            label="Nuova elaborazione"
        )
        self.clear_button.connect(
            "clicked", self.clear
        )
        actions.append(self.clear_button)

        self.current_sources = []

        self.source_button = Gtk.Button(
            label="Fonti documentali"
        )
        self.source_button.set_visible(False)
        self.source_button.connect(
            "clicked", self.open_sources
        )
        actions.append(self.source_button)

        self.current_corrections = []
        self.formative_button = Gtk.Button(
            label="Conoscenze formative"
        )
        self.formative_button.set_visible(False)
        self.formative_button.connect(
            "clicked", self.open_formative
        )
        actions.append(self.formative_button)

        self.current_concepts = []
        self.concept_button = Gtk.Button(label="Concetti culturali")
        self.concept_button.set_visible(False)
        self.concept_button.connect("clicked", self.open_concepts)
        actions.append(self.concept_button)

        self.current_warnings = []
        self.warning_button = Gtk.Button(label="Avvisi")
        self.warning_button.set_visible(False)
        self.warning_button.connect("clicked", self.open_warnings)
        actions.append(self.warning_button)

        self.append(actions)

        label = Gtk.Label(label="La tua domanda")
        label.set_xalign(0)
        label.add_css_class("heading")
        self.append(label)

        self.question = Gtk.TextView()
        self.question.set_wrap_mode(
            Gtk.WrapMode.WORD_CHAR
        )
        self.question.set_top_margin(12)
        self.question.set_bottom_margin(12)
        self.question.set_left_margin(12)
        self.question.set_right_margin(12)

        question_scroll = Gtk.ScrolledWindow()
        question_scroll.set_min_content_height(110)
        question_scroll.set_policy(
            Gtk.PolicyType.NEVER,
            Gtk.PolicyType.AUTOMATIC,
        )
        question_scroll.add_css_class("card")
        question_scroll.set_child(self.question)
        self.append(question_scroll)

        footer = Gtk.Box(spacing=12)

        info = Gtk.Label(
            label="Elaborazione locale · Offline"
        )
        info.add_css_class("dim-label")
        info.set_xalign(0)
        info.set_hexpand(True)
        footer.append(info)

        self.generate_button = Gtk.Button(
            label="Genera risposta"
        )
        self.generate_button.add_css_class(
            "primary-action"
        )
        self.generate_button.connect(
            "clicked", self.generate
        )
        footer.append(self.generate_button)

        self.append(footer)

    @staticmethod
    def text(view):
        buffer = view.get_buffer()
        return buffer.get_text(
            buffer.get_start_iter(),
            buffer.get_end_iter(),
            True,
        )

    def copy_response(self, *args):
        self.get_clipboard().set(
            self.response.raw_text
        )
        self.status.set_text("Risposta copiata")

    def clear(self, *args):
        if self.busy:
            return

        self.question.get_buffer().set_text("")
        self.response.set_text("")
        self.show_sources([])
        self.show_formative([])
        self.show_concepts([])
        self.show_warnings([])
        self.copy_button.set_sensitive(False)
        self.status.set_text(
            "Pronto per una nuova elaborazione"
        )
        self.question.grab_focus()

    def choose_model(self, button, kind, dropdown):
        if self.busy:
            return
        import rusca_models
        dialog = Gtk.FileDialog(title="Seleziona un modello GGUF")
        dialog.set_initial_folder(Gio.File.new_for_path(rusca_models.ensure_user_dir(kind)))
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filt = Gtk.FileFilter()
        filt.set_name("GGUF")
        filt.add_pattern("*.gguf")
        filters.append(filt)
        dialog.set_filters(filters)
        def selected(source, result):
            try:
                path = source.open_finish(result).get_path()
            except GLib.Error:
                return
            if path and not self.busy:
                self.model_paths[kind] = path
                dropdown.set_model(Gtk.StringList.new([Path(path).name]))
                dropdown.set_selected(0)
        dialog.open(self.get_root(), None, selected)

    def generate(self, *args):
        if self.busy:
            return

        question = self.text(self.question).strip()

        if not question:
            self.status.set_text(
                "Scrivi prima una domanda."
            )
            return

        if len(question) > 4000:
            self.status.set_text(
                "La domanda è troppo lunga."
            )
            return

        database = None
        if self.mode.get_selected() in (1, 2):
            index = self.project.get_selected()
            if index >= len(self.projects):
                self.status.set_text("Seleziona un progetto.")
                return

            databases = corpus_databases(project_library.PROJECTS / self.projects[index])
            if len(databases) != 1:
                self.status.set_text("Indice culturale assente o ambiguo.")
                return
            database = databases[0]

        models = dict(self.model_paths)
        if not models["llm"] or (database is not None and not models["embedding"]):
            self.status.set_text("Seleziona i modelli necessari.")
            return
        self.mode.set_sensitive(False)
        self.project.set_sensitive(False)
        self.show_sources([])
        self.show_formative([])
        self.show_concepts([])
        self.show_warnings([])
        self.busy = True
        self.generate_button.set_sensitive(False)
        self.clear_button.set_sensitive(False)
        self.copy_button.set_sensitive(False)
        self.question.set_editable(False)
        self.spinner.start()

        self.status.set_text(
            "Avvio del modello ed elaborazione…"
        )

        self.response.set_text(
            "Elaborazione in corso..."
        )

        threading.Thread(
            target=self.worker,
            args=(question, database, self.mode.get_selected(), models),
            daemon=True,
        ).start()

    def worker(self, question, database, mode, models):
        try:
            with NeuralSession() as session:
                client = session.generation(models["llm"])
                if database is not None:
                    embedding, identity, dimensions = session.embedding(models["embedding"])
                    engine = answer_formative if mode == 2 else answer_documental
                    result = engine(question, database, clients=(client, embedding, identity, dimensions))
                    GLib.idle_add(self.completed, result, None)
                    return
                result = client.chat(
                    [
                        {
                            "role": "system",
                            "content": (
                                "Rispondi in italiano, "
                                "con chiarezza e precisione. "
                                "Non inventare informazioni."
                            ),
                        },
                        {
                            "role": "user",
                            "content": question,
                        },
                    ],
                    max_tokens=1024,
                    temperature=0.0,
                    seed=42,
                )

                GLib.idle_add(
                    self.completed,
                    result,
                    None,
                )

        except Exception as error:
            GLib.idle_add(
                self.completed,
                None,
                type(error).__name__,
            )

    def completed(self, result, error):
        self.busy = False
        self.spinner.stop()
        self.mode.set_sensitive(True)
        self.project.set_sensitive(
            self.mode.get_selected() in (1, 2)
        )
        self.generate_button.set_sensitive(True)
        self.clear_button.set_sensitive(True)
        self.question.set_editable(True)

        if error:
            self.status.set_text(
                "Generazione non riuscita"
            )
            self.response.set_text(
                "Impossibile completare "
                "l'elaborazione.\n\n"
                "Verifica il server locale e "
                "l'autenticazione.\n\n"
                f"Errore: {error}"
            )
            return False

        self.response.set_text(
            result["content"], markdown=True
        )
        self.show_sources(result.get("sources", []))
        self.show_formative(
            result.get("formative_corrections", [])
        )
        self.show_concepts(result.get("cultural_concepts", []))
        self.show_warnings(result.get("cultural_warnings", []))
        self.copy_button.set_sensitive(True)

        if result.get("finish_reason") == "length":
            self.status.set_text(
                "Risposta interrotta: limite raggiunto"
            )
        else:
            self.status.set_text(
                "Elaborazione completata"
            )

        return False

    def show_sources(self, sources):
        self.current_sources = list(sources)
        self.source_button.set_visible(bool(sources))
        self.source_button.set_label(
            f"Fonti documentali ({len(sources)})"
        )

    def open_sources(self, *args):
        window = Adw.Window(
            transient_for=self.get_root(),
            modal=True,
            default_width=760,
            default_height=620,
        )

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(
            title="Fonti documentali",
            subtitle="Patrimonio culturale",
        ))
        toolbar.add_top_bar(header)

        group = Adw.PreferencesGroup()

        for source in self.current_sources:
            row = Adw.ExpanderRow(
                title=source["reference"] + " - " + source["author"],
                subtitle=source["title"],
            )
            row.set_use_markup(False)

            label = self.response.label(source["content"], False)
            for side in ("top", "bottom", "start", "end"):
                getattr(label, f"set_margin_{side}")(16)

            row.add_row(label)
            group.add(row)

        page = Adw.PreferencesPage()
        page.add(group)
        toolbar.set_content(page)
        window.set_content(toolbar)
        for theme in ("rusca-light", "rusca-dark"):
            if self.get_root().has_css_class(theme):
                window.add_css_class(theme)

        window.present()

    def show_formative(self, corrections):
        self.current_corrections = list(corrections)
        self.formative_button.set_visible(bool(corrections))
        self.formative_button.set_label(
            f"Conoscenze formative ({len(corrections)})"
        )

    def open_formative(self, *args):
        window = Adw.Window(
            transient_for=self.get_root(),
            modal=True,
            default_width=760,
            default_height=620,
        )
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(
            title="Conoscenze formative",
            subtitle="Patrimonio approvato",
        ))
        toolbar.add_top_bar(header)
        group = Adw.PreferencesGroup()

        for correction in self.current_corrections:
            row = Adw.ExpanderRow(
                title=correction["reference"],
                subtitle="Correzione approvata",
            )
            row.set_use_markup(False)
            refs = [
                source["reference"]
                for source in self.current_sources
                if source["uid"] in correction["source_uids"]
            ]
            content = (
                correction["content"]
                + "\n\nFonti associate: "
                + ", ".join(refs)
                + "\n\nIdentificativo: "
                + correction["uid"]
            )
            label = self.response.label(content, False)
            for side in ("top", "bottom", "start", "end"):
                getattr(label, f"set_margin_{side}")(16)
            row.add_row(label)
            group.add(row)

        page = Adw.PreferencesPage()
        page.add(group)
        toolbar.set_content(page)
        window.set_content(toolbar)

        for theme in ("rusca-light", "rusca-dark"):
            if self.get_root().has_css_class(theme):
                window.add_css_class(theme)

        window.present()

    def show_concepts(self, concepts):
        self.current_concepts = list(concepts)
        self.concept_button.set_visible(bool(concepts))
        self.concept_button.set_label(
            f"Concetti culturali ({len(concepts)})"
        )

    def open_concepts(self, *args):
        window = Adw.Window(
            transient_for=self.get_root(),
            modal=True,
            default_width=760,
            default_height=620,
        )
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(
            title="Concetti culturali",
            subtitle="Patrimonio approvato",
        ))
        toolbar.add_top_bar(header)
        group = Adw.PreferencesGroup()

        for concept in self.current_concepts:
            row = Adw.ExpanderRow(
                title=concept["reference"] + " — " + concept["label"],
                subtitle=concept["author"] + " — " + concept["work"],
            )
            row.set_use_markup(False)
            refs = [
                source["reference"]
                for source in self.current_sources
                if source["uid"] in concept["source_uids"]
            ]
            content = (
                concept["definition"]
                + "\n\nFonti associate: "
                + ", ".join(refs)
                + "\n\nIdentificativo: "
                + concept["uid"]
            )
            label = self.response.label(content, False)
            for side in ("top", "bottom", "start", "end"):
                getattr(label, f"set_margin_{side}")(16)
            row.add_row(label)
            group.add(row)

        page = Adw.PreferencesPage()
        page.add(group)
        toolbar.set_content(page)
        window.set_content(toolbar)

        for theme in ("rusca-light", "rusca-dark"):
            if self.get_root().has_css_class(theme):
                window.add_css_class(theme)

        window.present()


    def show_warnings(self, warnings):
        self.current_warnings = list(warnings)
        self.warning_button.set_visible(bool(warnings))
        self.warning_button.set_label(f"Avvisi ({len(warnings)})")

    def open_warnings(self, *args):
        body = "\n\n".join(
            item["label"] + ": " + item["reason"]
            for item in self.current_warnings
        )
        dialog = Adw.AlertDialog(
            heading="Avvisi di elaborazione",
            body=body + "\n\nIl patrimonio culturale resta invariato.",
        )
        dialog.set_body_use_markup(False)
        dialog.add_response("close", "Chiudi")
        dialog.present(self.get_root())
