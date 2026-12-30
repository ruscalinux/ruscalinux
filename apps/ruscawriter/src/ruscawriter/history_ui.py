# SPDX-License-Identifier: GPL-3.0-or-later
from gi.repository import Gtk, Pango
from . import history


def show(win, kind):
    ch = win.current
    if not ch or ch.is_cover or getattr(win,"_outline_mode",False):
        win.toast(win.t("st_open_chapter"))
        return
    win._commit_current()
    p = win.project
    try:
        history.records(p,ch,kind)
    except ValueError as exc:
        win._error(str(exc))
        return
    title = win.t("st_comments") if kind else win.t("st_versions")
    dialog, box = win._dialog_shell(title,(610,520),spacing=9,margin=14)
    heading = Gtk.Label(label=win._chapter_title(ch),xalign=0,wrap=True)
    heading.add_css_class("heading")
    box.append(heading)
    selection = win.text_buffer.get_selection_bounds()
    quote = win.text_buffer.get_text(*selection,True)[:500] if kind and selection else ""
    hint = (win.t("st_selected_text")+" · "+quote if quote else
            win.t("st_comments_hint")) if kind else win.t("st_versions_hint")
    box.append(Gtk.Label(label=hint,xalign=0,wrap=True))
    entry = Gtk.Entry(max_length=500 if kind else 120,hexpand=True,
        placeholder_text=win.t("st_comment") if kind else win.t("st_optional_name"))
    add = Gtk.Button(label=win.t("st_add") if kind else win.t("st_capture"))
    add.add_css_class("suggested-action")
    line = Gtk.Box(spacing=6)
    line.append(entry)
    line.append(add)
    box.append(line)
    box.append(Gtk.Separator())
    combo = Gtk.ComboBoxText()
    for cell in combo.get_cells():
        if isinstance(cell,Gtk.CellRendererText):
            cell.set_property("ellipsize",Pango.EllipsizeMode.END)
    box.append(combo)
    preview = Gtk.TextView(editable=False,wrap_mode=Gtk.WrapMode.WORD_CHAR,
                           left_margin=10,right_margin=10,top_margin=10,bottom_margin=10)
    box.append(Gtk.ScrolledWindow(child=preview,vexpand=True,min_content_height=125))
    actions = Gtk.Box(spacing=6)
    action = Gtk.Button()
    remove = Gtk.Button.new_from_icon_name("user-trash-symbolic")
    remove.set_tooltip_text(win.t("st_delete_entry"))
    actions.append(action)
    actions.append(remove)
    box.append(actions)

    def selected():
        rows = history.records(p,ch,kind)
        i = combo.get_active()
        return rows[i] if 0 <= i < len(rows) else None

    def display(*_):
        item = selected()
        actions.set_visible(bool(item))
        if not item:
            content = win.t("st_no_entries")
        elif kind:
            content = item["label"] + ("\n\n«"+item["quote"]+"»" if item["quote"] else "")
            action.set_label(win.t("st_reopen") if item["done"] else win.t("st_resolve"))
        else:
            content = item["text"]+"\n\n— "+win.t("col_notes")+" —\n"+item["note"]
            action.set_label(win.t("st_restore") + "…")
        preview.get_buffer().set_text(content)
        preview.scroll_to_iter(preview.get_buffer().get_start_iter(),0,True,0,0)

    def refresh(index=0):
        combo.remove_all()
        rows = history.records(p,ch,kind)
        for r in rows:
            combo.append_text(("✓ " if r.get("done") else "")+r["date"][:19].replace("T"," ")+"  "+r["label"][:60])
        combo.set_visible(bool(rows))
        if rows:
            combo.set_active(min(index,len(rows)-1))
        display()

    def create(*_):
        name = entry.get_text()
        changed = history.annotate(p,ch,name,quote) if kind else history.snapshot(p,ch,name)
        if changed:
            win._mark_dirty()
            entry.set_text("")
            refresh()
        else:
            entry.grab_focus()
            win.toast(win.t("st_empty_entry"))

    def operate(_, delete):
        item = selected()
        if not item:
            return
        if kind and not delete:
            item["done"] = not item["done"]
            win._mark_dirty()
            refresh(combo.get_active())
            return
        dialog.close()
        def accept(idx):
            if idx or win.project is not p or win.current is not ch:
                return
            rows = history.records(p,ch,kind)
            if delete:
                rows.pop(next(i for i,r in enumerate(rows) if r is item))
                win._mark_dirty()
            else:
                win._commit_current()
                if history.restore(p,ch,item,win.t("st_before_restore")):
                    win.current = None
                    win._refresh_chapter_list(ch.index)
                    win._mark_dirty()
                    win._review_text_changed()
            show(win,kind)
        label = win.t("st_delete") if delete else win.t("st_restore")
        body = win.t("st_delete_ask") if delete else win.t("st_restore_ask")
        win._confirm(title,body,[label,win.t("cancel")],1,1,accept)

    combo.connect("changed",display)
    action.connect("clicked",operate,False)
    remove.connect("clicked",operate,True)
    add.connect("clicked",create)
    entry.connect("activate",create)
    refresh()
    win._dialog_present(dialog,box)
