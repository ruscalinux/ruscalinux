#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# revisore.py — strati di qualità di RuscaTranslator (italiano <-> inglese)
# RuscaLinux OS Apps 2.00.0 — Copyright (C) 2026 Nunzio Curcuruto — GPL-3.0-or-later
#
# Il modello non cambia: cambia il modo in cui lavora. Come un traduttore
# umano, prima legge il documento, poi traduce con esempi accanto, poi
# rilegge e corregge solo ciò che è sbagliato.
#
#   1) Scheda del documento: argomento, registro, forma di cortesia, voce
#      narrante, tempo narrativo e termini chiave, scritti una volta dal
#      modello con l'uscita vincolata a uno schema JSON (llama-server).
#   2) Esempi per fenomeno: coppie di frasi tradotte a mano, scelte prima
#      per i fenomeni grammaticali trovati nel blocco (tag delle regole di
#      raglin), poi per somiglianza (BM25 con copertura), e date al modello
#      come turni di conversazione precedenti.
#   3) Verifica deterministica: numeri, Markdown, codice, link, glossario,
#      traduzioni vietate dei falsi amici, lunghezza, residui. Non tocca il
#      testo: produce indizi.
#   4) Stima degli errori (MQM): il modello rilegge sorgente e traduzione con
#      gli indizi della verifica e restituisce un elenco di errori in JSON.
#   5) Correzione mirata: le correzioni puntuali si applicano sul testo
#      (sostituzione dello span, se compare una volta sola); le altre con una
#      sola riscrittura che deve cambiare solo quelle parti.
#   6) Guardia: la versione corretta si tiene solo se la verifica non
#      peggiora e se il testo non è stato riscritto da capo.
#
# Il modulo non parla col motore: riceve una funzione chat(body) -> testo.
# Nessun modulo di rete, nessuna dipendenza oltre la libreria standard.

import hashlib
import json
import math
import os
import re
from collections import Counter

try:
    import raglin
except ImportError:                         # pragma: no cover
    raglin = None

DIR_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rag")
DIR_PKG = "/usr/share/ruscatranslator/rag"


def _dir_utente():
    return raglin.DIR_RAG if raglin else ""


def _dir_dati():
    return raglin.DIR_DATI if raglin else os.path.join(
        os.path.expanduser("~"), ".local", "share", "ruscatranslator")


MODI = ("spenta", "auto", "sempre")          # revisione: mai, solo se serve, sempre
GRAVITA = {"minor": 1, "major": 5, "critical": 10}
MAX_ESEMPI = 3
MAX_CAR_ESEMPI = 1400                        # caratteri di esempi per blocco
SOGLIA_RISCRITTURA = 0.45                    # chrF minimo fra bozza e correzione
RAPPORTI = {("it", "en"): (0.62, 1.30), ("en", "it"): (0.80, 1.65)}

# ═══════════════════════════════════════════════════════════════ testo
RE_FENCE = re.compile(r"^(```|~~~)[^\n]*\n(.*?)^\1[ \t]*$", re.S | re.M)
RE_INLINE_CODE = re.compile(r"`[^`\n]+`")
RE_URL_MD = re.compile(r"\]\(([^)\s]+)")
RE_URL = re.compile(r"https?://[^\s)>\]]+")
RE_NUM = re.compile(r"\d[\d.,\u202f\u00a0']*\d|\d")
RE_PAROLA = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ']+")
RE_FRASE = re.compile(r"[.!?…]+(?=\s|$|[»\"”’)])")


def _senza_codice(testo):
    return RE_INLINE_CODE.sub(" ", RE_FENCE.sub(" ", testo))


def cifre(testo):
    """Numeri del testo ridotti alle sole cifre (1.250,50 e 1,250.50 → 125050).
    I numeri di una cifra si ignorano: spesso si scrivono in lettere."""
    out = Counter()
    for m in RE_NUM.finditer(_senza_codice(testo)):
        d = re.sub(r"\D", "", m.group(0))
        if len(d) >= 2:
            out[d.lstrip("0") or "0"] += 1
    return out


