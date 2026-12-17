#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# RuscaWriter — three-column writing editor for non-fiction
# Copyright (C) 2026  Nunzio Curcuruto
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""
EN: What the Editor gives the model to read before the text (the same idea
    as RuscaTranslator's knowledge base): the Review's findings on the part,
    read without a model, become "already found"; they choose the editor's
    rules and the example notes to show (lang/editor/<lang>.json). The model
    explains and ranks what the Review finds, and adds what only a reader
    can see. No GTK, no network.
IT: Che cosa l'Editor dà da leggere al modello prima del testo (la stessa
    idea della base di conoscenza di RuscaTranslator): le segnalazioni della
    Revisione sulla parte, trovate senza modello, diventano «già trovato» e
    scelgono le regole da editor e le note d'esempio da mostrare
    (lang/editor/<lingua>.json). Il modello spiega e mette in ordine ciò
    che la Revisione trova, e aggiunge ciò che solo un lettore vede.
    Niente GTK, niente rete.
"""

import copy
import json
import os

from .i18n import LANG_DIR

MAX_RULES = 10
MAX_EXAMPLES = 3
MAX_FINDINGS = 8
# le segnalazioni della Revisione che riguardano una parte (le altre sono
# dell'opera intera e l'Editor non le vede)
PART_KINDS = ("data_no_source", "absolute", "quote_no_source", "sentence_long",
              "no_link", "repeated_connective", "early_conclusion", "repetition",
              "para_long", "one_sentence_run", "hard_part", "no_key_terms",
              "thesis_missing_intro", "conclusion_far", "conclusion_copy", "no_objection")


def load_guide(lang):
    """La guida per una lingua, con l'inglese per le altre."""
    for code in (lang, "en"):
        try:
            with open(os.path.join(LANG_DIR, "editor", f"{code}.json"), encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("rules"), list):
                return d
        except (OSError, ValueError):
            continue
    return {"rules": [], "examples": [], "findings": {}}


def findings_for_part(project, ci, lang=None):
    """Le segnalazioni della Revisione sulla parte ci, come (tipo,
    estratto), in ordine di posizione. Si lavora su una copia del progetto."""
    from . import review as rv
    snap = copy.copy(project)
    snap.chapters = [copy.copy(ch) for ch in project.chapters]
    snap.meta = copy.deepcopy(project.meta)
    snap.meta.pop("review_ignored", None)        # l'Editor le vede tutte
    try:
        r = rv.review(snap, lang)
    except Exception:
        return []
    return [(f["kind"], f.get("excerpt") or "") for f in r["findings"]
            if f.get("ci") == ci and f["kind"] in PART_KINDS]


def findings_for_text(text, lang, reader="general"):
    """Le segnalazioni della Revisione su un testo qualsiasi (per il banco di
    prova): una parte sola, in un saggio libero con il lettore dato."""
    from .model import Project
    p = Project()
    p._lang = lang
    p.new_essay("—", "free", lambda k: ("—", ""))
    p.set_essay_field("reader", reader)
    p.meta["spell_lang"] = lang
    ci = next(i for i, ch in enumerate(p.chapters) if not ch.is_cover)
    p.chapters[ci].text = text
    return findings_for_part(p, ci, lang)


def build(lang, findings):
    """La guida per una richiesta: {"rules": [testi], "examples": [(passo,
    note)], "findings": [righe], "intro_rules", "intro_findings"}."""
    g = load_guide(lang)
    kinds = [k for k, _e in findings]
    kset = set(kinds)

    rules = []
    # prima le regole che rispondono alle segnalazioni, nell'ordine in cui
    # compaiono nel testo; poi quelle generali, fino a MAX_RULES
    for k in kinds:
        for r in g.get("rules", []):
            if k in r.get("when", []) and r["text"] not in rules:
                rules.append(r["text"])
    for r in g.get("rules", []):
        if len(rules) >= MAX_RULES:
            break
        if not r.get("when") and r["text"] not in rules:
            rules.append(r["text"])
    rules = rules[:MAX_RULES]

    cats = {r["cat"] for r in g.get("rules", []) if r["text"] in rules}
    scored = []
    for n, ex in enumerate(g.get("examples", [])):
        tags = set(ex.get("tags", []))
        if not tags:
            continue                                   # l'esempio «pulito» a parte
        score = 2 * len(tags & kset) + len(tags & cats)
        scored.append((-score, n, ex))
    scored.sort()
    examples = [(ex["passage"], ex["notes"]) for s, _n, ex in scored[:MAX_EXAMPLES] if s < 0]
    if not kset:
        # senza segnalazioni si mostra anche un testo che va bene così: il
        # modello impara che può non trovare niente
        clean = [ex for ex in g.get("examples", []) if not ex.get("tags")]
        if clean:
            examples = examples[:MAX_EXAMPLES - 1] + [(clean[0]["passage"], clean[0]["notes"])]

    desc = g.get("findings", {})
    lines, seen = [], set()
    for k, excerpt in findings:
        key = (k, excerpt)
        if key in seen or k not in desc:
            continue
        seen.add(key)
        if len(excerpt) >= 60 and " " in excerpt:
            excerpt = excerpt.rsplit(" ", 1)[0] + "…"     # niente parole tagliate
        lines.append(f"- {desc[k]}" + (f": «{excerpt}»" if excerpt else ""))
        if len(lines) >= MAX_FINDINGS:
            break
    return {"rules": rules, "examples": examples, "findings": lines,
            "intro_rules": g.get("intro_rules", ""),
            "intro_findings": g.get("intro_findings", "")}


def for_part(project, ci, lang):
    """La guida per la parte ci del progetto."""
    return build(lang, findings_for_part(project, ci, lang))
