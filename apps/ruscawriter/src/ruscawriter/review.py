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
EN: The Review (phase 1c): a reading of the whole text WITHOUT a language
    model, which returns findings phrased as questions: flow (connectives
    at the start of paragraphs), structure (thesis, conclusion, balance of
    the parts), cohesion (the thesis words, close repetitions), readability
    (Gulpease for Italian, Flesch for English, long sentences) and rigour
    (data without a source, absolute statements, unsourced quotations, old
    sources). Linguistic checks exist for Italian and English only; for the
    other languages the structure and the numbers are still checked. No GTK
    here: the window shows the findings (review_ui.py).
IT: La Revisione (fase 1c): una lettura di tutto il testo SENZA modello
    linguistico, che restituisce segnalazioni in forma di domanda: flusso
    (i connettivi in apertura di paragrafo), struttura (tesi, conclusione,
    equilibrio delle parti), coesione (le parole della tesi, le ripetizioni
    ravvicinate), leggibilità (Gulpease per l'italiano, Flesch per
    l'inglese, frasi lunghe) e rigore (dati senza fonte, affermazioni
    assolute, citazioni senza fonte, fonti datate). I controlli linguistici
    ci sono solo per italiano e inglese; per le altre lingue restano
    struttura e numeri. Niente GTK qui: le segnalazioni le mostra la
    finestra (review_ui.py).
"""

import ctypes
import datetime
import json
import os
import re

from . import model as _m
from .i18n import LANG_DIR

CATEGORIES = ("structure", "flow", "cohesion", "readability", "rigor")
LANGS = ("it", "en")

# soglie (proposta, da tarare su testi veri: specifiche, regola 11)
PARA_LONG = 200            # parole in un paragrafo
SENTENCE_LONG = 40         # parole in una frase
ONE_SENTENCE_RUN = 3       # paragrafi di una frase sola di seguito
REPEAT_WINDOW = 30         # parole fra due ripetizioni
REPEAT_MIN_LEN = 6         # lettere di una parola che conta come ripetizione
QUOTE_MIN_WORDS = 10
OLD_SOURCES_YEARS = 10
READ_MIN_WORDS = 100       # sotto, l'indice di leggibilità non è affidabile
# soglie di leggibilità per lettore: sotto il valore la parte è segnalata
READ_THRESHOLDS = {
    "it": {"general": 50, "informed": 45},     # Gulpease
    "en": {"general": 50, "informed": 30},     # Flesch Reading Ease
}

_WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
_NUMBER_DATA_RE = re.compile(
    r"\d+(?:[.,]\d+)+|\d+\s?%|\b\d{3,}\b|\b(?:milioni|miliardi|million|billion)\b",
    re.IGNORECASE)
_YEAR_RE = re.compile(r"^(1[0-9]{3}|20[0-9]{2})$")
_QUOTE_RE = re.compile(r"«([^»]+)»|“([^”]+)”|\"([^\"]+)\"")


# ---------------------------------------------------------------------------
# Radici delle parole: la libreria Snowball del sistema (libstemmer0d, già
# in RuscaLinux) con ctypes; senza, un ripiego che toglie le desinenze più
# comuni. Le radici servono solo a riconoscere la stessa parola in forme
# diverse («restauro», «restauri», «restaurare»).
# ---------------------------------------------------------------------------
class _Stemmer:
    _lib = None
    _tried = False

    def __init__(self, lang):
        self.lang = lang
        self._st = None
        lib = self._load()
        if lib is not None:
            name = {"it": b"italian", "en": b"english"}.get(lang)
            if name:
                self._st = lib.sb_stemmer_new(name, b"UTF_8")
        self._cache = {}

    @classmethod
    def _load(cls):
        if not cls._tried:
            cls._tried = True
            for name in ("libstemmer.so.0d", "libstemmer.so.0", "libstemmer.so"):
                try:
                    lib = ctypes.CDLL(name)
                except OSError:
                    continue
                lib.sb_stemmer_new.restype = ctypes.c_void_p
                lib.sb_stemmer_new.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
                lib.sb_stemmer_stem.restype = ctypes.POINTER(ctypes.c_ubyte)
                lib.sb_stemmer_stem.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
                lib.sb_stemmer_length.restype = ctypes.c_int
                lib.sb_stemmer_length.argtypes = [ctypes.c_void_p]
                cls._lib = lib
                break
        return cls._lib

    @property
    def native(self):
        return self._st is not None

    def __call__(self, word):
        w = word.lower().replace("’", "'")
        if w in self._cache:
            return self._cache[w]
        if self._st is not None:
            b = w.encode("utf-8")
            p = self._lib.sb_stemmer_stem(self._st, b, len(b))
            n = self._lib.sb_stemmer_length(self._st)
            out = bytes(p[:n]).decode("utf-8", "replace") if p else w
        else:
            out = w
            for suf in ("azioni", "azione", "mente", "ments", "ment", "ing", "ies",
                        "ione", "ioni", "ità", "ed", "es", "s", "i", "e", "o", "a"):
                if len(out) > len(suf) + 3 and out.endswith(suf):
                    out = out[:-len(suf)]
                    break
        self._cache[w] = out
        return out


def load_review_data(lang):
    """I dati della revisione per una lingua (lang/review/<lingua>.json),
    o None se la lingua non li ha."""
    if lang not in LANGS:
        return None
    try:
        with open(os.path.join(LANG_DIR, "review", f"{lang}.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    d["stopset"] = set(d.get("stopwords", "").split())
    conns = []
    for func, words in (d.get("connectives") or {}).items():
        for w in words:
            conns.append((w.lower(), func))
    # le più lunghe prima: «in conclusione» prima di «in»
    d["conn_list"] = sorted(conns, key=lambda x: -len(x[0]))
    # «e», «and»: legano solo come prima parola del paragrafo (dentro il
    # paragrafo ci sono quasi sempre, e non direbbero niente)
    opens = list(conns)
    for func, words in (d.get("openers") or {}).items():
        for w in words:
            opens.append((w.lower(), func))
    d["open_list"] = sorted(opens, key=lambda x: -len(x[0]))
    return d


# ---------------------------------------------------------------------------
# testo
# ---------------------------------------------------------------------------
def words(text):
    return _WORD_RE.findall(text or "")


def _core(w):
    """La parola senza l'articolo eliso: «un'onda» -> «onda»."""
    for ap in ("'", "’"):
        if ap in w:
            head, tail = w.split(ap, 1)
            if len(head) <= 4:
                return tail
    return w


def split_sentences(text):
    """Le frasi di un testo semplice, con la stessa regola della scaletta
    (model.first_sentence): il punto dopo un'abbreviazione non chiude."""
    t = text or ""
    out, start = [], 0
    for m in _m._SENTENCE_END_RE.finditer(t):
        before = t[start:m.start(1)].split()
        word = before[-1].lower().lstrip("(«\"“'") if before else ""
        if m.group(1).startswith(".") and (word in _m._ABBREVIATIONS
                                           or (len(word) == 1 and word.isalpha())):
            continue
        out.append(t[start:m.end(1)].strip())
        start = m.end()
    rest = t[start:].strip()
    if rest:
        out.append(rest)
    return [s for s in out if s]