def struttura(testo):
    """Impronta della struttura Markdown: righe non vuote, titoli per livello,
    voci di elenco, righe di tabella, citazioni, blocchi di codice, link,
    codice in linea, note."""
    righe = [r for r in testo.split("\n") if r.strip()]
    senza = RE_FENCE.sub("", testo)
    return {
        "righe": len(righe),
        "titoli": tuple(len(m.group(1)) for m in re.finditer(r"^(#{1,6}) ", senza, re.M)),
        "elenco": len(re.findall(r"^\s*([-*+]|\d+[.)])\s", senza, re.M)),
        "tabella": len(re.findall(r"^\s*\|.*\|\s*$", senza, re.M)),
        "citazioni": len(re.findall(r"^\s*>", senza, re.M)),
        "codice": tuple(m.group(2) for m in RE_FENCE.finditer(testo)),
        "codice_in_linea": tuple(sorted(RE_INLINE_CODE.findall(senza))),
        "url": tuple(sorted(RE_URL_MD.findall(senza) + RE_URL.findall(RE_URL_MD.sub("](", senza)))),
        "note": tuple(sorted(re.findall(r"\[\^[^\]]+\]", senza))),
    }


def frasi(testo):
    return max(1, len(RE_FRASE.findall(_senza_codice(testo))))


def _ngrammi_car(s, n):
    s = re.sub(r"\s+", " ", s)
    return Counter(s[i:i + n] for i in range(len(s) - n + 1))


def chrf(ipotesi, riferimento, n=6, beta=2.0, parole=0):
    """chrF (Popović 2015); con parole=2 è chrF++. Valore fra 0 e 100."""
    precisioni, richiami = [], []
    for k in range(1, n + 1):
        h, r = _ngrammi_car(ipotesi, k), _ngrammi_car(riferimento, k)
        _pr(h, r, precisioni, richiami)
    if parole:
        hw, rw = RE_PAROLA.findall(ipotesi.lower()), RE_PAROLA.findall(riferimento.lower())
        for k in range(1, parole + 1):
            h = Counter(tuple(hw[i:i + k]) for i in range(len(hw) - k + 1))
            r = Counter(tuple(rw[i:i + k]) for i in range(len(rw) - k + 1))
            _pr(h, r, precisioni, richiami)
    if not precisioni:
        return 0.0
    p = sum(precisioni) / len(precisioni)
    r = sum(richiami) / len(richiami)
    if p + r == 0:
        return 0.0
    b2 = beta * beta
    return 100.0 * (1 + b2) * p * r / (b2 * p + r)


def _pr(h, r, precisioni, richiami):
    if not h or not r:
        if h or r:
            precisioni.append(0.0)
            richiami.append(0.0)
        return
    comuni = sum((h & r).values())
    precisioni.append(comuni / sum(h.values()))
    richiami.append(comuni / sum(r.values()))


