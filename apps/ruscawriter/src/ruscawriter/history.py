# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional per-chapter records. No GTK or changes to exported text."""
import json
from datetime import datetime
from uuid import uuid4

FILES = ("revisions.json", "editorial.json")
KEY = "rw_chapter_id"


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def records(project, chapter, kind, create=False):
    if chapter.is_cover or chapter not in project.chapters:
        raise ValueError("Seleziona un capitolo / Select a chapter")
    name = FILES[kind]
    if any(path.split("/")[-1] == name for path in project._extra_files):
        raise ValueError(f"{name} già in uso o incompatibile / reserved or incompatible file")
    uid = chapter.extra_part_fields.get(KEY)
    if uid is not None and (not isinstance(uid, str) or not uid or sum(
            c.extra_part_fields.get(KEY) == uid for c in project.chapters) != 1):
        raise ValueError("Identificativo ambiguo / Ambiguous chapter identifier")
    if create:
        if uid is None:
            uid = chapter.extra_part_fields[KEY] = uuid4().hex
        return project._history.setdefault(name, {}).setdefault(uid, [])
    return project._history.get(name, {}).get(uid, [])


def snapshot(project, chapter, label):
    rows = records(project, chapter, 0, True)
    item = dict(date=stamp(), label=label.strip()[:120], text=chapter.text, note=chapter.note)
    if rows and all(rows[0][k] == item[k] for k in ("text","note","label")):
        return False
    rows.insert(0, item)
    return True


def restore(project, chapter, item, label):
    if not any(row is item for row in records(project, chapter, 0)):
        raise ValueError("Versione non disponibile / Unavailable version")
    if (chapter.text, chapter.note) == (item["text"], item["note"]):
        return False
    snapshot(project, chapter, label)
    chapter.text, chapter.note = item["text"], item["note"]
    return True


def annotate(project, chapter, label, quote=""):
    label = label.strip()[:500]
    if not label:
        return False
    rows = records(project, chapter, 1, True)
    quote = quote[:500]
    if any(not r["done"] and (r["label"],r["quote"]) == (label,quote) for r in rows):
        return False
    rows.insert(0, dict(date=stamp(), label=label, quote=quote, done=False))
    return True


def read(project):
    for kind, name in enumerate(FILES):
        if name not in project._extra_files:
            continue
        try:
            obj = json.loads(project._extra_files[name].decode("utf-8"))
            if not isinstance(obj, dict) or set(obj) != {"schema","chapters"} or obj["schema"] != "ruscawriter/"+name+"/1":
                continue
            data = obj["chapters"]
            keys = ("date","label","quote") if kind else ("date","label","text","note")
            if not isinstance(data, dict) or not all(isinstance(rows,list) and all(
                    isinstance(r,dict) and all(isinstance(r.get(k),str) for k in keys)
                    and (not kind or isinstance(r.get("done"),bool)) for r in rows)
                    for rows in data.values()):
                continue
        except (ValueError, RecursionError):
            continue
        project._history[name] = data
        del project._extra_files[name]


def write(project, add):
    for name, data in project._history.items():
        rows = {uid: items for uid,items in data.items() if items}
        if rows:
            add(name,json.dumps(dict(schema="ruscawriter/"+name+"/1", chapters=rows),
                                ensure_ascii=False).encode("utf-8"))
