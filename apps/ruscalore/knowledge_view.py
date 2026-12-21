"""RuscaLore knowledge workspace."""

from gi.repository import Gtk, Adw, GLib
from threading import Thread
import project_library as library
import project_write
from pathlib import Path
import json
from hashlib import sha256
from rusca_formation import validate_report


class KnowledgeView(Gtk.Box):

    def __init__(self):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL
        )

        self.project = None

        self.projects = library.list_projects()

        layout = Gtk.Paned(
            orientation=Gtk.Orientation.HORIZONTAL
        )
        layout.set_vexpand(True)
        layout.set_position(250)
        layout.set_resize_start_child(False)
        layout.set_shrink_start_child(False)
        self.append(layout)

        sidebar = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12
        )
        sidebar.add_css_class("sidebar")
        sidebar.set_size_request(210, -1)

        sidebar.set_margin_top(18)
        sidebar.set_margin_bottom(18)
        sidebar.set_margin_start(12)
        sidebar.set_margin_end(12)

        heading = Gtk.Label(label="Progetti")
        heading.add_css_class("title-3")
        heading.set_xalign(0)
        sidebar.append(heading)

        self.selector = Gtk.DropDown.new_from_strings(
            [
                p.name.replace("-", " ").capitalize()
                for p in self.projects
            ]
        )
        sidebar.append(self.selector)
        new = Gtk.Button(label="Nuovo progetto")
        new.connect("clicked", self.new_project)
        sidebar.append(new)

        sidebar.append(Gtk.Separator())

        navigation = Gtk.ListBox()
        navigation.add_css_class("navigation-sidebar")
        sidebar.append(navigation)

        self.pages = [
            ("Riepilogo", "view-grid-symbolic"),
            ("Documenti", "folder-documents-symbolic"),
            ("Fonti", "accessories-dictionary-symbolic"),
            ("Formazione", "document-edit-symbolic"),
            ("Concetti", "applications-science-symbolic"),
            ("Valutazioni", "document-properties-symbolic"),
        ]

        for title, icon in self.pages:
            row = Gtk.ListBoxRow()
            box = Gtk.Box(spacing=10)
            box.set_margin_top(12)
            box.set_margin_bottom(12)
            box.set_margin_start(10)
            box.set_margin_end(10)

            box.append(
                Gtk.Image.new_from_icon_name(icon)
            )

            label = Gtk.Label(label=title)
            label.set_xalign(0)
            box.append(label)

            row.set_child(box)
            navigation.append(row)

        layout.set_start_child(sidebar)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(
            Gtk.PolicyType.NEVER,
            Gtk.PolicyType.AUTOMATIC
        )

        clamp = Adw.Clamp(maximum_size=1000)

        self.content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=20
        )
        self.content.set_margin_top(30)
        self.content.set_margin_bottom(30)
        self.content.set_margin_start(24)
        self.content.set_margin_end(24)

        clamp.set_child(self.content)
        scroll.set_child(clamp)
        layout.set_end_child(scroll)

        self.navigation = navigation

        navigation.connect(
            "row-selected", self.refresh
        )

        self.selector.connect(
            "notify::selected", self.refresh
        )

        navigation.select_row(
            navigation.get_row_at_index(0)
        )

        self.refresh()

    def notify(self, message):
        dialog = Adw.AlertDialog(heading="RuscaLore", body=str(message))
        dialog.add_response("close", "Chiudi")
        dialog.present(self)

    def new_project(self, *_):
        dialog = Adw.AlertDialog(heading="Nuovo progetto")
        entry = Gtk.Entry(placeholder_text="Nome del progetto")
        dialog.set_extra_child(entry)
        dialog.add_response("cancel", "Annulla")
        dialog.add_response("create", "Crea")
        def response(_, choice):
            if choice != "create":
                return
            try:
                project = project_write.create_project(entry.get_text())
                self.projects = library.list_projects()
                self.selector.set_model(Gtk.StringList.new([p.name for p in self.projects]))
                self.selector.set_selected(self.projects.index(project))
                self.refresh()
            except Exception as error:
                self.notify(error)
        dialog.connect("response", response)
        dialog.present(self)

    def import_path(self, project, path):
        try:
            project_write.import_document(project, path)
            self.refresh()
            self.notify("Documento importato. Non ancora indicizzato.")
        except Exception as error:
            self.notify(error)

    def choose_document(self, *_):
        project = self.project
        dialog = Gtk.FileDialog(title="Importa documento")
        def selected(dialog, result):
            try:
                file = dialog.open_finish(result)
            except Exception:
                return
            path = file.get_path()
            if path:
                self.import_path(project, Path(path))
        dialog.open(self.get_root(), None, selected)

    def clear(self):
        while self.content.get_first_child():
            self.content.remove(
                self.content.get_first_child()
            )

    def heading(self, text):
        label = Gtk.Label(label=text)
        label.add_css_class("title-1")
        label.set_xalign(0)
        label.set_wrap(True)
        self.content.append(label)

    def paragraph(self, text):
        label = Gtk.Label(label=text)
        label.set_wrap(True)
        label.set_xalign(0)
        label.set_selectable(True)
        self.content.append(label)

    def group(self, title):
        group = Adw.PreferencesGroup(title=title)
        self.content.append(group)
        return group

    def row(self, group, title, subtitle=""):
        row = Adw.ActionRow(
            title=str(title),
            subtitle=str(subtitle)
        )
        row.set_use_markup(False)
        group.add(row)
        return row

    def expandable(self, group, title, text, subtitle=""):
        row = Adw.ExpanderRow(
            title=str(title),
            subtitle=str(subtitle)
        )
        row.set_use_markup(False)

        label = Gtk.Label(label=text)
        label.set_wrap(True)
        label.set_selectable(True)
        label.set_xalign(0)
        label.set_margin_top(16)
        label.set_margin_bottom(16)
        label.set_margin_start(16)
        label.set_margin_end(16)

        row.add_row(label)
        group.add(row)

    def refresh(self, *args):
        self.clear()

        index = self.selector.get_selected()

        if index >= len(self.projects):
            self.heading("Nessun progetto")
            self.paragraph(
                "Non sono presenti progetti locali."
            )
            return

        self.project = self.projects[index]

        selected = self.navigation.get_selected_row()
        page = selected.get_index() if selected else 0

        try:
            handlers = [
                self.overview,
                self.documents,
                self.sources,
                self.formation,
                self.concepts,
                self.evaluations,
            ]

            handlers[page]()

        except Exception as error:
            self.clear()
            self.heading("Impossibile leggere i dati")
            self.paragraph(str(error))

    def overview(self):
        self.heading(
            self.project.name.replace("-", " ").capitalize()
        )

        self.paragraph(
            "Il tuo patrimonio culturale."
        )

        data = library.summary(self.project)

        grid = Gtk.Grid(
            column_spacing=12,
            row_spacing=12,
            column_homogeneous=True
        )

        items = [
            ("Documenti", data["documents"]),
            ("Unità documentali", data["sources"]),
            ("Conoscenze formative", data["corrections"]),
            ("Concetti", data["concepts"]),
        ]

        for index, (title, value) in enumerate(items):
            card = Gtk.Box(
                orientation=Gtk.Orientation.VERTICAL,
                spacing=8
            )
            card.add_css_class("lore-card")

            number = Gtk.Label(label=str(value))
            number.add_css_class("title-1")
            number.add_css_class("lore-number")

            label = Gtk.Label(label=title)
            label.set_wrap(True)

            card.append(number)
            card.append(label)

            grid.attach(
                card, index % 2, index // 2, 1, 1
            )

        self.content.append(grid)

        group = self.group("Attività del progetto")
        self.row(
            group,
            "File di valutazione",
            str(data["evaluations"])
        )

        self.paragraph(
            "Consultazione locale in sola lettura."
        )

    def choose_index_model(self, *_):
        if getattr(self, "index_busy", False):
            return
        project = self.project
        dialog = Gtk.FileDialog(title="Modello embedding GGUF")
        def selected(dialog, result):
            try:
                path = dialog.open_finish(result).get_path()
            except Exception:
                return
            if not path or getattr(self, "index_busy", False):
                return
            self.index_busy = True
            progress = Adw.AlertDialog(heading="Indicizzazione", body="Avvio del modello…")
            progress.set_can_close(False)
            progress.present(self)
            def update(n, total):
                progress.set_body(f"Unità indicizzate: {n}/{total}")
                return False
            def done(message):
                self.index_busy = False
                progress.set_can_close(True)
                progress.close()
                self.refresh()
                self.notify(message)
                return False
            def worker():
                try:
                    from rusca_runtime import NeuralSession
                    from rusca_index import build_index
                    with NeuralSession() as session:
                        client, identity, dimensions = session.embedding(path)
                        count = build_index(project, client, identity, dimensions,
                            lambda n,t: GLib.idle_add(update,n,t))
                    message = f"Indicizzazione completata: {count} unità."
                except Exception as error:
                    message = str(error)
                GLib.idle_add(done,message)
            Thread(target=worker, daemon=False).start()
        dialog.open(self.get_root(), None, selected)

    def documents(self):
        self.heading("Documenti")
        group = self.group("Libreria")
        button = Gtk.Button(label="Importa documento…")
        button.connect("clicked", self.choose_document)
        group.add(button)
        button = Gtk.Button(label="Indicizza i documenti…")
        button.connect("clicked", self.choose_index_model)
        group.add(button)
        for lang, label in (("it", "Importa guida italiana"), ("en", "Importa guida inglese")):
            button = Gtk.Button(label=label)
            path = Path(__file__).resolve().parent / "library" / f"GUIDA-RUSCALORE_{lang}.md"
            button.connect("clicked", lambda _, p=path: self.import_path(self.project, p))
            group.add(button)

        for path in library.list_files(
            self.project, "documents"
        ):
            self.row(
                group,
                path.stem,
                f"{path.suffix.upper().lstrip('.')} · "
                f"{path.stat().st_size / 1024:.1f} KiB"
            )

    def sources(self):
        self.heading("Fonti documentali")
        group = self.group("Testi originali")

        for index, source in enumerate(
            library.sources(self.project), 1
        ):
            self.expandable(
                group,
                f"Unità {index} — {source['author']}",
                source["content"],
                source["title"]
            )

    def formation(self):
        self.heading("Conoscenze formative")
        group = self.group("Patrimonio formativo")

        statuses = {
            "approved": "Approvata",
            "pending": "In attesa",
            "rejected": "Rifiutata",
        }

        categories = {
            "linguistic": "Linguistica",
            "logical": "Logica",
            "conceptual": "Concettuale",
            "factual": "Fattuale",
            "interpretative": "Interpretativa",
            "methodological": "Metodologica",
        }

        for item in library.corrections(self.project):
            self.expandable(
                group,
                categories.get(
                    item["category"], item["category"]
                ),
                item["content"],
                statuses.get(
                    item["status"], item["status"]
                )
            )

    def concepts(self):
        self.heading("Concetti")
        items = library.concepts(self.project)

        if not items:
            self.paragraph(
                "Nessun concetto registrato."
            )
            return

        for item in items:
            group = self.group(item["label"])
            details = library.concept_details(self.project, item["uid"])
            sources = library.concept_sources(self.project, item["uid"])

            verified = bool(sources) and all(
                source["verified"] for source in sources
            )

            self.expandable(
                group, "Definizione", item["definition"],
                item["author"] + " — " + item["work"]
            )

            self.expandable(
                group, "Stato culturale",
                "Stato registrato: " + item["status"] + "\\n"
                + ("Fonti corrispondenti" if verified
                   else "Verifica documentale non confermata")
            )

            for entry in sources:
                source = entry["source"]
                status = (
                    "Fonte verificata" if entry["verified"]
                    else "Fonte non verificata"
                )
                self.expandable(
                    group, status,
                    source["content"] if source else "Fonte non disponibile.",
                    source["title"] if source else ""
                )

            for review in details["reviews"]:
                self.expandable(
                    group, "Revisione umana",
                    review["decision"] + "\\n" + review["note"],
                    review["reviewer"]
                )

            for origin in details["origins"]:
                self.expandable(
                    group, "Provenienza formativa",
                    origin["report_filename"] + "\\nSHA-256: "
                    + origin["report_sha256"],
                    "Revisione " + str(origin["revision"])
                )

    def evaluations(self):
        from rusca_formation import verify_history

        self.heading("Valutazioni")
        studies = {}
        technical = []
        invalid = []

        for path in library.list_files(
            self.project, "evaluations"
        ):
            if not (
                path.name.startswith("study-")
                and path.suffix == ".json"
            ):
                technical.append(path)
                continue

            try:
                payload = path.read_bytes()
                digest = sha256(payload).hexdigest()
                report = json.loads(payload.decode("utf-8"))
                card = validate_report(report)
                history = verify_history(path)

                if history[-1]["sha256"] != digest:
                    raise ValueError("Rapporto modificato.")

                root = history[0]["sha256"]
                studies.setdefault(root, []).append(
                    (report["revision"], path, digest, report, card)
                )
            except Exception as error:
                invalid.append((path, str(error)))

        for entries in studies.values():
            entries.sort(key=lambda item: (item[0], item[1].name))
            card = entries[0][4]
            group = self.group(card["concept"])

            for number, path, digest, report, card in entries:
                title = (
                    "Studio originale" if number == 1
                    else f"Revisione {number}"
                )
                row = self.row(
                    group, title,
                    card["author"] + " · " + card["work"]
                    + " · Non approvato"
                )
                button = Gtk.Button(label="Esamina studio")
                button.add_css_class("primary-action")
                button.set_valign(Gtk.Align.CENTER)
                button.connect(
                    "clicked", self.open_review, report, card,
                    path, digest, self.project
                )
                row.add_suffix(button)

        if invalid:
            group = self.group("Rapporti non validi")
            for path, error in invalid:
                self.row(group, path.name, error)

        if technical:
            group = self.group("Archivio tecnico sperimentale")
            for path in technical:
                self.row(group, path.name)

    def open_review(self, button, report, card, path, digest, project):
        from review_view import ReviewWindow
        window = ReviewWindow(self.get_root(), report, card)
        window.previous_path = path
        window.expected_sha256 = digest
        window.databases = library.corpus_databases(project)
        window.present()