def count_syllables(word, lang, hyph=None):
    if hyph is not None:
        try:
            return max(1, len(hyph.positions(word)) + 1)
        except Exception:
            pass
    groups = re.findall(r"[aeiouyàèéìòóùAEIOUY]+", word)
    n = len(groups)
    if lang == "en" and word.lower().endswith("e") and n > 1:
        n -= 1
    return max(1, n)


def readability(text, lang):
    """(indice, parole, frasi): Gulpease per l'italiano (0-100, più alto =
    più facile), Flesch Reading Ease per l'inglese. None se la lingua non
    ha un indice o il testo è vuoto."""
    sents = split_sentences(text)
    ws = words(text)
    if not ws or not sents or lang not in LANGS:
        return None
    if lang == "it":
        letters = sum(len(w.replace("'", "").replace("’", "")) for w in ws)
        v = 89 + (300 * len(sents) - 10 * letters) / len(ws)
    else:
        hyph = None
        try:
            hyph = _m.get_hyphenator("en")
        except Exception:
            hyph = None
        syl = sum(count_syllables(w, lang, hyph) for w in ws)
        v = 206.835 - 1.015 * (len(ws) / len(sents)) - 84.6 * (syl / len(ws))
    return (round(max(0.0, min(100.0, v)), 1), len(ws), len(sents))


