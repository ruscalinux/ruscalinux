# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nunzio Curcuruto
from gi.repository import Gtk, Adw
import project_library as library
from rusca_dataset import export_example


class DatasetWindow(Adw.Window):
    def __init__(self, parent):
        super().__init__(transient_for=parent, modal=True, default_width=680, default_height=620)
        self.set_title('Preparazione dataset')
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        self.set_content(toolbar)
        page = Adw.PreferencesPage()
        toolbar.set_content(page)
        group = Adw.PreferencesGroup(title='Esempio supervisionato', description='Inserisci e verifica manualmente domanda e risposta. Nessun addestramento viene avviato.')
        page.add(group)
        self.projects = library.list_projects()
        self.project = Adw.ComboRow(title='Progetto', model=Gtk.StringList.new([p.name for p in self.projects]))
        group.add(self.project)
        self.split = Adw.ComboRow(title='Partizione', model=Gtk.StringList.new(['train', 'validation', 'test']))
        group.add(self.split)
        self.fields = []
        for title in ('Domanda', 'Risposta attesa'):
            group.add(Gtk.Label(label=title, xalign=0))
            view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
            scroll = Gtk.ScrolledWindow(min_content_height=100)
            scroll.set_child(view)
            group.add(scroll)
            self.fields.append(view.get_buffer())
        self.confirm = Gtk.CheckButton(label='Ho verificato il contenuto e autorizzo il salvataggio.')
        group.add(self.confirm)
        self.status = Gtk.Label(wrap=True, selectable=True)
        group.add(self.status)
        button = Gtk.Button(label='Esporta esempio JSONL')
        button.set_sensitive(bool(self.projects))
        button.connect('clicked', self.save)
        group.add(button)
        if not self.projects:
            self.status.set_text('Crea prima un progetto nella sezione Conoscenza.')

    def save(self, *_):
        try:
            project = self.projects[self.project.get_selected()]
            if project not in library.list_projects():
                raise ValueError('Progetto non disponibile.')
            texts = [b.get_text(b.get_start_iter(), b.get_end_iter(), True) for b in self.fields]
            path = export_example(project / 'datasets', ('train', 'validation', 'test')[self.split.get_selected()], *texts, approved=self.confirm.get_active())
            self.status.set_text('Salvato: ' + path.name)
            self.confirm.set_active(False)
        except Exception as error:
            self.status.set_text(str(error))
