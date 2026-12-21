# SPDX-License-Identifier: GPL-3.0-or-later
"""Cultural knowledge acquisition window.
Copyright (C) 2026 Nunzio Curcuruto.
"""

from gi.repository import Gtk, Adw


class AcquisitionWindow(Adw.Window):

    def __init__(self, parent, prepared, report):
        super().__init__(
            transient_for=parent,
            modal=True,
            default_width=720,
            default_height=680,
        )

        self.prepared = prepared

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(
            title="Acquisizione culturale",
            subtitle=f"Revisione {prepared['revision']}",
        ))
        toolbar.add_top_bar(header)

        self.page = Adw.PreferencesPage()

        group = Adw.PreferencesGroup(
            title=prepared["label"],
            description=prepared["author"] + " — " + prepared["work"],
        )
        self.page.add(group)

        label = Gtk.Label(label=prepared["definition"])
        label.set_wrap(True)
        label.set_selectable(True)
        label.set_xalign(0)

        for side in ("top", "bottom", "start", "end"):
            getattr(label, f"set_margin_{side}")(16)

        group.add(label)
        toolbar.set_content(self.page)
        self.set_content(toolbar)

        for theme in ("rusca-light", "rusca-dark"):
            if parent.has_css_class(theme):
                self.add_css_class(theme)

        sources = Adw.PreferencesGroup(
            title="Fonti documentali",
            description="Seleziona le fonti che sostengono la definizione.",
        )
        self.page.add(sources)
        self.checks = {}

        for item in prepared["documentary_evidence"]:
            ref = item["reference"]
            source = next(
                item for item in report["sources"]
                if item["reference"] == ref
            )
            row = Adw.ExpanderRow(
                title=ref + " — " + source["author"],
                subtitle=source["work"],
            )
            row.set_use_markup(False)

            content = Gtk.Label(label=source["content"])
            content.set_wrap(True)
            content.set_selectable(True)
            content.set_xalign(0)

            for side in ("top", "bottom", "start", "end"):
                getattr(content, f"set_margin_{side}")(16)

            row.add_row(content)
            check = Gtk.CheckButton()
            check.set_valign(Gtk.Align.CENTER)
            row.add_prefix(check)
            sources.add(row)
            self.checks[ref] = check
            check.connect("toggled", self.update_actions)

        approval = Adw.PreferencesGroup(
            title="Approvazione culturale",
            description="Verrà acquisita soltanto la definizione.",
        )
        self.page.add(approval)

        self.reviewer = Adw.EntryRow(title="Revisore")
        approval.add(self.reviewer)
        self.reviewer.connect("changed", self.update_actions)

        self.note = Adw.EntryRow(title="Motivazione")
        approval.add(self.note)
        self.note.connect("changed", self.update_actions)

        self.confirm = Gtk.CheckButton(
            label="Approvo la definizione e le fonti selezionate."
        )
        approval.add(self.confirm)
        self.confirm.connect("toggled", self.update_actions)

        self.acquire = Gtk.Button(label="Acquisisci definizione")
        self.acquire.add_css_class("primary-action")
        self.acquire.set_sensitive(False)
        self.completed = False
        self.acquire.connect("clicked", self.acquire_definition)

        footer = Gtk.Box(spacing=12)
        for side in ("top", "bottom", "start", "end"):
            getattr(footer, f"set_margin_{side}")(16)

        self.status = Gtk.Label(label="In attesa di approvazione")
        self.status.set_xalign(0)
        self.status.set_wrap(True)
        self.status.set_hexpand(True)
        self.status.add_css_class("dim-label")

        footer.append(self.status)
        footer.append(self.acquire)
        toolbar.add_bottom_bar(footer)

    def selected_references(self):
        return [
            ref for ref, check in self.checks.items()
            if check.get_active()
        ]

    def update_actions(self, *args):
        self.acquire.set_sensitive(
            not self.completed
            and bool(self.selected_references())
            and self.confirm.get_active()
            and bool(self.reviewer.get_text().strip())
            and bool(self.note.get_text().strip())
        )


    def acquire_definition(self, *args):
        if self.completed or not self.acquire.get_sensitive():
            return

        from rusca_concepts import ConceptStore
        from rusca_acquisition import migrate_schema, acquire_definition

        parent = self.get_transient_for()
        corpus = parent.databases[0]
        database = corpus.parent / "concepts.sqlite"

        self.acquire.set_sensitive(False)

        try:
            if not database.is_file():
                raise ValueError("Archivio concettuale assente.")

            with ConceptStore(database, corpus) as store:
                migrate_schema(store.db)
                uid = acquire_definition(
                    store,
                    parent.previous_path,
                    self.prepared["report_sha256"],
                    self.selected_references(),
                    reviewer=self.reviewer.get_text().strip(),
                    note=self.note.get_text().strip(),
                    approved_definition=self.prepared["definition"],
                )
        except Exception as error:
            self.status.set_text(f"Acquisizione non riuscita: {error}")
            self.update_actions()
            return

        self.completed = True
        self.status.set_text("Definizione acquisita correttamente.")
        self.status.set_tooltip_text(uid)
        self.reviewer.set_sensitive(False)
        self.note.set_sensitive(False)
        self.confirm.set_sensitive(False)

        for check in self.checks.values():
            check.set_sensitive(False)

        self.update_actions()