def _block_spans(text):
    """I blocchi di primo livello con la loro posizione nel sorgente:
    [(inizio, fine, sorgente, tipo, testo semplice), ...]. I blocchi
    vengono dal motore comune (token.map)."""
    text = (text or "").replace("\r\n", "\n")
    lines = text.split("\n")
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln) + 1)
    out = []
    for tok in _m.md_parser().parse(text):
        if not (tok.level == 0 and tok.nesting >= 0 and tok.map):
            continue
        a, b = tok.map
        b = min(b, len(lines))
        src = "\n".join(lines[a:b]).rstrip("\n")
        if not src.strip():
            continue
        bb = _m.book_blocks(src)
        kind = bb[0][0] if bb else "other"
        plain = ""
        if kind == "p":
            plain = " ".join(_m.plain_runs(r) for r in bb[0][1])
            if len(bb[0][1]) == 1 and len(bb[0][1][0]) == 1 and bb[0][1][0][0][1] == "image":
                kind, plain = "image", ""
        elif kind == "quote":
            plain = " ".join(" ".join(_m.plain_runs(r) for r in x[1])
                             for x in bb[0][1] if x[0] == "p")
        elif kind == "heading":
            plain = _m.plain_runs(bb[0][2])
        # i richiami di note e citazioni non sono testo da leggere
        plain = _m._FOOTNOTE_LABEL_RE.sub("", plain)
        plain = _m._CITE_RE.sub("", plain)
        out.append((offs[a], offs[a] + len(src), src, kind, " ".join(plain.split())))
    return out


def _find(src, needle, base):
    """Posizione (inizio, fine) di needle nel sorgente del blocco, senza
    badare a maiuscole; il blocco intero se non c'è."""
    if needle:
        i = src.lower().find(needle.lower())
        if i >= 0:
            return base + i, base + i + len(needle)
    first = src.split("\n", 1)[0]
    return base, base + len(first)


def _whole_word(text, phrase):
    return re.search(r"(?<![^\W\d_])" + re.escape(phrase) + r"(?![^\W\d_])",
                     text, re.IGNORECASE)


def _opening_connective(plain, data):
    """Il connettivo che apre il paragrafo, se c'è: (parola, funzione)."""
    t = plain.lower().lstrip(" «\"“'(—–-")
    for w, func in data.get("open_list", data["conn_list"]):
        if t.startswith(w) and (len(t) == len(w) or not t[len(w)].isalnum()):
            return w, func
    return None


def _has_connective(plain, data, first_words=12):
    if _opening_connective(plain, data):
        return True
    head = " ".join(plain.split()[:first_words]).lower()
    return any(_whole_word(head, w) for w, _f in data["conn_list"])


def _content_stems(text, data, stem):
    stop = data["stopset"] if data else set()
    out = []
    for w in words(text):
        w = _core(w)
        if w.lower() not in stop and len(w) >= 4:
            out.append(stem(w))
    return out


# ---------------------------------------------------------------------------
# la revisione
# ---------------------------------------------------------------------------
def fingerprint(project, f):
    """L'impronta di una segnalazione, per ricordarla ignorata anche dopo
    altre modifiche: tipo, parte e il pezzo di testo a cui si riferisce."""
    ch = project.chapters[f["ci"]] if f.get("ci") is not None else None
    part = ""
    if ch is not None:
        part = ch.part_key or ch.custom_title or str(f["ci"])
    return f"{f['kind']}|{part}|{(f.get('excerpt') or '')[:60]}"


def review_lang(project):
    """La lingua dell'analisi: quella del controllo ortografico del
    documento, altrimenti quella dell'interfaccia."""
    lang = (project.meta.get("spell_lang") or getattr(project, "_lang", "it") or "it")
    return lang.split("_")[0].split("-")[0]