# ═══════════════════════════════════════════════════════════════ verifica
def verifica(sorgente, tradotto, src, tgt, glossario=None, hints=()):
    """Controlli senza modello. Restituisce una lista di problemi
    {tipo, gravita, testo}: indizi per la revisione, non correzioni."""
    problemi = []

    def p(tipo, gravita, testo):
        problemi.append({"tipo": tipo, "gravita": gravita, "testo": testo})

    if not tradotto.strip():
        p("vuoto", "critical", "the translation is empty")
        return problemi
    # numeri
    cs, ct = cifre(sorgente), cifre(tradotto)
    mancanti = [n for n, c in cs.items() if ct.get(n, 0) < c and not _ora_12(n, tradotto)]
    if mancanti:
        p("numeri", "major", "numbers of the source missing or changed in the translation: "
          + ", ".join(sorted(mancanti)[:8]))
    # struttura
    a, b = struttura(sorgente), struttura(tradotto)
    for chiave, gravita in (("titoli", "major"), ("elenco", "major"), ("tabella", "major"),
                            ("citazioni", "minor"), ("note", "major")):
        if a[chiave] != b[chiave]:
            p("markdown", gravita, f"Markdown {chiave} differ from the source "
              f"({a[chiave]!r} → {b[chiave]!r})")
    if a["codice"] != b["codice"]:
        p("codice", "critical", "a code block was changed: code must be copied verbatim")
    if a["codice_in_linea"] != b["codice_in_linea"]:
        p("codice", "major", "inline code spans differ from the source: copy them verbatim")
    if a["url"] != b["url"]:
        p("link", "major", "link targets differ from the source: copy URLs verbatim")
    if a["righe"] >= 3 and a["righe"] != b["righe"]:
        p("righe", "minor", f"the source has {a['righe']} non-empty lines, the translation "
          f"{b['righe']}: keep line breaks (verse, addresses, signatures)")
    # lunghezza e frasi: omissioni o aggiunte
    ls, lt = len(_senza_codice(sorgente).strip()), len(_senza_codice(tradotto).strip())
    if ls >= 80:
        lo, hi = RAPPORTI.get((src, tgt), (0.6, 1.7))
        r = lt / ls
        if r < lo:
            p("lunghezza", "major", f"the translation is much shorter than the source "
              f"(ratio {r:.2f}): possible omission")
        elif r > hi:
            p("lunghezza", "major", f"the translation is much longer than the source "
              f"(ratio {r:.2f}): possible addition or comment")
        fs, ft = frasi(sorgente), frasi(tradotto)
        if fs >= 4 and ft < fs * 0.6:
            p("frasi", "major", f"{fs} sentences in the source, {ft} in the translation: "
              "possible omission")
    # genere dell'oggetto: «l'avrebbe chiamata» non può diventare «him»
    if src == "it" and tgt == "en":
        for frase, resa, _en in accordo_oggetto(sorgente, tradotto):
            p("accordo", "major", f'"{frase}": the past participle is feminine, so the object '
              f'is a woman ("her"), but the translation has "{resa}"')
    # glossario del documento
    for termine, resa in (glossario or {}).items():
        if not resa or not termine:
            continue
        if re.search(r"(?<!\w)" + re.escape(termine) + r"(?!\w)", sorgente, re.I) and \
                not _contiene_resa(tradotto, resa):
            p("glossario", "minor", f'document term "{termine}" should be rendered as "{resa}"')
    # falsi amici e calchi vietati (voci della base di conoscenza)
    for e, match in hints:
        for pat in _lista(e.get("vietato_" + tgt)):
            try:
                m = re.search(pat, tradotto, re.I)
            except re.error:
                continue
            if m:
                avviso = e.get("warn") or e.get("nota") or ""
                p("falso_amico", "major", f'"{match}" was rendered as "{m.group(0)}", which is '
                  f"usually wrong here. {avviso}".strip())
    # residui di lingua sorgente
    if raglin and raglin.contiene_residui(tradotto, src, tgt):
        p("residui", "major", "some sentences seem to be still in the source language")
    return problemi


AUSILIARI = (r"ha|ho|hai|abbiamo|avete|hanno|avev[aoi]|avevamo|avevate|avevano|avrebbe|"
             r"avrebbero|avrei|avremmo|avreste|avesse|avessi|avessimo|avessero|avrà|avranno|"
             r"avrò|ebbe")
RE_OGGETTO_F = re.compile(
    r"\bl'(?:" + AUSILIARI + r")\s+(?:(?:già|mai|più|ancora|anche|subito|appena|sempre|forse|"
    r"proprio|davvero)\s+)*[a-zà-ù]+(?:at|ut|it|s|ss|st|tt|rt|lt|nt)a\b", re.I)


def _frasi_testo(testo):
    corpo = _senza_codice(testo)
    return [f.strip() for f in re.split(r"(?<=[.!?…])[»\"”’]?\s+", corpo) if f.strip()]


