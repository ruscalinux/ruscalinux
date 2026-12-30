# SPDX-License-Identifier: GPL-3.0-or-later
"""Interactive writing and publishing guide. All actions use the host window."""
from gi.repository import Adw, GLib, Gtk
from . import typeset


def show_guide(win, *_):
    win._commit_current()
    it = win.lang == "it"

    def tr(italian, english):
        return italian if it else english

    def label(text, style):
        widget = Gtk.Label(label=text, wrap=True, xalign=0, hexpand=True)
        widget.add_css_class(style)
        return widget

    dlg = Adw.Dialog(title=tr("Dal testo al libro", "From draft to book"),
                     content_width=690, content_height=695)
    view = Adw.ToolbarView()
    dlg.set_child(view)
    view.add_top_bar(Adw.HeaderBar())
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    view.set_content(body)
    stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                      vhomogeneous=False, hexpand=True, vexpand=True)
    tabs = Gtk.StackSwitcher(stack=stack, halign=Gtk.Align.CENTER)
    body.append(tabs)
    body.append(stack)
    chapters = [ch for ch in win.project.chapters if not ch.is_cover]
    words = sum(win._count_words(ch.text) for ch in chapters)
    title = win.project.title or tr("Senza titolo", "Untitled")
    fields = win.project.frontispiece_fields
    empty = [str(c.index) for c in chapters if not c.text.strip()]
    author = fields.get("author", "").strip()
    tex = typeset.available()

    def launch(row, action):
        dlg.close()

        def run():
            if action in ("review", "editor_ai"):
                win._ensure_right()
                if action == "review":
                    win._set_review(True)
                else:
                    win._ed_sync_page()
                win.right_stack.set_visible_child_name(action)
            elif action == "outline" and win._outline_mode:
                pass
            elif action == "preview_all" and win._preview_mode and win._preview_whole:
                pass
            else:
                win.activate_action("win." + action, None)
            return False
        GLib.idle_add(run)

    def page(name, heading, intro):
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        stack.add_titled(scroll, name, name)
        clamp = Adw.Clamp(maximum_size=620)
        scroll.set_child(clamp)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16,
                      margin_start=16, margin_end=16, margin_bottom=24, margin_top=4)
        clamp.set_child(col)
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        hero.add_css_class("rw-book-banner")
        hero.append(label(heading, "title-2"))
        hero.append(label(intro, "body"))
        col.append(hero)
        return col

    def group(col, name):
        g = Adw.PreferencesGroup(title=name)
        col.append(g)
        return g

    def task(g, icon, key, details, action):
        r = Adw.ActionRow(title=GLib.markup_escape_text(win.t(key)),
                          subtitle=GLib.markup_escape_text(details), activatable=True)
        r.add_prefix(Gtk.Image(icon_name=icon))
        r.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        r.connect("activated", launch, action)
        g.add(r)

    a = page(tr("Scrivi", "Write"), title,
             tr(f"Parti del testo  ·  {len(chapters)}     Parole  ·  {words}",
                f"Parts  ·  {len(chapters)}     Words  ·  {words}"))
    g = group(a, tr("Dai forma al progetto", "Shape your project"))
    task(g, "document-new-symbolic", "mi_new",
         tr("Inizia un libro o un saggio. Tieni gli appunti nel pannello delle note.",
            "Start a book or essay. Keep working notes in the notes panel."), "new")
    task(g, "view-list-symbolic", "mi_outline",
         tr("Rileggi la sequenza dei paragrafi prima di spostarli.",
            "Read through your paragraphs before moving them."), "outline")
    task(g, "format-text-rich-symbolic", "mi_md_help",
         tr("Usa titoli, corsivi e citazioni per dare struttura anche all’ebook.",
            "Use headings, italics and quotations to structure the ebook too."), "md_help")
    task(g, "document-save-symbolic", "mi_save",
         tr("Salva il progetto modificabile. Conservalo anche dopo l’esportazione.",
            "Save your editable project. Keep it after exporting."), "save")
    a.append(label(tr("Per tornare qui in qualsiasi momento, premi F1.",
                      "Press F1 to return here at any time."), "dim-label"))

    b = page(tr("Rivedi", "Review"), tr("La voce resta tua", "Keep your voice"),
             tr("Distingui un refuso da una scelta di ritmo. Leggi ogni osservazione nel contesto prima di intervenire.",
                "Distinguish a typo from a choice of rhythm. Read each observation in context before editing."))
    g = group(b, tr("Una lettura alla volta", "One pass at a time"))
    task(g, "object-select-symbolic", "mi_review",
         tr("Esamina ripetizioni, frasi lunghe e passaggi poco collegati. Funziona anche senza IA.",
            "Check repetitions, long sentences and transitions. Works without AI."), "review")
    task(g, "edit-find-symbolic", "mi_find",
         tr("Verifica nomi e termini ricorrenti. Controlla ogni occorrenza prima di sostituirla.",
            "Check names and terms. Review each occurrence before replacing it."), "find")
    g = group(b, tr("Seconda lettura facoltativa", "Optional second reading"))
    if win._ed_available():
        task(g, "user-bookmarks-symbolic", "ed_title",
             tr("Apri le note del modello locale. Decidi tu come intervenire sul testo.",
                "Open local model notes. You decide what to change."), "editor_ai")
    else:
        task(g, "preferences-system-symbolic", "mi_prefs",
             tr("Scegli un modello locale per abilitare l’Editor. Puoi continuare senza modello.",
                "Choose a local model to enable the Editor, or keep working without one."), "preferences")

    c = page(tr("Impagina", "Layout"), tr("Ritmo e spazio sulla pagina", "Space on the page"),
             tr("Per la stampa scegli prima il formato finito. Per l’EPUB lascia che il lettore regoli corpo e dimensione della pagina.",
                "For print, choose the trim size first. In EPUB, let readers control type and page size."))
    g = group(c, tr("Prepara l’edizione", "Prepare the edition"))
    task(g, "document-properties-symbolic", "mi_sections",
         tr("Controlla titolo, autore e frontespizio. Verifica le sezioni di apertura e chiusura.",
            "Check title, author, title page and opening and closing sections."), "sections")
    task(g, "document-page-setup-symbolic", "mi_page_setup",
         tr("Regola formato e margini del PDF. Lascia spazio per la rilegatura secondo le indicazioni della tipografia.",
            "Set PDF size and margins. Allow binding space according to your printer’s instructions."), "page_setup")
    task(g, "view-reveal-symbolic", "mi_preview_all",
         tr("Rileggi il testo formattato. Per verificare salti pagina e numerazione apri il PDF esportato.",
            "Review formatted text. Check page breaks and numbering in the exported PDF."), "preview_all")

    d = page(tr("Esporta", "Export"), tr("Prima della consegna", "Before delivery"),
             tr("Controlli sul progetto aperto", "Open project checks") + "  ·  " + title)
    checks = []
    if not words:
        checks.append(tr("Inserisci il testo del libro.", "Add the book text."))
    if empty:
        checks.append(tr("Parti vuote", "Empty parts") + "  ·  " + ", ".join(empty))
    if not fields.get("title", "").strip():
        checks.append(tr("Controlla il titolo del frontespizio. Il nome del progetto da solo non basta.",
                         "Check the title page. The project name alone is not enough."))
    if not author:
        checks.append(tr("Verifica il nome dell’autore nel frontespizio.", "Check the author on the title page."))
    if not tex:
        checks.append(tr("LuaLaTeX non disponibile. Puoi usare il PDF standard.",
                         "LuaLaTeX unavailable. Standard PDF is available."))
    if checks:
        g = group(d, tr("Da verificare", "Check these items"))
        for item in checks:
            r = Adw.ActionRow(title=GLib.markup_escape_text(item))
            r.add_prefix(Gtk.Image(icon_name="dialog-information-symbolic"))
            g.add(r)
    else:
        d.append(label(tr("Autore presente e parti non vuote. Controlla comunque le copie esportate.",
                          "Author provided and no empty parts. Check both exported files."), "dim-label"))
    g = group(d, tr("Scegli il formato", "Choose a format"))
    task(g, "accessories-dictionary-symbolic", "mi_export_epub",
         tr("Per gli e-reader. Prova il sommario, le note e le immagini con due dimensioni del testo.",
            "For e-readers. Test contents, notes and images at two font sizes."), "export_epub")
    task(g, "application-pdf-symbolic", "mi_export_pdf",
         tr("Per la prova di stampa. Controlla una doppia pagina e stampa un foglio in scala 100%.",
            "For a print proof. Inspect facing pages and print a sheet at actual size."), "export_pdf")
    if tex:
        task(g, "printer-symbolic", "mi_export_pdf_typeset",
             tr("Componi con LuaLaTeX. Verifica caratteri, sillabazione e pagine finali.",
                "Typeset with LuaLaTeX. Check fonts, hyphenation and final pages."), "export_pdf_typeset")
    dlg.present(win)
    return dlg