def review(project, lang=None, today=None):
    """Tutte le segnalazioni del progetto: {"findings": [...], "stats":
    {...}, "lang": lingua, "linguistic": bool}. Ogni segnalazione è un
    dizionario con cat, kind, severity ("info" o "warn"), ci (indice del
    capitolo, o None per tutto il testo), start e end (posizioni nel
    sorgente del capitolo, o None), params ed excerpt."""
    lang = lang or review_lang(project)
    data = load_review_data(lang)
    stem = _Stemmer(lang)
    today = today or datetime.date.today()
    findings = []
    essay = project.is_essay()
    sheet = project.essay if essay else None
    reader = sheet["reader"] if essay else "general"

    def add(cat, kind, ci=None, start=None, end=None, severity="info",
            excerpt="", **params):
        findings.append({"cat": cat, "kind": kind, "severity": severity, "ci": ci,
                         "start": start, "end": end, "params": params,
                         "excerpt": excerpt})

    content = [(i, ch) for i, ch in enumerate(project.chapters) if not ch.is_cover]
    spans = {i: _block_spans(ch.text) for i, ch in content}
    total_words = sum(len(words(" ".join(b[4] for b in spans[i] if b[3] in ("p", "quote"))))
                      for i, _ch in content) or 1

    thesis_stems = set()
    if essay and data:
        thesis_stems = set(_content_stems(sheet["thesis"], data, stem))

    stats = {"parts": {}, "whole": None}
    words_before = 0
    all_prose = []
    contrast_found = False

    for i, ch in content:
        blocks = spans[i]
        prose = [b for b in blocks if b[3] in ("p", "quote")]
        part_text = " ".join(b[4] for b in prose)
        part_words = len(words(part_text))
        all_prose.append(part_text)

        # --- struttura ----------------------------------------------------
        if essay:
            if not ch.text.strip():
                add("structure", "part_empty", i, severity="info")
            elif ch.target_words:
                if part_words > 2 * ch.target_words:
                    add("structure", "part_long", i, n=part_words, g=ch.target_words)
                elif part_words < ch.target_words / 2:
                    add("structure", "part_short", i, n=part_words, g=ch.target_words)

        one_run = 0
        openers = {}
        prev = None
        for (a, b, src, kind, plain) in blocks:
            if kind not in ("p", "quote"):
                prev = None if kind == "heading" else prev
                one_run = 0
                continue
            ws = words(plain)
            sents = split_sentences(plain)
            first_line = src.split("\n", 1)[0][:60]
            if len(ws) > PARA_LONG:
                add("structure", "para_long", i, a, a + len(src.split("\n", 1)[0]),
                    excerpt=first_line, n=len(ws))
            if len(sents) == 1 and kind == "p":
                one_run += 1
                if one_run == ONE_SENTENCE_RUN:
                    add("structure", "one_sentence_run", i, a, a + len(src.split("\n", 1)[0]),
                        excerpt=first_line, n=ONE_SENTENCE_RUN)
            else:
                one_run = 0

            pos = words_before / total_words
            words_before += len(ws)
            if data is not None:
                # --- flusso ------------------------------------------------
                op = _opening_connective(plain, data)
                if op is not None:
                    openers.setdefault(op[0], []).append((a, src))
                    if op[1] == "conclusion" and pos < 0.5:
                        s, e = _find(src, op[0], a)
                        add("flow", "early_conclusion", i, s, e, "warn",
                            excerpt=op[0], w=op[0])
                if any(_whole_word(plain, w) for w, f in data["conn_list"]
                       if f in ("contrast", "concession")):
                    contrast_found = True
                if prev is not None and ws:
                    linked = _has_connective(plain, data)
                    if not linked:
                        mine = set(_content_stems(plain, data, stem))
                        theirs = set(_content_stems(prev, data, stem))
                        linked = bool(mine & theirs)
                    if not linked:
                        add("flow", "no_link", i, a, a + len(src.split("\n", 1)[0]),
                            excerpt=first_line)

                # --- coesione: ripetizioni ravvicinate -----------------------
                last = {}
                for k, w in enumerate(ws):
                    w = _core(w)
                    if (w.lower() in data["stopset"] or len(w) < REPEAT_MIN_LEN
                            or w[0].isupper()):     # i nomi propri si ripetono
                        continue
                    st = stem(w)
                    if st in thesis_stems:
                        continue
                    if st in last and k - last[st] <= REPEAT_WINDOW:
                        # la seconda volta, se si trova nel sorgente
                        occ = list(re.finditer(
                            r"(?<![^\W\d_])" + re.escape(w) + r"(?![^\W\d_])",
                            src, re.IGNORECASE))
                        hit = occ[1] if len(occ) > 1 else (occ[0] if occ else None)
                        s0 = a + hit.start() if hit else a
                        add("cohesion", "repetition", i, s0, s0 + len(w),
                            excerpt=w.lower(), w=w.lower())
                        break           # una per paragrafo basta
                    last[st] = k

                # --- leggibilità: frasi lunghe -----------------------------------
                for sent in sents:
                    n = len(words(sent))
                    if n > SENTENCE_LONG:
                        s, e = _find(src, sent[:30], a)
                        add("readability", "sentence_long", i, s, e, excerpt=sent[:60], n=n)

                # --- rigore ------------------------------------------------
                for phrase in data.get("absolute", []):
                    m = _whole_word(plain, phrase)
                    if m:
                        s, e = _find(src, m.group(0), a)
                        add("rigor", "absolute", i, s, e, excerpt=m.group(0).lower(),
                            w=m.group(0))
            cited = bool(_m.find_citations(src)) or bool(_m._FOOTNOTE_LABEL_RE.search(src))
            if not cited:
                data_hit = None
                for m in _NUMBER_DATA_RE.finditer(plain):
                    tok = m.group(0)
                    if _YEAR_RE.match(tok):
                        continue
                    data_hit = tok
                    break
                if data_hit is None and data is not None:
                    for phrase in data.get("study", []):
                        m = _whole_word(plain, phrase)
                        if m:
                            data_hit = m.group(0)
                            break
                if data_hit is not None:
                    s, e = _find(src, data_hit, a)
                    add("rigor", "data_no_source", i, s, e, "warn", excerpt=data_hit,
                        w=data_hit)
                for m in _QUOTE_RE.finditer(plain):
                    q = next(g for g in m.groups() if g)
                    if len(words(q)) >= QUOTE_MIN_WORDS:
                        s, e = _find(src, q[:30], a)
                        add("rigor", "quote_no_source", i, s, e, "warn", excerpt=q[:60])
            prev = plain

        if data is not None:
            for w, occ in openers.items():
                if len(occ) >= 3:
                    a, src = occ[2]
                    s, e = _find(src, w, a)
                    add("flow", "repeated_connective", i, s, e, excerpt=w, w=w, n=len(occ))

        # --- coesione: le parole della tesi ------------------------------------
        if essay and data is not None and len(thesis_stems) >= 2 and part_words >= 60:
            if not thesis_stems & set(_content_stems(part_text, data, stem)):
                add("cohesion", "no_key_terms", i)

        # --- leggibilità della parte ---------------------------------------------
        r = readability(part_text, lang) if part_words else None
        stats["parts"][i] = r
        th = READ_THRESHOLDS.get(lang, {}).get(reader)
        if r is not None and th is not None and r[1] >= READ_MIN_WORDS and r[0] < th:
            add("readability", "hard_part", i, severity="warn", v=r[0], reader=reader)

    stats["whole"] = readability(" ".join(all_prose), lang)

    # --- struttura del saggio: tesi, conclusione, obiezione -----------------------
    nonempty = [(i, ch) for i, ch in content if ch.text.strip()]
    if essay and data is not None and len(thesis_stems) >= 2 and nonempty:
        i0, ch0 = nonempty[0]
        intro = set(_content_stems(" ".join(b[4] for b in spans[i0]), data, stem))
        if len(thesis_stems & intro) / len(thesis_stems) < 0.5:
            add("structure", "thesis_missing_intro", i0, severity="warn")
        if len(nonempty) > 1:
            il, chl = nonempty[-1]
            concl_text = " ".join(b[4] for b in spans[il] if b[3] in ("p", "quote"))
            concl = set(_content_stems(concl_text, data, stem))
            if len(thesis_stems & concl) / len(thesis_stems) < 0.2:
                add("structure", "conclusion_far", il, severity="warn")
            for sent in split_sentences(concl_text):
                ss = set(_content_stems(sent, data, stem))
                if ss and len(ss & thesis_stems) / len(ss | thesis_stems) >= 0.8:
                    src_l = [b for b in spans[il] if sent[:20] in b[4]]
                    s = e = None
                    if src_l:
                        s, e = _find(src_l[0][2], sent[:30], src_l[0][0])
                    add("structure", "conclusion_copy", il, s, e, excerpt=sent[:60])
                    break
    if essay and data is not None and sheet["scheme"] in ("argument", "comparison") \
            and nonempty and not contrast_found:
        target = next((i for i, ch in content if ch.part_key == "objection"), nonempty[0][0])
        add("flow", "no_objection", target)

    # --- fonti datate --------------------------------------------------------------
    if essay and sheet["scheme"] == "explanation":
        cited = project.resolved_texts()[1]
        by_key = {s["key"]: s for s in project.sources}
        years = []
        for k in cited:
            m = re.search(r"\d{4}", by_key.get(k, {}).get("year", ""))
            if m:
                years.append(int(m.group(0)))
        if years and max(years) < today.year - OLD_SOURCES_YEARS:
            add("rigor", "old_sources", None, n=OLD_SOURCES_YEARS)

    # --- ignorate ------------------------------------------------------------------
    ignored = set(project.meta.get("review_ignored") or [])
    shown, hidden = [], 0
    for f in findings:
        f["id"] = fingerprint(project, f)
        if f["id"] in ignored:
            hidden += 1
        else:
            shown.append(f)
    order = {c: n for n, c in enumerate(CATEGORIES)}
    shown.sort(key=lambda f: (order[f["cat"]], -1 if f["ci"] is None else f["ci"],
                              f["start"] if f["start"] is not None else -1))
    return {"findings": shown, "ignored": hidden, "stats": stats, "lang": lang,
            "linguistic": data is not None, "stemmer": stem.native}