def accordo_oggetto(sorgente, tradotto):
    """Frasi italiane con un oggetto femminile (l'ha vista, l'avrebbe chiamata)
    la cui traduzione, nella stessa posizione, ha «him» e non «her». Le frasi
    si allineano per posizione relativa, con una finestra di una frase."""
    fs, ft = _frasi_testo(sorgente), _frasi_testo(tradotto)
    if not fs or not ft:
        return []
    out = []
    for i, frase in enumerate(fs):
        m = RE_OGGETTO_F.search(frase)
        if not m:
            continue
        j = round(i * len(ft) / len(fs))
        finestra = " ".join(ft[max(0, j - 1):j + 2])
        vicina = ft[min(j, len(ft) - 1)]
        if re.search(r"\bhim\b", vicina, re.I) and not re.search(r"\bher\b", vicina, re.I):
            out.append((m.group(0), "him", vicina))
        elif re.search(r"\bhim\b", finestra, re.I) and not re.search(r"\bher\b", finestra, re.I):
            out.append((m.group(0), "him", None))
    return out


def errori_accordo(sorgente, tradotto):
    """Correzioni proposte dal controllo dell'accordo, quando è sicuro: la
    frase allineata ha un solo «him» (o «himself»). Passano dalla stessa
    guardia delle correzioni del modello."""
    out = []
    for frase, _resa, en in accordo_oggetto(sorgente, tradotto):
        if not en or len(re.findall(r"\bhim(self)?\b", en, re.I)) != 1 or tradotto.count(en) != 1:
            continue
        nuova = re.sub(r"\b(H|h)im(self)?\b",
                       lambda m: ("H" if m.group(1) == "H" else "h") + "er" + (m.group(2) or ""), en)
        out.append({"category": "accuracy/mistranslation", "severity": "major", "span": en,
                    "fix": nuova, "reason": f'"{frase}": feminine participle, the object is a woman'})
    return out


def _ora_12(n, testo):
    """«ore 15» reso «3 p.m.» (o il contrario) non è un numero perso."""
    try:
        h = int(n)
    except ValueError:
        return False
    if h > 99:                                   # 1530 → 15:30
        h, m = divmod(h, 100)
    if not 13 <= h <= 23:
        return False
    return bool(re.search(rf"\b{h - 12}([:.]\d\d)?\s*(p\.?\s?m\.?|pm|o'clock|in the (afternoon|evening))",
                          testo, re.I))


def _lista(v):
    if not v:
        return []
    return [v] if isinstance(v, str) else list(v)


def _contiene_resa(testo, resa):
    """La resa è presente, anche flessa (radice delle parole lunghe)."""
    low = testo.lower()
    for alt in re.split(r"\s*/\s*", resa.lower()):
        parole = RE_PAROLA.findall(alt)
        if parole and all(w[:max(4, len(w) - 2)] in low for w in parole):
            return True
    return False


def peso(problemi):
    return sum(GRAVITA.get(x.get("gravita") or x.get("severity"), 1) for x in problemi)


