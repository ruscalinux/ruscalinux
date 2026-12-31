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
EN: The Editor (phase 2): what RuscaWriter asks a LOCAL language model, and
    how it reads the answers. The model works like a publisher's editor: it
    reads, points at passages and asks questions; it never writes the text.
      - "notes": editor's notes on the open part, each anchored to a short
        exact quotation of the text, with the problem and concrete advice on
        how to fix it (what to split, move, explain, document, remove);
      - "assessment": what works in the part and up to three priorities, in
        order of importance, each with how to act;
      - "summaries": reverse outline, one sentence per paragraph;
      - "questions": three questions of a sceptical but fair reader;
      - "objection": the strongest objection to the thesis (essays).
    Answers are constrained by a JSON schema (response_format of
    llama-server). A note whose quotation is not in the text is dropped, and
    so is any note that proposes rewritten text (rewrite_like()): the author
    always does the writing. No GTK and no network here: requests go through
    rusca_engine.Engine (127.0.0.1 only), or any object with chat(body).
IT: L'Editor (fase 2): che cosa RuscaWriter chiede a un modello linguistico
    LOCALE, e come ne legge le risposte. Il modello lavora come l'editor di
    una casa editrice: legge, indica i passi e fa domande; non scrive mai il
    testo.
      - "notes": note dell'editor sulla parte aperta, ognuna legata a una
        breve citazione esatta del testo, con il problema e un consiglio
        concreto su come intervenire (che cosa dividere, spostare, spiegare,
        documentare, togliere);
      - "assessment": che cosa funziona nella parte e fino a tre priorità,
        in ordine d'importanza, ognuna con il modo di intervenire;
      - "summaries": riassunto inverso, una frase per paragrafo;
      - "questions": tre domande di un lettore scettico ma in buona fede;
      - "objection": l'obiezione più forte alla tesi (saggi).
    Le risposte sono vincolate da uno schema JSON (response_format di
    llama-server). Una nota la cui citazione non è nel testo si scarta, e
    così ogni nota che propone testo riscritto (rewrite_like()): a scrivere
    è sempre l'autore. Niente GTK e niente rete qui: le richieste passano da
    rusca_engine.Engine (solo 127.0.0.1), o da un oggetto con chat(body).
