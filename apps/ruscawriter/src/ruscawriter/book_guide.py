# SPDX-License-Identifier: GPL-3.0-or-later
"""Interactive writing and publishing guide. All actions use the host window."""
from gi.repository import Adw, GLib, Gtk
from . import typeset
from .i18n import guide_texts


def show_guide(win, *_):
    win._commit_current()
    texts = guide_texts(win.lang)

    def label(text, style):
        widget = Gtk.Label(label=text, wrap=True, xalign=0, hexpand=True)
        widget.add_css_class(style)
        return widget

    dlg = Adw.Dialog(title=win.t("st_book_guide"),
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
    title = win.project.title or win.t("untitled")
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

    a = page(texts["write"], title,
             texts["counts"].format(parts=len(chapters), words=words))
    g = group(a, texts["shape_your_project"])
    task(g, "document-new-symbolic", "mi_new",
         texts["start_a_book_or_essay"], "new")
    task(g, "view-list-symbolic", "mi_outline",
         texts["read_through_your_paragraphs_before"], "outline")
    task(g, "format-text-rich-symbolic", "mi_md_help",
         texts["use_headings_italics_and_quotations"], "md_help")
    task(g, "document-save-symbolic", "mi_save",
         texts["save_your_editable_project_keep"], "save")
    a.append(label(texts["press_f_to_return_here"], "dim-label"))

    b = page(texts["review"], texts["keep_your_voice"],
             texts["distinguish_a_typo_from_a"])
    g = group(b, texts["one_pass_at_a_time"])
    task(g, "object-select-symbolic", "mi_review",
         texts["check_repetitions_long_sentences_and"], "review")
    task(g, "edit-find-symbolic", "mi_find",
         texts["check_names_and_terms_review"], "find")
    g = group(b, texts["optional_second_reading"])
    if win._ed_available():
        task(g, "user-bookmarks-symbolic", "ed_title",
             texts["open_local_model_notes_you"], "editor_ai")
    else:
        task(g, "preferences-system-symbolic", "mi_prefs",
             texts["choose_a_local_model_to"], "preferences")

    c = page(texts["layout"], texts["space_on_the_page"],
             texts["for_print_choose_the_trim"])
    g = group(c, texts["prepare_the_edition"])
    task(g, "document-properties-symbolic", "mi_sections",
         texts["check_title_author_title_page"], "sections")
    task(g, "document-page-setup-symbolic", "mi_page_setup",
         texts["set_pdf_size_and_margins"], "page_setup")
    task(g, "view-reveal-symbolic", "mi_preview_all",
         texts["review_formatted_text_check_page"], "preview_all")

    d = page(texts["export"], texts["before_delivery"],
             texts["open_project_checks"] + "  ·  " + title)
    checks = []
    if not words:
        checks.append(texts["add_the_book_text"])
    if empty:
        checks.append(texts["empty_parts"] + "  ·  " + ", ".join(empty))
    if not fields.get("title", "").strip():
        checks.append(texts["check_the_title_page_the"])
    if not author:
        checks.append(texts["check_the_author_on_the"])
    if not tex:
        checks.append(texts["lualatex_unavailable_standard_pdf_is"])
    if checks:
        g = group(d, texts["check_these_items"])
        for item in checks:
            r = Adw.ActionRow(title=GLib.markup_escape_text(item))
            r.add_prefix(Gtk.Image(icon_name="dialog-information-symbolic"))
            g.add(r)
    else:
        d.append(label(texts["author_provided_and_no_empty"], "dim-label"))
    g = group(d, texts["choose_a_format"])
    task(g, "accessories-dictionary-symbolic", "mi_export_epub",
         texts["for_e_readers_test_contents"], "export_epub")
    task(g, "application-pdf-symbolic", "mi_export_pdf",
         texts["for_a_print_proof_inspect"], "export_pdf")
    if tex:
        task(g, "printer-symbolic", "mi_export_pdf_typeset",
             texts["typeset_with_lualatex_check_fonts"], "export_pdf_typeset")
    dlg.present(win)
    return dlg