# ═══════════════════════════════════════════════════════════════ esempi
class Esempi:
    """Coppie tradotte a mano (rag/esempi_*.jsonl): {"it", "en", "tag", "uso"}.
    Prima un esempio per ogni fenomeno trovato nel blocco, poi i più simili
    (BM25 sul lato sorgente) con la copertura degli n-grammi, così due esempi
    non insegnano la stessa cosa."""

    def __init__(self, src, tgt, voci=None):
        self.src, self.tgt = src, tgt
        self.voci = [v for v in (voci if voci is not None else carica_esempi())
                     if v.get(src) and v.get(tgt)]
        self.doc = [self._parole(v[src]) for v in self.voci]
        self.df = Counter(w for d in self.doc for w in set(d))
        self.N = len(self.doc)
        self.avg = (sum(len(d) for d in self.doc) / self.N) if self.N else 1.0

    @staticmethod
    def _parole(s):
        stop = raglin.STOP_TUTTI if raglin else set()
        return [w[:6] for w in re.findall(r"[a-zà-öø-ÿ']{2,}", s.lower()) if w not in stop]

    def _bm25(self, q, i, k1=1.4, b=0.75):
        d = self.doc[i]
        tf = Counter(d)
        s = 0.0
        for w in set(q):
            if w not in tf:
                continue
            idf = math.log(1 + (self.N - self.df[w] + 0.5) / (self.df[w] + 0.5))
            s += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(d) / self.avg))
        return s

    def scegli(self, blocco, tag=(), uso="generale", k=MAX_ESEMPI, max_car=MAX_CAR_ESEMPI):
        if not self.voci or k <= 0:
            return []
        q = self._parole(blocco[:4000])
        punteggi = [self._bm25(q, i) for i in range(self.N)]
        scelti, usati, car = [], set(), 0

        def prendi(i):
            nonlocal car
            v = self.voci[i]
            n = len(v[self.src]) + len(v[self.tgt])
            if i in usati or car + n > max_car:
                return False
            usati.add(i)
            car += n
            scelti.append((v[self.src], v[self.tgt]))
            return True

        # 1) un esempio per fenomeno (nell'ordine dei tag trovati)
        for t in tag:
            cand = [i for i, v in enumerate(self.voci) if t in v.get("tag", ())]
            cand.sort(key=lambda i: (-(uso in self.voci[i].get("uso", (uso,))), -punteggi[i]))
            for i in cand:
                if prendi(i):
                    break
            if len(scelti) >= k:
                return scelti
        # 2) somiglianza con copertura (Agrawal et al. 2023)
        coperte = Counter()
        while len(scelti) < k:
            migliore, mp = None, 0.0
            for i in range(self.N):
                if i in usati or punteggi[i] <= 0:
                    continue
                nuove = sum(1 for w in set(self.doc[i]) if w in q and not coperte[w])
                s = punteggi[i] * (0.4 + 0.6 * nuove / max(1, len(set(q))))
                if s > mp:
                    migliore, mp = i, s
            if migliore is None or not prendi(migliore):
                break
            for w in set(self.doc[migliore]):
                coperte[w] += 1
        return scelti


def carica_esempi():
    voci, visti = [], set()
    for d in (_dir_utente(), DIR_PKG, DIR_SRC):
        if not d or not os.path.isdir(d):
            continue
        for nome in sorted(os.listdir(d)):
            if not (nome.startswith("esempi_") and nome.endswith(".jsonl")):
                continue
            try:
                with open(os.path.join(d, nome), encoding="utf-8") as f:
                    for riga in f:
                        riga = riga.strip()
                        if not riga or riga.startswith("#"):
                            continue
                        try:
                            v = json.loads(riga)
                        except ValueError:
                            continue
                        k = (v.get("it"), v.get("en"))
                        if isinstance(v, dict) and k not in visti:
                            visti.add(k)
                            voci.append(v)
            except OSError:
                continue
    return voci


def turni_esempi(coppie):
    """Gli esempi come conversazione precedente: il modello li imita meglio
    che se sono elencati nel prompt di sistema."""
    msgs = []
    for s, t in coppie:
        msgs.append({"role": "user", "content": s})
        msgs.append({"role": "assistant", "content": t})
    return msgs


# ═══════════════════════════════════════════════════════════════ scheda
SCHEMA_SCHEDA = {
    "type": "object",
    "properties": {
        "topic": {"type": "string", "maxLength": 160},
        "register": {"type": "string", "maxLength": 120},
        "address": {"type": "string", "maxLength": 80},
        "narrator": {"type": "string", "maxLength": 80},
        "tense": {"type": "string", "maxLength": 60},
        "terms": {"type": "array", "maxItems": 10, "items": {
            "type": "object",
            "properties": {"source": {"type": "string", "maxLength": 60},
                           "target": {"type": "string", "maxLength": 60}},
            "required": ["source", "target"]}},
    },
    "required": ["topic", "register", "address", "terms"],
}


def estratto(testo, limite=9000):
    """Fino a limite caratteri: due terzi dall'inizio, un terzo dalla fine."""
    if len(testo) <= limite:
        return testo
    a = limite * 2 // 3
    return testo[:a] + "\n\n[…]\n\n" + testo[-(limite - a):]