"""

import json
import re

from . import model as _m

KINDS = ("notes", "assessment", "summaries", "questions", "objection")
NOTE_KINDS = ("clarity", "logic", "evidence", "term", "reader", "order")
MAX_INPUT_CHARS = 18000        # con 8192 token di contesto resta posto per la risposta
MAX_PARAGRAPHS = 60
MAX_NOTES = 8
MAX_QUOTE_WORDS = 14
MAX_ADVICE_WORDS = 45
MAX_PRIORITIES = 3
MAX_PER_KIND = 2
CONTEXT = 8192

READER_DESC = {
    "it": {"general": "un lettore non specialista", "informed": "un lettore informato",
           "specialist": "uno specialista"},
    "en": {"general": "a non-specialist reader", "informed": "an informed reader",
           "specialist": "a specialist"},
}

SYSTEM = {
    "it": ("Sei l'editor di una casa editrice di divulgazione: esigente, competente "
           "e rispettoso dell'autore. Il tuo lavoro è far vedere all'autore dove il "
           "testo non funziona, non scriverlo al suo posto. Non riscrivi mai frasi, "
           "non proponi versioni alternative, non correggi: indichi il punto e fai "
           "una domanda o un'osservazione. Rispondi in italiano, in modo breve e "
           "concreto, solo nel formato JSON richiesto."),
    "en": ("You are the editor of a publisher of popular non-fiction: demanding, "
           "knowledgeable and respectful of the author. Your job is to show the "
           "author where the text does not work, not to write it for them. You "
           "never rewrite sentences, never offer alternative versions, never "
           "correct: you point at the passage and ask a question or make a remark. "
           "Answer in the language of the text, briefly and concretely, only in "
           "the requested JSON format."),
}

ASK = {
    "notes": {
        "it": ("Leggi questa parte del testo come la leggerebbe {reader}. Indica al "
               "massimo {n} punti in cui il lettore si fermerebbe: una frase poco "
               "chiara (clarity), un passaggio logico che manca (logic), "
               "un'affermazione che ha bisogno di una prova o di una fonte "
               "(evidence), un termine da spiegare (term), un tono o un livello non "
               "adatti al lettore (reader), un'idea fuori posto (order). Per ogni "
               "punto: \"quote\" è una citazione ESATTA, copiata dal testo, di al "
               "massimo {w} parole; \"kind\" è la categoria; \"question\" dice "
               "con chiarezza qual è il problema per il lettore; \"advice\" è un "
               "consiglio concreto su come intervenire, all'imperativo e in una o "
               "due frasi (per esempio: dividi la frase in due, sposta il dato "
               "dopo l'esempio, spiega il termine con un paragone quotidiano, "
               "aggiungi la fonte del numero, togli la ripetizione), senza mai "
               "scrivere tu la frase nuova. Se la parte funziona, restituisci meno "
               "punti."),
        "en": ("Read this part of the text as {reader} would. Point out at most {n} "
               "places where the reader would stop: an unclear sentence (clarity), a "
               "missing logical step (logic), a claim that needs evidence or a source "
               "(evidence), a term to explain (term), a tone or level that does not "
               "suit the reader (reader), an idea out of place (order). For each "
               "place: \"quote\" is an EXACT quotation copied from the text, at most "
               "{w} words; \"kind\" is the category; \"question\" says clearly what "
               "the problem is for the reader; \"advice\" is concrete advice on how "
               "to fix it, in the imperative and in one or two sentences (for "
               "example: split the sentence in two, move the figure after the "
               "example, explain the term with an everyday comparison, add the "
               "source of the number, remove the repetition), without ever writing "
               "the new sentence yourself. If the part works, return fewer places."),
    },
    "assessment": {
        "it": ("Leggi questa parte del testo come la leggerebbe {reader} e dai "
               "all'autore un giudizio da editor. \"strengths\": al massimo due "
               "cose che funzionano, con il passo a cui ti riferisci. "
               "\"priorities\": al massimo {p} interventi, in ordine di "
               "importanza: per ognuno \"what\" dice che cosa non funziona e "
               "perché pesa sul lettore, \"how\" dice come intervenire, in modo "
               "concreto e all'imperativo (che cosa spostare, dividere, spiegare, "
               "documentare, togliere), senza scrivere tu le frasi nuove. "
               "\"verdict\": una frase sullo stato della parte."),
        "en": ("Read this part of the text as {reader} would and give the author an "
               "editor's assessment. \"strengths\": at most two things that work, "
               "with the passage you mean. \"priorities\": at most {p} changes, in "
               "order of importance: for each, \"what\" says what does not work "
               "and why it matters to the reader, \"how\" says how to fix it, "
               "concretely and in the imperative (what to move, split, explain, "
               "document, remove), without writing the new sentences yourself. "
               "\"verdict\": one sentence on the state of the part."),
    },
    "summaries": {
        "it": ("Ecco i paragrafi di una parte, numerati. Per ogni paragrafo scrivi "
               "UNA frase che dica che cosa afferma davvero, nell'ordine, senza "
               "giudicarlo. Se un paragrafo non afferma niente di preciso, dillo."),
        "en": ("Here are the paragraphs of a part, numbered. For each paragraph "
               "write ONE sentence saying what it actually claims, in order, "
               "without judging it. If a paragraph claims nothing precise, say so."),
    },
    "questions": {
        "it": ("Leggi il testo e scrivi le tre domande più utili che un lettore "
               "scettico ma in buona fede farebbe all'autore: dove non è convinto, "
               "che cosa manca, che cosa vorrebbe verificare. Una domanda per voce."),
        "en": ("Read the text and write the three most useful questions a sceptical "
               "but fair-minded reader would ask the author: where they are not "
               "convinced, what is missing, what they would want to check. One "
               "question per item."),
    },
    "objection": {
        "it": ("Leggi il testo e scrivi l'obiezione più forte alla tesi: prima "
               "l'obiezione in una o due frasi, poi perché è forte, poi che cosa "
               "dovrebbe mostrare l'autore per rispondere. Tre voci."),
        "en": ("Read the text and write the strongest objection to the thesis: "
               "first the objection in one or two sentences, then why it is "
               "strong, then what the author would have to show to answer it. "
               "Three items."),
    },
}

SCHEMA_ITEMS = {"type": "object",
                "properties": {"items": {"type": "array", "items": {"type": "string"}}},
                "required": ["items"]}
SCHEMA_NOTES = {
    "type": "object",
    "properties": {"notes": {"type": "array", "items": {
        "type": "object",
        "properties": {"quote": {"type": "string"},
                       "kind": {"type": "string", "enum": list(NOTE_KINDS)},
                       "question": {"type": "string"},
                       "advice": {"type": "string"}},
        "required": ["quote", "kind", "question", "advice"]}}},
    "required": ["notes"]}
SCHEMA_ASSESSMENT = {
    "type": "object",
    "properties": {
        "strengths": {"type": "array", "items": {"type": "string"}},
        "priorities": {"type": "array", "items": {
            "type": "object",
            "properties": {"what": {"type": "string"}, "how": {"type": "string"}},
            "required": ["what", "how"]}},
        "verdict": {"type": "string"}},
    "required": ["strengths", "priorities", "verdict"]}

# Segni che una nota sta proponendo testo invece di indicare che cosa fare:
# «potresti scrivere…», «ecco una versione…», «per esempio: …». Un consiglio
# all'imperativo («dividi la frase», «riscrivi l'attacco partendo
# dall'esempio») va bene: dice all'autore che cosa fare, non lo fa al suo
# posto.
_REWRITE_RE = re.compile(
    r"\b(?:potresti|potrebbe|puoi|si può|si potrebbe)\s+(?:scrivere|dire|mettere)\b|"
    r"\b(?:scriverei|direi|suggerisco di scrivere|propongo di scrivere|"
    r"ecco una versione|versione alternativa|meglio scrivere|"
    r"(?:così|come segue|per esempio|ad esempio|per es\.|ecco)\s*:\s*[«\"“])|"
    r"\b(?:you could write|you might write|could be rewritten as|here is a (?:version|rewrite)|"
    r"alternative version|i would write|consider writing|better to write|"
    r"(?:like this|as follows|for example|e\.g\.)\s*:\s*[\"“«])",
    re.IGNORECASE)
_QUOTED_RE = re.compile(r"«([^»]+)»|“([^”]+)”|\"([^\"]+)\"")


def ask_lang(lang):
    lang = (lang or "en").split("_")[0].split("-")[0]
    return lang if lang in SYSTEM else "en"


def _norm(text):
    return " ".join((text or "").replace("’", "'").split()).lower()


def plain_text(src):
    """Il testo semplice di un blocco, senza richiami di note e citazioni."""
    plain = _m._strip_inline_md(src)
    plain = re.sub(r"\s*" + _m._FOOTNOTE_LABEL_RE.pattern, "", plain)
    plain = re.sub(r"\s*" + _m._CITE_RE.pattern, "", plain)
    return " ".join(plain.split())


def paragraphs(text, limit=MAX_PARAGRAPHS):
    """I paragrafi di una parte come testo semplice, con l'indice di blocco
    per tornarci."""
    out = []
    blocks = _m.split_blocks(text)[0]
    for bi, item in enumerate(_m.outline(text)):
        if item["kind"] not in ("p", "quote", "list"):
            continue
        src = blocks[bi]
        if item["kind"] == "list":
            # il segno dell'elenco non fa parte del testo
            src = "\n".join(_m._LIST_MARK_RE.sub("", ln, count=1) for ln in src.split("\n"))
        plain = plain_text(src)
        if plain:
            out.append((bi, plain))
    return out[:limit]


def part_plain(text):
    return "\n\n".join(p for _b, p in paragraphs(text))


def _clip(text, limit=MAX_INPUT_CHARS):
    text = text or ""
    if len(text) <= limit:
        return text, False
    return text[:limit].rsplit(" ", 1)[0] + " […]", True


def request(kind, lang, text="", paras=(), thesis="", title="", purpose="",
            reader="general", guide=None, coverage=None):
    """Il corpo della richiesta per llama-server (chat OpenAI). Per
    "summaries" servono paras (testi dei paragrafi), per gli altri text.
    guide (editor_guide.build) aggiunge, per "notes" e "assessment", le
    regole da editor, le segnalazioni della Revisione e le note d'esempio."""
    if kind not in KINDS:
        raise ValueError(kind)
    lang = ask_lang(lang)
    it = lang == "it"
    if kind == "summaries":
        body = "\n\n".join(f"[{n}] {p}" for n, p in enumerate(paras, 1))
    else:
        body = text
    guided = bool(guide) and kind in ("notes", "assessment")
    if guided and kind == "notes" and len(body) > MAX_INPUT_CHARS // 2:
        # una parte lunga lascia poco posto: un esempio solo
        guide = dict(guide, examples=guide.get("examples", [])[:1])
    room = MAX_INPUT_CHARS
    if guided:
        # la guida occupa contesto: il testo si accorcia di altrettanto
        room -= (sum(len(r) for r in guide.get("rules", []))
                 + sum(len(f) for f in guide.get("findings", []))
                 + (sum(len(p) + len(json.dumps(n, ensure_ascii=False)) + 900
                        for p, n in guide.get("examples", [])) if kind == "notes" else 0))
    total = len(body)
    body, clipped = _clip(body, max(4000, room))
    if coverage is not None:
        coverage.update(clipped=clipped, total=total,
                        sent=len(body.removesuffix(" […]")) if clipped else total)
    head = []
    if title:
        head.append(("Titolo: " if it else "Title: ") + title)
    if thesis and kind != "summaries":
        head.append(("Tesi dichiarata dall'autore: " if it else "Thesis stated by the author: ")
                    + thesis)
    if purpose and kind in ("notes", "assessment"):
        head.append(("Scopo di questa parte: " if it else "Purpose of this part: ") + purpose)
    if clipped:
        head.append("(Il testo è stato accorciato.)" if it else "(The text has been shortened.)")
    ask = ASK[kind][lang].format(n=MAX_NOTES, w=MAX_QUOTE_WORDS, p=MAX_PRIORITIES,
                                 reader=READER_DESC[lang].get(reader, READER_DESC[lang]["general"]))
    if guided and guide.get("findings"):
        head += ["", guide["intro_findings"]] + guide["findings"]
    user = "\n".join(head + ["", ask, "", "---", body])
    system = SYSTEM[lang]
    if guided and guide.get("rules"):
        system += "\n\n" + guide["intro_rules"] + "\n" + "\n".join(
            f"- {r}" for r in guide["rules"])
    shots = []
    if guided and kind == "notes":
        # le note d'esempio come scambi già avvenuti: il modello vede la
        # forma della risposta (citazione breve, domanda, consiglio
        # imperativo, nessuna frase riscritta) su testi diversi da quello
        for passage, notes in guide.get("examples", []):
            shots.append({"role": "user", "content": "\n".join([ask, "", "---", passage])})
            shots.append({"role": "assistant",
                          "content": json.dumps({"notes": notes}, ensure_ascii=False)})
    if kind == "notes":
        schema, max_tokens, temp = SCHEMA_NOTES, 150 * MAX_NOTES + 200, 0.3
    elif kind == "assessment":
        schema, max_tokens, temp = SCHEMA_ASSESSMENT, 900, 0.4
    else:
        n = len(paras) if kind == "summaries" else 3
        schema, max_tokens = SCHEMA_ITEMS, 120 * max(1, n) + 200
        temp = 0.3 if kind == "summaries" else 0.6
    return {
        "messages": [{"role": "system", "content": system}] + shots
                    + [{"role": "user", "content": user}],
        "temperature": temp,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "editor", "schema": schema}},
    }


