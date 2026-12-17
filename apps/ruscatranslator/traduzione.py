#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# traduzione.py — la catena di traduzione di RuscaTranslator, senza GTK
# RuscaLinux OS Apps 2.00.0 — Copyright (C) 2026 Nunzio Curcuruto — GPL-3.0-or-later
#
# La usano la finestra (ruscatranslator.py) e il banco di prova
# (tests/bench_ruscatranslator/bench.py): quello che si misura è quello che
# l'utente riceve. Il motore è un oggetto con chat(body) e
# chat_stream(body, stop_event) (rusca_engine.Engine o un motore finto).

import time

import rusca_markdown as md

try:
    import raglin
except ImportError:
    raglin = None
try:
    import revisore
except ImportError:
    revisore = None

CHUNK_CHAR = 6000                 # caratteri per blocco senza revisione
CHUNK_CHAR_REVISIONE = 3000       # con la revisione: blocchi più corti, errori più facili da vedere
# La scheda serve ai documenti: sotto questa lunghezza costa più di quanto
# aiuta (banco del 17/12/2026: 782 s di schede sui 66 casi brevi, nessun
# caso migliorato da lì).
SOGLIA_SCHEDA = 2000
MAX_TOKENS = 4096
# Un solo campionamento, scelto dopo le prove: basso e riproducibile.
SAMPLING = dict(temperature=0.2, top_p=0.92, top_k=40, min_p=0.08,
                repeat_penalty=1.08)


def build_prompt(s_nome, t_nome, domain):
    prompt = (
        f"You are a professional translator from {s_nome} to {t_nome} of technical, "
        f"humanistic and literary texts. Translate the following Markdown chunk "
        f"completely and faithfully into idiomatic {t_nome}. Preserve all Markdown "
        f"formatting exactly (headings, lists, tables, code fences, links, "
        f"emphasis, footnote markers). Never add notes, comments or explanations. "
        f"Every line of the chunk is content to translate, including quoted "
        f"dialogue, imperatives, interjections and exclamations: render them in "
        f"{t_nome}, never leave them in {s_nome}. When the force of an expression is "
        f"uncertain, choose the most plausible {t_nome} equivalent for the context. "
        f"Output only the translated Markdown.")
    if raglin is not None:
        prompt += raglin.REGOLE_QUALITA + raglin.prompt_uso(domain)
    return prompt


def split_markdown(text, max_chars=CHUNK_CHAR):
    """Blocchi di al massimo max_chars caratteri, tagliati solo fra un blocco
    Markdown e l'altro: un elenco, una tabella, una citazione o un blocco di
    codice non si spezzano mai, anche se contengono righe vuote (righe dei
    blocchi dal motore comune, rusca_markdown.block_ranges). Un blocco più
    lungo di max_chars resta intero. Dentro ogni pezzo il testo è quello
    originale, righe vuote comprese."""
    lines = text.split("\n")
    chunks, first, last, size = [], None, None, 0
    for a, b in md.block_ranges(text):
        length = sum(len(line) + 1 for line in lines[a:b])
        if first is not None and size + length > max_chars:
            chunks.append("\n".join(lines[first:last]).strip("\n"))
            first, size = None, 0
        if first is None:
            first = a
        last, size = b, size + length
    if first is not None:
        chunks.append("\n".join(lines[first:last]).strip("\n"))
    return [c for c in chunks if c.strip()]


def richiesta_termini(terms, s_nome, t_nome):
    """Richiesta per tradurre i termini del glossario del documento."""
    return {
        "messages": [
            {"role": "system", "content":
                f"You are a terminology extractor. Translate each term from {s_nome} "
                f"to {t_nome} as a JSON object {{source_term: target_term}}. "
                "Output JSON only, no prose."},
            {"role": "user", "content": "\n".join(terms)}],
        "temperature": 0.1, "max_tokens": 1024, "reasoning_effort": "none"}


