# SPDX-License-Identifier: GPL-3.0-or-later
"""Project-level book design. No GTK dependencies."""
import re

SCROLLBAR_GAP = 18      # margine a destra del contenuto che scorre nei dialoghi

PAPERS = {
    # display, sheet, desk, ink, headings, night sheet, night accent
    "avorio": ("Avorio", "#FFFBF0", "#E6DFD1", "#271C12", "#794820", "#2B241D", "#F5CB96"),
    "salvia": ("Salvia", "#F6F9F5", "#DAE5DC", "#14251B", "#29573D", "#192A23", "#A8DCBA"),
    "mezzanotte": ("Mezzanotte", "#F7F9FC", "#E1E7EF", "#121B31", "#243F75", "#192337", "#AFCDF5"),
}

SECTIONS = (
    ("dedication", "Dedica", "Dedication", "before"),
    ("epigraph", "Epigrafe", "Epigraph", "before"),
    ("preface", "Prefazione", "Preface", "before"),
    ("intro", "Introduzione", "Introduction", "before"),
    ("afterword", "Postfazione", "Afterword", "after"),
    ("thanks", "Ringraziamenti", "Acknowledgements", "after"),
    ("appendix", "Appendice", "Appendix", "after"),
    ("glossary", "Glossario", "Glossary", "after"),
    ("bio", "Biografia", "Biography", "after"),
)

STYLES = {
    "custom": ("Personalizzato", "Custom", "", 0),
    "novel": ("Romanzo", "Novel", "EB Garamond", 11),
    "essay": ("Saggio", "Essay", "EB Garamond", 12),
    "manual": ("Manuale", "Manual", "FreeSans", 11),
    "pocket": ("Tascabile", "Pocket", "EB Garamond", 10),
    "poetry": ("Poesia", "Poetry", "EB Garamond", 13),
}


def language(value):
    parts = str(value or "").strip().replace("_", "-").split("-")
    if not re.fullmatch(r"[a-zA-Z]{2,3}", parts[0]) or any(
            not re.fullmatch(r"[a-zA-Z0-9]{2,8}", p) for p in parts[1:]):
        return ""
    return "-".join([parts[0].lower()] + [
        p.upper() if len(p) == 2 else p.title() if len(p) == 4 else p.lower()
        for p in parts[1:]])


def settings(project):
    raw = project.meta.get("publication")
    return raw if isinstance(raw, dict) else {}


def book_language(project):
    return (language(settings(project).get("language")) or language(project.meta.get("spell_lang"))
            or language(getattr(project, "_lang", "")) or "it")


def style(project):
    return STYLES.get(str(settings(project).get("style")), STYLES["custom"])


def custom_size(project):
    value = settings(project).get("pdf_size", project.meta.get("font_size", 14))
    return max(8, min(48, value)) if type(value) is int else 14


def save_screen_size(project, size):
    # Capture the previous print value before writing the new screen preference.
    project.meta["publication"] = {**settings(project), "pdf_size": custom_size(project)}
    project.meta["font_size"] = size


def included(project, key, fmt):
    rec = settings(project).get(key)
    return not isinstance(rec, dict) or rec.get(fmt) is not False


def extras(project, fmt, side):
    data = settings(project)
    for key, it, en, position in SECTIONS:
        record = data.get(key)
        if side != position or not isinstance(record, dict) or not included(project, key, fmt):
            continue
        text = str(record.get("text") or "").strip()
        if text:
            title = str(record.get("title") or "").strip()
            yield title or (it if book_language(project).split("-")[0] == "it" else en), text


def pdf_parts(project, chapters):
    return [*extras(project, "pdf", "before"), *chapters, *extras(project, "pdf", "after")]