def _json_object(raw):
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def read_items(raw, expected=None):
    """Le voci di una risposta a elenco. Accetta anche un JSON in mezzo a
    testo, o un elenco numerato se il modello ha ignorato lo schema."""
    d = _json_object(raw)
    items = None
    if d is not None and isinstance(d.get("items"), list):
        items = [str(x).strip() for x in d["items"] if str(x).strip()]
    if items is None:
        items = [re.sub(r"^\s*(?:\[\d+\]|\d+[.)]|[-*•])\s*", "", ln).strip()
                 for ln in (raw or "").splitlines() if ln.strip()]
    items = [re.sub(r"^\s*\[\d+\]\s*", "", x) for x in items]
    items = [x for x in items if not rewrite_like(x, "")]
    if expected is not None:
        items = items[:expected]
    return items


def rewrite_like(remark, source):
    """True se un'osservazione propone testo invece di indicare che cosa
    fare: una formula come «potresti scrivere» o «per esempio: "…"», o una
    citazione isolata o di almeno 6 parole che nel testo non c'è."""
    if _REWRITE_RE.search(remark or ""):
        return True
    src = _norm(source)
    for m in _QUOTED_RE.finditer(remark or ""):
        q = next(g for g in m.groups() if g)
        if (len(q.split()) >= 6 or m.group(0) == remark.strip()) and _norm(q) not in src:
            return True
    return False