class Traduttore:
    """Una traduzione. Le callback arrivano dal thread di lavoro:
    emit(testo) aggiunge testo, truncate(pos) taglia la traduzione alla
    posizione pos (in caratteri), stage(chiave, i, n) dice la fase."""

    def __init__(self, engine, nomi, emit=None, truncate=None, stage=None):
        self.engine = engine
        self.nomi = nomi                       # codice -> nome inglese della lingua
        self.emit_cb = emit or (lambda t: None)
        self.truncate_cb = truncate or (lambda pos: None)
        self.stage = stage or (lambda chiave, i=0, n=0: None)
        self.written = 0
        self.rapporto = {}

    def _emit(self, testo):
        self.written += len(testo)
        self.emit_cb(testo)

    def _truncate(self, pos):
        self.written = pos
        self.truncate_cb(pos)

    def _stream(self, messages, stop_event):
        body = dict(SAMPLING, messages=messages, max_tokens=MAX_TOKENS, reasoning_effort="none")
        parts = []
        for text, _reasoning in self.engine.chat_stream(body, stop_event):
            if text:
                parts.append(text)
                self._emit(text)
        return "".join(parts)

    def _chat(self, body):
        return self.engine.chat(body)

    def traduci(self, text, src, tgt, domain, stop_event, rag=True, revisione="spenta",
                traduci_termini=None):
        """Traduce text. Restituisce il rapporto: done, total, residues,
        revisioni, errori, tempi per fase, problemi rimasti per blocco."""
        t0 = time.monotonic()
        s_nome, t_nome = self.nomi[src], self.nomi[tgt]
        use_rag = rag and raglin is not None and raglin.attivo(src, tgt)
        rev = revisione if (use_rag and revisore is not None and revisione in revisore.MODI) \
            else "spenta"
        R = self.rapporto = {"done": 0, "total": 0, "residues": 0, "revisioni": 0,
                             "errori": 0, "puntuali": 0, "scartate": 0,
                             "tempi": {}, "blocchi": [], "revisione": rev}
        system = build_prompt(s_nome, t_nome, domain)

        def tempo(fase, inizio):
            R["tempi"][fase] = R["tempi"].get(fase, 0.0) + time.monotonic() - inizio

        session, brief_txt, esempi, brief = None, "", None, None
        if use_rag:
            ti = time.monotonic()
            self.stage("preparing_glossary")
            session = raglin.nuova_sessione(text, src, tgt, traduci_termini=traduci_termini)
            tempo("glossario", ti)
            if rev != "spenta" and len(text) >= SOGLIA_SCHEDA:
                ti = time.monotonic()
                self.stage("preparing_brief")
                try:
                    brief = revisore.scheda(self._chat, text, src, tgt, s_nome, t_nome, domain)
                except Exception:              # la scheda è un aiuto, non un requisito
                    brief = None
                if brief:
                    brief_txt = revisore.blocco_scheda(brief)
                    session.glossario.update(brief.get("terms") or {})
                tempo("scheda", ti)
            if rev != "spenta":
                esempi = revisore.Esempi(src, tgt)
        R["scheda"] = brief
        chunks = split_markdown(text, CHUNK_CHAR_REVISIONE if rev != "spenta" else CHUNK_CHAR)
        R["total"] = len(chunks)
        self.written = 0
        for i, chunk in enumerate(chunks):
            if stop_event.is_set():
                break
            self.stage("progress", i, len(chunks))
            info = {"indice": i, "hint": 0, "esempi": 0, "problemi": [], "errori": [],
                    "corretto": False}
            hints = raglin.suggerimenti(chunk, src, tgt, max_hint=session.max_hint) \
                if session else []
            prompt = system + brief_txt + (session.hint(chunk) if session else "")
            info["hint"] = len(hints)
            messages = [{"role": "system", "content": prompt}]
            if esempi is not None:
                tag = [t for e, _m in hints for t in raglin_tags(e)]
                coppie = esempi.scegli(chunk, tag=tag, uso=domain)
                info["esempi"] = len(coppie)
                messages += revisore.turni_esempi(coppie)
            messages.append({"role": "user", "content": chunk})
            mark = self.written
            ti = time.monotonic()
            out = self._stream(messages, stop_event)
            tempo("traduzione", ti)
            if stop_event.is_set():
                break
            # Spia dei residui: un secondo tentativo se resta testo sorgente.
            if use_rag and out.strip() and raglin.contiene_residui(out, src, tgt):
                R["residues"] += 1
                self._truncate(mark)
                messages[0] = {"role": "system", "content": prompt + raglin.PROMEMORIA_RESIDUI}
                ti = time.monotonic()
                out = self._stream(messages, stop_event)
                tempo("traduzione", ti)
                if stop_event.is_set():
                    break
            if use_rag and out.strip():
                fixed, _notes = raglin.post_process(out, tgt, domain)
                if fixed != out:
                    out = fixed
                    self._truncate(mark)
                    self._emit(fixed)
            # Revisione: verifica, stima degli errori, correzione mirata.
            if rev != "spenta" and out.strip():
                ti = time.monotonic()
                self.stage("reviewing", i, len(chunks))
                nuovo = self._rivedi(chunk, out, src, tgt, s_nome, t_nome, rev, session,
                                     hints, brief_txt, prompt, info, stop_event)
                tempo("revisione", ti)
                if stop_event.is_set():
                    break
                if nuovo != out:
                    fixed, _n = raglin.post_process(nuovo, tgt, domain)
                    out = fixed
                    self._truncate(mark)
                    self._emit(out)
            info["problemi"] = revisore.verifica(chunk, out, src, tgt,
                                                 session.glossario if session else None,
                                                 hints) if revisore else []
            R["blocchi"].append(info)
            if not out.strip():
                break
            if session:
                session.registra(out)
            R["done"] += 1
            if R["done"] < len(chunks):
                self._emit("\n\n")
        R["tempi"]["totale"] = time.monotonic() - t0
        return R

    def _rivedi(self, chunk, out, src, tgt, s_nome, t_nome, rev, session, hints,
                brief_txt, prompt, info, stop_event):
        glos = session.glossario if session else None
        problemi = revisore.verifica(chunk, out, src, tgt, glos, hints)
        if rev == "auto" and not problemi and not any(e.get("warn") for e, _m in hints):
            return out
        note = ""
        avvisi = [f'- "{m}": {e.get("warn")}' for e, m in hints if e.get("warn")]
        if avvisi:
            note = "\n[LINGUISTIC NOTES for this chunk]\n" + "\n".join(avvisi)
        try:
            errori = revisore.leggi_errori(self._chat(revisore.richiesta_stima(
                chunk, out, s_nome, t_nome, problemi, note, brief_txt)))
        except Exception:
            return out
        # Le correzioni sicure dei controlli si aggiungono a quelle del modello,
        # se il modello non ha già segnalato la stessa frase.
        for e in revisore.errori_accordo(chunk, out):
            if not any(x["span"] and x["span"] in e["span"] for x in errori):
                errori.append(e)
        info["errori"] = errori
        self.rapporto["errori"] += len(errori)
        if not errori or not revisore.da_correggere(errori) or stop_event.is_set():
            return out
        nuovo, resto = revisore.applica_puntuali(out, errori)
        if nuovo != out:
            self.rapporto["puntuali"] += 1
        if resto and any(e["severity"] != "minor" for e in resto):
            try:
                riscritto = revisore.pulisci(self._chat(revisore.richiesta_riscrittura(
                    chunk, nuovo, resto, s_nome, t_nome, prompt)))
            except Exception:
                riscritto = ""
            if riscritto and revisore.accetta(chunk, nuovo, riscritto, src, tgt, glos, hints):
                nuovo = riscritto
            elif riscritto:
                self.rapporto["scartate"] += 1
        if nuovo != out and revisore.accetta(chunk, out, nuovo, src, tgt, glos, hints):
            info["corretto"] = True
            self.rapporto["revisioni"] += 1
            return nuovo
        if nuovo != out:
            self.rapporto["scartate"] += 1
        return out


TIPI_CON_ESEMPI = ("falso_amico", "idioma", "pragmatica", "metafora")


def raglin_tags(e):
    """Fenomeni di una voce: i suoi tag o, per alcune famiglie, il tipo."""
    t = e.get("tag")
    if not t:
        return [e["tipo"]] if e.get("tipo") in TIPI_CON_ESEMPI else []
    return [t] if isinstance(t, str) else list(t)