# ---------------------------------------------------------------------------
# segnaletica: la funzione del connettivo che apre un paragrafo
# ---------------------------------------------------------------------------
_DATA_CACHE = {}


def opening_function(plain, lang):
    """La funzione del connettivo con cui comincia un testo semplice
    (addition, contrast, concession, cause, consequence, example, order,
    reformulation, conclusion), o None. Solo per le lingue con i dati
    della revisione."""
    if lang not in _DATA_CACHE:
        _DATA_CACHE[lang] = load_review_data(lang)
    data = _DATA_CACHE[lang]
    if data is None or not plain:
        return None
    hit = _opening_connective(plain, data)
    return hit[1] if hit else None


# ---------------------------------------------------------------------------
# rilettura finale: la lista di controllo del saggio
# ---------------------------------------------------------------------------
CHECKLIST = ("thesis", "support", "objection", "conclusion", "sources", "length", "aloud")
LENGTH_TOLERANCE = 0.10


def checklist(project, result):
    """Le voci della rilettura finale di un saggio, dato il risultato di
    review(): [{"id", "auto": True (la Revisione non trova problemi),
    False (ne trova), None (solo l'autore può dirlo), "done": spuntata,
    "params"}]. Per un libro, []."""
    if not project.is_essay():
        return []
    sheet = project.essay
    kinds = {f["kind"] for f in (result or {}).get("findings", [])}
    content = [ch for ch in project.chapters if not ch.is_cover]
    nonempty = [ch for ch in content if ch.text.strip()]
    done = set(project.meta.get("checklist") or [])
    items = []

    def item(cid, auto, **params):
        items.append({"id": cid, "auto": auto, "done": cid in done, "params": params})

    if not sheet.get("thesis", "").strip():
        item("thesis", False)
    else:
        item("thesis", "thesis_missing_intro" not in kinds)
    item("support", None)
    if sheet.get("scheme") in ("argument", "comparison"):
        item("objection", "no_objection" not in kinds)
    if len(nonempty) > 1:
        item("conclusion", not ({"conclusion_far", "conclusion_copy"} & kinds))
    else:
        item("conclusion", None)
    known = {s.get("key") for s in project.sources}
    unknown = any(k not in known for ch in content
                  for _a, _b, refs in _m.find_citations(ch.text) for k, _p in refs)
    item("sources", not ({"data_no_source", "quote_no_source"} & kinds) and not unknown)
    target = int(sheet.get("target_words") or 0)
    words = sum(_m.count_words(ch.text) for ch in content)
    if target > 0:
        item("length", abs(words - target) <= target * LENGTH_TOLERANCE,
             words=words, target=target)
    else:
        item("length", None, words=words, target=0)
    item("aloud", None)
    return items


def set_checked(project, cid, on):
    lst = [x for x in (project.meta.get("checklist") or []) if x != cid]
    if on:
        lst.append(cid)
    if lst:
        project.meta["checklist"] = lst
    else:
        project.meta.pop("checklist", None)


def ignore(project, finding_id):
    lst = list(project.meta.get("review_ignored") or [])
    if finding_id not in lst:
        lst.append(finding_id)
    project.meta["review_ignored"] = lst


def unignore_all(project):
    project.meta.pop("review_ignored", None)