def find_quote(source, quote):
    """Dove sta la citazione nel sorgente della parte: (inizio, fine) o
    None. Si confrontano le parole, senza badare a spazi, maiuscole,
    apostrofi e segni di formattazione."""
    # l'apostrofo divide le parole: «IPCA» si trova anche in «dall'IPCA»
    q = re.findall(r"[^\W_]+", quote or "", re.UNICODE)
    if not q:
        return None
    source = source or ""
    # i richiami di note e citazioni non sono parole del testo
    skip = [(m.start(), m.end()) for rx in (_m._FOOTNOTE_LABEL_RE, _m._CITE_RE)
            for m in rx.finditer(source)]
    words = [(m.start(), m.end(), m.group(0).lower())
             for m in re.finditer(r"[^\W_]+", source, re.UNICODE)
             if not any(a <= m.start() < b for a, b in skip)]
    target = [w.lower() for w in q]
    n = len(target)
    for i in range(len(words) - n + 1):
        if all(words[i + k][2] == target[k] for k in range(n)):
            return words[i][0], words[i + n - 1][1]
    return None


def read_notes(raw, source):
    """Le note dell'editor, ognuna {"quote", "kind", "question", "start",
    "end"}. Si tengono solo quelle con una citazione breve che è davvero nel
    testo e che non propongono testo riscritto. Restituisce (note,
    scartate)."""
    d = _json_object(raw) or {}
    notes = d.get("notes") if isinstance(d.get("notes"), list) else []
    out, dropped, seen = [], 0, set()
    for n in notes:
        if not isinstance(n, dict):
            dropped += 1
            continue
        quote = str(n.get("quote", "")).strip().strip("«»\"“”")
        question = " ".join(str(n.get("question", "")).split())
        advice = " ".join(str(n.get("advice", "")).split())
        kind = n.get("kind") if n.get("kind") in NOTE_KINDS else "clarity"
        if not quote or not question or len(quote.split()) > MAX_QUOTE_WORDS + 4:
            dropped += 1
            continue
        if rewrite_like(question, source):
            dropped += 1
            continue
        # un consiglio che scrive la frase al posto dell'autore si toglie,
        # la nota resta
        if advice and (rewrite_like(advice, source)
                       or len(advice.split()) > MAX_ADVICE_WORDS):
            advice = ""
        pos = find_quote(source, quote)
        # due note sullo stesso punto, o dello stesso tipo su punti che si
        # sovrappongono, sono una sola; e non più di MAX_PER_KIND note dello
        # stesso tipo
        if (pos is None or pos in seen
                or any(x["kind"] == kind and pos[0] < x["end"] and x["start"] < pos[1]
                       for x in out)
                or sum(1 for x in out if x["kind"] == kind) >= MAX_PER_KIND):
            dropped += 1
            continue
        seen.add(pos)
        out.append({"quote": quote, "kind": kind, "question": question,
                    "advice": advice, "start": pos[0], "end": pos[1]})
    out.sort(key=lambda x: x["start"])
    return out[:MAX_NOTES], dropped