def richiesta_scheda(testo, s_nome, t_nome, uso):
    return {
        "messages": [
            {"role": "system", "content": (
                f"You are a senior {s_nome}-to-{t_nome} translator preparing a translation "
                f"brief before translating. Read the {s_nome} document and describe, in "
                "English and concisely: topic; register and tone; form of address to use in "
                f"{t_nome} (for Italian: tu, Lei or voi; for English: how formal); narrator and "
                "point of view if narrative; main narrative tense; up to 10 recurring key terms "
                f"or names with the one {t_nome} rendering to use everywhere (keep proper names "
                "unless an established exonym exists). Text type chosen by the user: "
                f"{uso}. Output JSON only.")},
            {"role": "user", "content": estratto(testo)}],
        "temperature": 0.1, "max_tokens": 500, "reasoning_effort": "none",
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "brief", "schema": SCHEMA_SCHEDA}},
    }


def leggi_json(raw):
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def scheda(chat, testo, src, tgt, s_nome, t_nome, uso="generale"):
    """La scheda del documento, dalla cache o dal modello. I termini che non
    compaiono davvero nel testo si scartano (il modello può inventarli)."""
    h = hashlib.sha1((testo[:20000] + src + tgt + uso).encode("utf-8")).hexdigest()[:16]
    percorso = os.path.join(_dir_dati(), f"scheda_{h}.json")
    try:
        with open(percorso, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        pass
    d = leggi_json(chat(richiesta_scheda(testo, s_nome, t_nome, uso))) or {}
    termini = {}
    for t in d.get("terms") or []:
        s, r = str(t.get("source", "")).strip(), str(t.get("target", "")).strip()
        if s and r and len(s) <= 80 and re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", testo, re.I):
            termini[s] = r
    out = {k: str(d.get(k, "")).strip()[:300] for k in ("topic", "register", "address",
                                                         "narrator", "tense")}
    out["terms"] = termini
    try:
        os.makedirs(_dir_dati(), exist_ok=True)
        with open(percorso, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    return out


def blocco_scheda(s):
    if not s:
        return ""
    etichette = (("topic", "Topic"), ("register", "Register and tone"),
                 ("address", "Form of address"), ("narrator", "Narrator / point of view"),
                 ("tense", "Narrative tense"))
    righe = [f"- {nome}: {s[k]}" for k, nome in etichette if s.get(k)]
    if not righe:
        return ""
    return ("\n[DOCUMENT BRIEF — applies to every chunk; keep register, form of address "
            "and point of view consistent]\n" + "\n".join(righe) + "\n")


# ═══════════════════════════════════════════════════════════════ stima (MQM)
CATEGORIE = ["accuracy/mistranslation", "accuracy/omission", "accuracy/addition",
             "accuracy/untranslated", "terminology", "grammar", "fluency/unidiomatic",
             "style/register", "locale/format", "markup"]

SCHEMA_ERRORI = {
    "type": "object",
    "properties": {"errors": {"type": "array", "maxItems": 8, "items": {
        "type": "object",
        "properties": {
            "category": {"type": "string", "enum": CATEGORIE},
            "severity": {"type": "string", "enum": ["minor", "major", "critical"]},
            "span": {"type": "string"},
            "fix": {"type": "string"},
            "reason": {"type": "string"}},
        "required": ["category", "severity", "span", "fix"]}}},
    "required": ["errors"],
}


def richiesta_stima(sorgente, tradotto, s_nome, t_nome, problemi, note="", scheda_txt=""):
    indizi = "\n".join(f"- [{x['gravita']}] {x['testo']}" for x in problemi) or "- none"
    return {
        "messages": [
            {"role": "system", "content": (
                f"You are an expert {s_nome}-to-{t_nome} reviser. Annotate the errors of the "
                "translation with MQM: category, severity (minor: small imperfection; major: "
                "meaning, register or fluency clearly wrong; critical: misleading or broken), "
                "the exact erroneous span copied from the translation, and the corrected text "
                "for that span. Report only real errors against the source, not stylistic "
                "preferences; at most 8, the most serious first. For an omission, the span is "
                "the translated text right before the gap and the fix is that text plus the "
                "missing part. Never touch code, URLs or Markdown syntax unless they were "
                "altered. If the translation is correct, return an empty list. Output JSON "
                "only." + scheda_txt + (note or ""))},
            {"role": "user", "content": (
                f"[SOURCE — {s_nome}]\n{sorgente}\n\n[TRANSLATION — {t_nome}]\n{tradotto}\n\n"
                "[AUTOMATIC CHECKS — hints, may be false positives: verify each against the "
                f"source]\n{indizi}")}],
        "temperature": 0.0, "max_tokens": 1200, "reasoning_effort": "none",
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "mqm", "schema": SCHEMA_ERRORI}},
    }


