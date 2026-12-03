# -*- coding: utf-8 -*-
# knowledge.py — RuscaLinux OS Apps 2.00.0 — GPL-3.0-or-later
#
# I ricordi e la biblioteca di un'entità (specifiche, sezione 1.7.10).
# Sono file Markdown in due cartelle per entità:
#
#   ~/.local/share/ruscallisse/memories/<entità>/*.md     un ricordo per file
#   ~/.local/share/ruscallisse/libraries/<entità>/**/*.md schede e testi
#
# (più le stesse cartelle di sistema accanto al programma). Non entrano
# tutti nel prompt: a ogni domanda si cercano i pezzi pertinenti con BM25,
# in Python puro, e solo quelli vanno al modello. Nessun modello in più,
# nessuna rete, niente su disco: l'indice vive in memoria e si rifà quando
# un file cambia.
import math
import os
import re
import threading
import unicodedata

try:
    from . import rusca_markdown as md
except ImportError:
    import rusca_markdown as md

BASE_DIR = os.path.dirname(os.path.realpath(__file__))
KINDS = ("memories", "libraries")

MAX_CHUNK = 1800          # caratteri di un pezzo di biblioteca (circa 450 token)
MAX_MEMORY = 1500         # un ricordo si taglia qui
MEMORY_HITS = 2           # ricordi nel prompt, al massimo
LIBRARY_HITS = 3          # pezzi di biblioteca nel prompt, al massimo
COVER = .5                # un pezzo deve contenere metà delle parole della domanda
STEM = 6                  # le parole si confrontano sulle prime sei lettere
RELATIVE = .6            # e sotto il 60 % del migliore
K1, B = 1.2, 0.75

_META = re.compile(r"^\s*([^\W\d_][\w '’]{1,23}?)\s*:\s*(.+?)\s*$")
_WORD = re.compile(r"\w+")
STOP = set("""
a ad agli al alla alle allo anche ancora avere c che chi ci come con cosa cui da dagli dai dal
dalla dalle degli dei del dell della delle dello di dove e ed era essere fra gli ha hai hanno
ho i il in io la le lei li lo loro lui ma me mi mia mio ne nei nel nella nelle no noi non o per
perche più piu poi quale quali quando quanto quella quelle quello questa queste questo se sei si
sia sono su sua sue sul sulla suo tra tu tua tuo tutto un una uno vi voi
about after all also an and any are as at be been but by can could did do does for from had
has have he her him his how i if in into is it its me my no not of on or our she so than that
the their them then there these they this to us was we were what when where which who why will
with would you your
dimmi parlami sai spiegami cosa cos racconta raccontami funziona funzionano ricordi ricordo ricorda ricordare ricordami
secondo tempo oggi domani ieri sempre molto fare fatto essere stato stata volta adesso ora
think remember tell explain know today tomorrow time
""".split())


def _fold(text):
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def terms(text):
    """Parole che contano, senza accenti, accorciate a STEM lettere:
    «coscienza» e «coscienze», «filosofia» e «filosofo» si incontrano."""
    out = []
    for w in _WORD.findall(_fold(text)):
        if w in STOP or (len(w) < 3 and not w.isdigit()):
            continue
        out.append(w[:STEM])
    return out


def dirs(kind, slug, user_root):
    """Cartelle di un tipo (ricordi o biblioteca) per un'entità: prima
    quella di sistema, poi quella dell'utente."""
    return [os.path.join(BASE_DIR, kind, slug), os.path.join(user_root, kind, slug)]


def _files(folders):
    found = {}
    for top in folders:
        if not os.path.isdir(top):
            continue
        for root, subdirs, names in os.walk(top):
            subdirs.sort()
            for n in sorted(names):
                if n.endswith(".md") and not n.startswith("."):
                    rel = os.path.relpath(os.path.join(root, n), top)
                    found[rel] = os.path.join(root, n)        # l'utente vince sul sistema
    return [found[k] for k in sorted(found)]


def split_header(text, fallback):
    """(titolo, {chiave: valore}, corpo). Il titolo è il primo «# …»;
    subito sotto, righe «chiave: valore» facoltative (quando, temi…)."""
    lines = text.replace("\r\n", "\n").split("\n")
    title, meta, i = fallback, {}, 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and lines[i].startswith("# "):
        title = lines[i][2:].strip() or fallback
        i += 1
    while i < len(lines):
        m = _META.match(lines[i])
        if not m or lines[i].startswith("#"):
            break
        meta[m.group(1).strip().lower()] = m.group(2)
        i += 1
    return title, meta, "\n".join(lines[i:]).strip()


def _blocks(body):
    """Il corpo diviso in blocchi Markdown interi (paragrafi, elenchi,
    tabelle…), con il titolo di secondo o terzo livello a cui appartengono."""
    lines = body.split("\n")
    tokens = md.parser().parse(body)
    out, heading = [], ""
    for i, tok in enumerate(tokens):
        if tok.level != 0 or not tok.map or tok.nesting == -1:
            continue
        text = "\n".join(lines[tok.map[0]:tok.map[1]]).strip()
        if tok.type == "heading_open":
            heading = tokens[i + 1].content.strip() if i + 1 < len(tokens) else ""
            continue
        if text:
            out.append((heading, text))
    return out