def read_assessment(raw, source):
    """Il giudizio sulla parte: {"strengths": [...], "priorities": [{"what",
    "how"}, ...], "verdict": "..."}, senza le voci che propongono testo
    riscritto. Restituisce (giudizio, scartate)."""
    d = _json_object(raw) or {}
    dropped = 0

    def clean(text):
        return " ".join(str(text or "").split())

    strengths = []
    for x in d.get("strengths") if isinstance(d.get("strengths"), list) else []:
        x = clean(x)
        if not x:
            continue
        if rewrite_like(x, source):
            dropped += 1
            continue
        strengths.append(x)
    priorities = []
    for p in d.get("priorities") if isinstance(d.get("priorities"), list) else []:
        if not isinstance(p, dict):
            dropped += 1
            continue
        what, how = clean(p.get("what")), clean(p.get("how"))
        if not what:
            dropped += 1
            continue
        if rewrite_like(what, source):
            dropped += 1
            continue
        if how and (rewrite_like(how, source) or len(how.split()) > MAX_ADVICE_WORDS * 2):
            how = ""
        priorities.append({"what": what, "how": how})
    verdict = clean(d.get("verdict"))
    if verdict and rewrite_like(verdict, source):
        verdict = ""
    return ({"strengths": strengths[:2], "priorities": priorities[:MAX_PRIORITIES],
             "verdict": verdict}, dropped)


