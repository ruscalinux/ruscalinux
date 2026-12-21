# SPDX-License-Identifier: GPL-3.0-or-later
"""RuscaLore cultural training workspace.
Copyright (C) 2026 Nunzio Curcuruto.
"""

from gi.repository import Gtk, Adw


class TrainingView(Gtk.ScrolledWindow):

    def __init__(self):
        super().__init__()
        self.set_policy(
            Gtk.PolicyType.NEVER,
            Gtk.PolicyType.AUTOMATIC,
        )

        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(
            title="Formazione culturale",
            description="Sviluppo e verifica della conoscenza",
        )

        sections = [
            ("Studio e comprensione",
             "Studio delle fonti e dei concetti",
             "folder-documents-symbolic"),
            ("Formazione culturale",
             "Revisione e approvazione delle conoscenze",
             "document-edit-symbolic"),
            ("Valutazione",
             "Verifica delle elaborazioni",
             "document-properties-symbolic"),
        ]

        for title, subtitle, icon in sections:
            row = Adw.ActionRow(
                title=title, subtitle=subtitle
            )
            row.add_prefix(Gtk.Image.new_from_icon_name(icon))
            if title == "Studio e comprensione":
                button = Gtk.Button(label="Apri")
                button.add_css_class("primary-action")
                button.set_valign(Gtk.Align.CENTER)
                button.connect("clicked", self.open_study)
                row.add_suffix(button)
            else:
                row.add_suffix(Gtk.Label(label="In sviluppo"))
            group.add(row)

        page.add(group)

        neural = Adw.PreferencesGroup(
            title="Addestramento neurale"
        )
        row = Adw.ActionRow(
            title="Preparazione dataset",
            subtitle="Esportazione manuale di esempi JSONL",
        )
        row.add_prefix(Gtk.Image.new_from_icon_name(
            "applications-science-symbolic"
        ))
        button = Gtk.Button(label="Apri", valign=Gtk.Align.CENTER)
        button.connect("clicked", self.open_dataset)
        row.add_suffix(button)
        neural.add(row)
        lora = Adw.ActionRow(title="Addestramento LoRA", subtitle="In sviluppo — nessun addestramento disponibile")
        lora.set_sensitive(False)
        neural.add(lora)
        page.add(neural)

        self.set_child(page)

    def open_study(self, *args):
        from study_view import StudyWindow
        window = StudyWindow(self.get_root())
        window.present()

    def open_dataset(self, *args):
        from dataset_view import DatasetWindow
        DatasetWindow(self.get_root()).present()