def chunks_of(text, fallback, kind):
    """Pezzi di un file: (titolo, testo da cercare con peso doppio, testo).
    Un ricordo è un pezzo solo; un testo della biblioteca si divide per
    sezioni e, se una sezione è lunga, per blocchi interi."""
    title, meta, body = split_header(text, fallback)
    head = " ".join([title] + list(meta.values()))
    if kind == "memories":
        info = "; ".join(f"{k}: {v}" for k, v in meta.items())
        shown = (f"{title} ({info})\n" if info else f"{title}\n") + body[:MAX_MEMORY]
        return [(title, head, shown)]
    out, cur, cur_head = [], [], None

    def close():
        if cur:
            label = title + (f" — {cur_head}" if cur_head else "")
            out.append((label, head + " " + (cur_head or ""), "\n".join(cur)))
    for heading, block in _blocks(body):
        size = sum(len(b) + 1 for b in cur)
        if cur and (heading != cur_head or size + len(block) > MAX_CHUNK):
            close()
            cur = []
        cur_head = heading
        cur.append(block[:MAX_CHUNK])
    close()
    if not out and body:
        out.append((title, head, body[:MAX_CHUNK]))
    if meta:               # la testata (autori, anni, opere) accompagna ogni pezzo
        info = "; ".join(f"{k}: {v}" for k, v in meta.items())
        out = [(t, h, f"{info}\n{x}") for t, h, x in out]
    return out


class Index:
    """BM25 su un insieme di pezzi."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.docs = []
        df = {}
        for _label, head, text in chunks:
            tf = {}
            for w in terms(head) * 2 + terms(text):      # titolo e testata contano il doppio
                tf[w] = tf.get(w, 0) + 1
            self.docs.append((tf, sum(tf.values())))
            for w in tf:
                df[w] = df.get(w, 0) + 1
        n = len(self.docs) or 1
        self.avg = sum(length for _tf, length in self.docs) / n or 1.0
        self.idf = {w: math.log(1 + (n - d + .5) / (d + .5)) for w, d in df.items()}

    def search(self, weights, k):
        """I k pezzi migliori, come (punteggio, etichetta, testo). Un pezzo
        conta solo se contiene almeno metà (per peso) delle parole della
        domanda e, quando la domanda ne ha almeno tre, almeno due. Il
        punteggio BM25 da solo non basta: dipende da quanti file ci sono,
        e con pochi ricordi non supererebbe mai una soglia fissa."""
        asked = {w: q for w, q in weights.items() if q >= .5}
        need = 2 if len(asked) >= 3 else 1
        total = sum(asked.values()) or 1.0
        scored = []
        for (tf, length), (label, _h, text) in zip(self.docs, self.chunks):
            score, hit, covered = 0.0, 0, 0.0
            for w, q in weights.items():
                f = tf.get(w)
                if not f:
                    continue
                if q >= .5:
                    hit += 1
                    covered += q
                score += q * self.idf[w] * f * (K1 + 1) / (f + K1 * (1 - B + B * length / self.avg))
            if hit >= need and covered / total >= COVER:
                scored.append((score, label, text))
        scored.sort(key=lambda x: -x[0])
        # i pezzi molto più deboli del migliore sono rumore
        return [x for x in scored[:k] if x[0] >= scored[0][0] * RELATIVE]


def query_weights(question, previous=""):
    """La domanda pesa 1, le sue parole incerte (fra parentesi quadre) 0,6;
    la risposta precedente dell'entità 0,3, perché «e lui che cosa ne
    pensava?» si capisce solo con quella."""
    weights = {}
    for w in terms(re.sub(r"\[[^\]]*\]", " ", question)):
        weights[w] = 1.0
    for w in terms(" ".join(re.findall(r"\[([^\]]*)\]", question))):
        weights.setdefault(w, .6)
    for w in terms(previous):
        weights.setdefault(w, .3)
    return weights


class Knowledge:
    """Ricordi e biblioteca di un'entità. search() si chiama dal thread
    della conversazione; warm() costruisce l'indice prima, in un altro
    thread, così la prima domanda non aspetta."""

    def __init__(self, slug, user_root):
        self.slug = slug
        self.user_root = user_root
        self._lock = threading.Lock()
        self._sig = {}
        self._index = {}

    def _signature(self, kind):
        sig = []
        for path in _files(dirs(kind, self.slug, self.user_root)):
            try:
                st = os.stat(path)
                sig.append((path, st.st_mtime_ns, st.st_size))
            except OSError:
                continue
        return tuple(sig)

    def _get(self, kind):
        sig = self._signature(kind)
        if sig != self._sig.get(kind):
            chunks = []
            for path, _m, _s in sig:
                try:
                    with open(path, encoding="utf-8") as f:
                        text = f.read()
                except (OSError, UnicodeDecodeError):
                    continue
                name = os.path.splitext(os.path.basename(path))[0]
                chunks += chunks_of(text, name, kind)
            self._index[kind] = Index(chunks)
            self._sig[kind] = sig
        return self._index[kind]

    def warm(self):
        with self._lock:
            for kind in KINDS:
                self._get(kind)

    def has_any(self):
        return any(self._signature(kind) for kind in KINDS)

    def search(self, question, previous=""):
        """(ricordi, passi della biblioteca): liste di (etichetta, testo)."""
        weights = query_weights(question, previous)
        if not weights:
            return [], []
        with self._lock:
            mem = self._get("memories").search(weights, MEMORY_HITS)
            lib = self._get("libraries").search(weights, LIBRARY_HITS)
        return ([(label, text) for _s, label, text in mem],
                [(label, text) for _s, label, text in lib])