def leggi_errori(raw):
    d = leggi_json(raw) or {}
    out = []
    for e in d.get("errors") or []:
        if not isinstance(e, dict):
            continue
        sev = e.get("severity") if e.get("severity") in GRAVITA else "minor"
        out.append({"category": str(e.get("category", "")), "severity": sev,
                    "span": str(e.get("span", "")), "fix": str(e.get("fix", "")),
                    "reason": str(e.get("reason", ""))})
    return out


def da_correggere(errori):
    """Si corregge con almeno un errore major/critical o almeno due minor."""
    return any(e["severity"] != "minor" for e in errori) or len(errori) >= 2


# ═══════════════════════════════════════════════════════════════ correzione
def applica_puntuali(tradotto, errori):
    """Sostituisce gli span che compaiono una volta sola. Restituisce il
    testo e gli errori rimasti (span assente, ambiguo o omissione)."""
    out, resto = tradotto, []
    for e in errori:
        s, f = e["span"], e["fix"]
        rx = _rx_span(s) if s else None
        trovati = rx.findall(out) if rx else []
        if s and f and s != f and len(trovati) == 1 and "\n" not in f.strip("\n") \
                and not RE_FENCE.search(s):
            out = rx.sub(lambda _m: f, out, count=1)
        elif s != f:
            resto.append(e)
    return out, resto


def _rx_span(s):
    """Lo span come parola intera: «it» non deve colpire «with»."""
    inizio = r"(?<!\w)" if re.match(r"\w", s) else ""
    fine = r"(?!\w)" if re.search(r"\w$", s) else ""
    return re.compile(inizio + re.escape(s) + fine)


def richiesta_riscrittura(sorgente, tradotto, errori, s_nome, t_nome, sistema):
    elenco = "\n".join(f"- [{e['severity']} {e['category']}] \"{e['span']}\" → "
                       f"\"{e['fix']}\"" + (f" ({e['reason']})" if e.get("reason") else "")
                       for e in errori)
    return {
        "messages": [
            {"role": "system", "content": sistema + (
                " REVISION MODE: you receive the source, your draft translation and a list "
                "of errors. Output the full corrected translation, changing ONLY what the "
                "listed errors require and keeping every other word, line break and Markdown "
                "mark identical to the draft. No comments.")},
            {"role": "user", "content": (
                f"[SOURCE — {s_nome}]\n{sorgente}\n\n[DRAFT — {t_nome}]\n{tradotto}\n\n"
                f"[ERRORS TO FIX]\n{elenco}")}],
        "temperature": 0.1, "max_tokens": 4096, "reasoning_effort": "none",
    }


def accetta(sorgente, bozza, nuova, src, tgt, glossario=None, hints=()):
    """La correzione vale solo se non peggiora la verifica e non riscrive il
    blocco da capo (chrF fra bozza e correzione sopra la soglia)."""
    if not nuova.strip():
        return False
    pb = peso(verifica(sorgente, bozza, src, tgt, glossario, hints))
    pn = peso(verifica(sorgente, nuova, src, tgt, glossario, hints))
    if pn > pb:
        return False
    return chrf(nuova, bozza) >= SOGLIA_RISCRITTURA * 100


def pulisci(testo):
    """Toglie le etichette che il modello a volte ripete ([TRANSLATION], ...)."""
    t = re.sub(r"^\s*\[(TRANSLATION|DRAFT|CORRECTED TRANSLATION)[^\]\n]*\]\s*\n", "",
               testo.strip("\n"), flags=re.I)
    return t