def complete(engine, body, stop=None):
    """La risposta del modello. Con chat_stream (rusca_engine) la richiesta
    si può interrompere con stop; altrimenti chat()."""
    if stop is not None and hasattr(engine, "chat_stream"):
        parts = []
        for text, _reasoning in engine.chat_stream(body, stop):
            parts.append(text)
            if stop.is_set():
                break
        return "".join(parts)
    return engine.chat(body)


class InvalidEditorResponse(ValueError):
    """The model did not return a readable editorial report."""


def ask(engine, kind, lang, text="", paras=(), thesis="", title="", purpose="",
        reader="general", source="", stop=None, guide=None, coverage=None):
    """Fa la richiesta e restituisce il risultato: per "notes" (note,
    scartate), per "assessment" (giudizio, scartate), per gli altri
    l'elenco delle voci."""
    body = request(kind, lang, text, paras, thesis, title, purpose, reader, guide, coverage)
    raw = complete(engine, body, stop)
    if kind in ("notes", "assessment"):
        parsed = _json_object(raw) or {}
        fields = {"notes": list} if kind == "notes" else {
            "strengths": list, "priorities": list, "verdict": str}
        if not all(isinstance(parsed.get(k), t) for k, t in fields.items()):
            raise InvalidEditorResponse()
    if kind == "notes":
        return read_notes(raw, source)
    if kind == "assessment":
        return read_assessment(raw, source)
    return read_items(raw, len(paras) if kind == "summaries" else None)


def engine_args(threads, device=None):
    """Le opzioni di llama-server per RuscaWriter: contesto di 8192 token,
    una richiesta per volta, niente ragionamento (come RuscaTranslator)."""
    args = ["-t", threads, "-c", CONTEXT, "-b", 2048, "-ub", 512,
            "--parallel", 1, "--flash-attn", "on", "-ctk", "q8_0", "-ctv", "q8_0",
            "--reasoning", "off"]
    if device:
        args += ["--device", device]
    return args
