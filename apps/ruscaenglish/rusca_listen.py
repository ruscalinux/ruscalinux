# -*- coding: utf-8 -*-
# rusca_listen.py — RuscaLinux OS Apps 2.00.0 — GPL-3.0-or-later
#
# L'ascolto intensivo di RuscaEnglish, senza interfaccia e senza motori:
#   * dalle righe di Whisper alle frasi da ascoltare una per volta
#     (sentences());
#   * il confronto fra la frase vera e quello che l'utente ha scritto
#     (compare()), parola per parola, con le forme ridotte e le
#     contrazioni dell'inglese parlato contate come la forma piena;
#   * il lavoro salvato per ogni file (trascrizione, frase a cui si era
#     arrivati, risultati), in ~/.local/share/ruscaenglish/ascolto/;
#   * i sottotitoli già pronti (SRT e WebVTT) al posto della trascrizione,
#     se ci sono e sono in inglese (subtitle_files(), parse_subtitles());
#   * le parole da ripassare, con lo spezzone audio della frase vera
#     (ruscaenglish/ripasso.json e ripasso/*.ogg).
#
# Nessun modulo di rete e nessun motore: lo usano la finestra e i test.
import difflib
import hashlib
import json
import os
import re
import tempfile
import time
import uuid

# ── frasi ───────────────────────────────────────────────────────────────────
MAX_MS = 12000          # una frase da ascoltare non dura più di così...
MAX_CHARS = 220         # ...né è più lunga di così
MIN_MS = 1200           # un pezzo più corto si unisce al successivo
JOIN_GAP_MS = 1000      # se la pausa fra i due è breve
PAD_BEFORE_MS = 200     # Whisper taglia stretto: un po' d'aria prima...
PAD_AFTER_MS = 350      # ...e dopo, perché l'ultima parola non sia mozzata
SPEEDS = (0.75, 0.9, 1.0)

_ENDS = (".", "?", "!", "…", ".\"", "?\"", "!\"", ".”", "?”", "!”")
# Abbreviazioni dopo le quali il punto non chiude la frase.
_ABBREV = {"mr", "mrs", "ms", "dr", "prof", "st", "vs", "etc", "e.g", "i.e", "u.s", "u.k",
           "jr", "sr", "no", "fig", "approx", "dept", "inc", "ltd", "co", "mt"}
_SPLIT = re.compile(r"(?:(?<=[.!?…])|(?<=[.!?…][\"”']))\s+(?=[\"“'(]?[A-Z0-9])")


def _split_text(text):
    """Una riga di Whisper divisa in frasi (senza spezzare dopo Mr., e.g. ...)."""
    pieces, start = [], 0
    for m in _SPLIT.finditer(text):
        before = text[start:m.start()]
        last = before.split()[-1].rstrip(".\"”'").lower() if before.split() else ""
        if last in _ABBREV or re.fullmatch(r"[a-z]", last):
            continue
        pieces.append(before.strip())
        start = m.end()
    tail = text[start:].strip()
    if tail:
        pieces.append(tail)
    return [p for p in pieces if p]


def _ends(text):
    return text.rstrip().endswith(_ENDS)


def _split_long(piece):
    """Un pezzo troppo lungo da ascoltare tutto insieme si divide: alla
    virgola più vicina al centro, o altrimenti fra due parole; i tempi in
    proporzione alle lettere."""
    text, start, end = piece["text"], piece["start"], piece["end"]
    if end - start <= MAX_MS and len(text) <= MAX_CHARS:
        return [piece]
    words = text.split()
    if len(words) < 2:
        return [piece]
    mid = len(text) / 2
    cuts = [m.end() for m in re.finditer(r"[,;:]\s", text)]
    if not cuts:
        cuts = [m.start() for m in re.finditer(r"\s", text)]
    cut = min(cuts, key=lambda c: abs(c - mid))
    left, right = text[:cut].strip(), text[cut:].strip()
    if not left or not right:
        return [piece]
    t = start + round((end - start) * len(left) / (len(left) + len(right)))
    return (_split_long({"start": start, "end": t, "text": left}) +
            _split_long({"start": t, "end": end, "text": right}))


def sentences(segments):
    """Dalle righe di Whisper (start, end, text; tempi in ms) alle frasi da
    ascoltare: una riga con più frasi si divide, con i tempi in proporzione
    alle lettere; i pezzi senza fine di frase si uniscono al successivo,
    finché la frase resta entro MAX_MS e MAX_CHARS; un pezzo molto breve si
    unisce al successivo se la pausa è breve. Restituisce [{start, end, text}]."""
    pieces = []
    for seg in segments:
        start, end, text = int(seg[0]), int(seg[1]), " ".join(str(seg[2]).split())
        if not text:
            continue
        end = max(end, start)
        parts = _split_text(text)
        total = sum(len(p) for p in parts) or 1
        t = start
        for i, p in enumerate(parts):
            e = end if i == len(parts) - 1 else t + round((end - start) * len(p) / total)
            pieces.append({"start": t, "end": e, "text": p})
            t = e
    pieces = [q for p in pieces for q in _split_long(p)]
    out = []
    for p in pieces:
        if out:
            cur = out[-1]
            joined = len(cur["text"]) + 1 + len(p["text"])
            gap = p["start"] - cur["end"]
            short = cur["end"] - cur["start"] < MIN_MS and gap <= JOIN_GAP_MS
            open_ = not _ends(cur["text"]) and gap <= JOIN_GAP_MS
            if (short or open_) and p["end"] - cur["start"] <= MAX_MS and joined <= MAX_CHARS:
                cur["text"] = cur["text"] + " " + p["text"]
                cur["end"] = p["end"]
                continue
        out.append(dict(p))
    return out


def play_window(sentence, duration_ms=None):
    """Da dove a dove suonare una frase: con un po' d'aria prima e dopo."""
    start = max(0, sentence["start"] - PAD_BEFORE_MS)
    end = sentence["end"] + PAD_AFTER_MS
    if duration_ms:
        end = min(end, duration_ms)
    return start, max(end, start + 1)


# ── confronto del dettato ───────────────────────────────────────────────────
OK, CLOSE, MISSED = "ok", "close", "missed"

_PRONOUNS_BE = ("he", "she", "it", "that", "what", "there", "here", "who", "where", "how")
CONTRACTIONS = {
    "i'm": "i am", "you're": "you are", "we're": "we are", "they're": "they are",
    "let's": "let us", "can't": "can not", "cannot": "can not", "won't": "will not",
    "shan't": "shall not", "ain't": "is not", "y'all": "you all",
    "gonna": "going to", "wanna": "want to", "gotta": "got to", "hafta": "have to",
    "kinda": "kind of", "sorta": "sort of", "lotta": "lot of", "outta": "out of",
    "lemme": "let me", "gimme": "give me", "dunno": "do not know", "ya": "you",
    "'cause": "because", "cos": "because", "cuz": "because", "'em": "them",
    "okay": "ok", "o.k.": "ok", "alright": "all right",
}
CONTRACTIONS.update({f"{p}'s": f"{p} is" for p in _PRONOUNS_BE})
for _p in ("i", "you", "we", "they", "who", "could", "should", "would", "might", "must"):
    CONTRACTIONS[f"{_p}'ve"] = f"{_p} have"
for _p in ("i", "you", "he", "she", "it", "we", "they", "that", "there", "who"):
    CONTRACTIONS[f"{_p}'ll"] = f"{_p} will"
    CONTRACTIONS[f"{_p}'d"] = f"{_p} would"
for _v in ("do", "does", "did", "is", "are", "was", "were", "have", "has", "had",
           "would", "could", "should", "must", "need", "might"):
    CONTRACTIONS[f"{_v}n't"] = f"{_v} not"

# Chi scrive in fretta salta l'apostrofo («dont», «im»): valgono lo stesso,
# tranne quando senza apostrofo sono un'altra parola («were», «well», «its»).
_WORDS_WITHOUT_APOSTROPHE = {"were", "well", "its", "hell", "shell", "ill", "id", "wed",
                             "shed", "lets", "cause", "em"}
for _k, _v in list(CONTRACTIONS.items()):
    _bare = _k.replace("'", "")
    if "'" in _k and _bare not in _WORDS_WITHOUT_APOSTROPHE and _bare not in CONTRACTIONS:
        CONTRACTIONS[_bare] = _v

_UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
          "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty", 70: "seventy",
         80: "eighty", 90: "ninety"}


def _number_words(n):
    """0–99 in lettere: Whisper scrive «3», chi ascolta scrive spesso «three»."""
    if n < 20:
        return _UNITS[n]
    tens, unit = divmod(n, 10)
    return _TENS[tens * 10] + ("" if unit == 0 else " " + _UNITS[unit])


def _tokens(word):
    """Le parole confrontabili di una parola scritta: minuscole, senza
    punteggiatura, contrazioni e forme ridotte sciolte, numeri in lettere."""
    w = word.lower().replace("’", "'").replace("‘", "'")
    w = re.sub(r"^[^\w']+|[^\w']+$", "", w)          # punteggiatura ai bordi
    w = w.strip("'") if w not in ("'cause", "'em") else w
    if not w:
        return []
    if w in CONTRACTIONS:
        return CONTRACTIONS[w].split()
    if w.isdigit() and len(w) <= 2:
        return _number_words(int(w)).split()
    parts = re.split(r"[-–—/]+", w)
    out = []
    for p in parts:
        p = re.sub(r"[^\w']", "", p)
        if not p:
            continue
        if p != w and p in CONTRACTIONS:
            out += CONTRACTIONS[p].split()
        elif p.isdigit() and len(p) <= 2:
            out += _number_words(int(p)).split()
        else:
            out.append(p)
    return out


# Parole che all'orecchio sono uguali: nel dettato valgono «quasi giuste»
# (sentite bene, scritte in un altro modo).
HOMOPHONES = [{"there", "their"}, {"to", "too", "two"}, {"no", "know"}, {"right", "write"},
              {"here", "hear"}, {"by", "buy", "bye"}, {"for", "four"}, {"one", "won"},
              {"whose", "who's"}, {"weather", "whether"}, {"new", "knew"}, {"see", "sea"},
              {"wait", "weight"}, {"week", "weak"}, {"hour", "our"}, {"sun", "son"},
              {"meet", "meat"}, {"peace", "piece"}, {"wear", "where"}, {"would", "wood"}]
_SAME_SOUND = {w: i for i, group in enumerate(HOMOPHONES) for w in group}
# «its» per «it's», «were» per «we're»...: una parola sola per due.
_ONE_FOR_TWO = {}
for _k, _v in CONTRACTIONS.items():
    _bare = _k.replace("'", "")
    if "'" in _k and _bare in _WORDS_WITHOUT_APOSTROPHE and len(_v.split()) == 2:
        _ONE_FOR_TWO.setdefault(tuple(_v.split()), set()).add(_bare)


def _same_sound(a, b):
    return a in _SAME_SOUND and _SAME_SOUND.get(a) == _SAME_SOUND.get(b)


def _close(a, b):
    """Quasi giusta: un errore di battitura in una parola non corta."""
    if len(a) < 4 or len(b) < 3:
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def compare(expected, typed):
    """Confronta la frase vera con quello che l'utente ha scritto.

    Restituisce {"words": [(parola, stato)], "ok", "close", "total", "score",
    "extra"}: una voce per ogni parola della frase vera, nell'ordine, con la
    sua punteggiatura; stato OK (sentita), CLOSE (quasi: un errore di
    battitura o solo una parte), MISSED (persa). Le parole che hanno solo
    punteggiatura non contano. "extra" sono le parole scritte che nella frase
    non ci sono. Il punteggio va da 0 a 1 (le quasi giuste valgono metà)."""
    words = expected.split()
    exp, owner = [], []
    for i, w in enumerate(words):
        for t in _tokens(w):
            exp.append(t)
            owner.append(i)
    got = [t for w in typed.split() for t in _tokens(w)]
    state = [MISSED] * len(exp)
    used = [False] * len(got)
    sm = difflib.SequenceMatcher(None, exp, got, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                state[i1 + k] = OK
                used[j1 + k] = True
        elif tag == "replace":
            i, j = i1, j1
            while i < i2 and j < j2:
                if i + 1 < i2 and got[j] in _ONE_FOR_TWO.get((exp[i], exp[i + 1]), ()):
                    state[i] = state[i + 1] = CLOSE
                    used[j] = True
                    i, j = i + 2, j + 1
                    continue
                if _same_sound(exp[i], got[j]) or _close(exp[i], got[j]):
                    state[i] = CLOSE
                    used[j] = True
                i, j = i + 1, j + 1
    result, ok, close, total = [], 0, 0, 0
    for i, w in enumerate(words):
        mine = [state[k] for k in range(len(exp)) if owner[k] == i]
        if not mine:
            result.append((w, None))
            continue
        total += 1
        if all(s == OK for s in mine):
            st = OK
            ok += 1
        elif all(s == MISSED for s in mine):
            st = MISSED
        else:
            st = CLOSE
            close += 1
        result.append((w, st))
    score = (ok + close * 0.5) / (total + used.count(False)) if total else 0.0
    return {"words": result, "ok": ok, "close": close, "total": total,
            "score": round(score, 3), "extra": used.count(False)}


# ── lavoro salvato ──────────────────────────────────────────────────────────
def data_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"),
                                                           ".local", "share")
    return os.path.join(base, "ruscaenglish", "ascolto")


def media_key(path):
    """Un file si riconosce da percorso, dimensione e data di modifica:
    se cambia, il lavoro ricomincia."""
    st = os.stat(path)
    raw = f"{os.path.realpath(path)}\0{st.st_size}\0{st.st_mtime_ns}"
    return hashlib.sha256(raw.encode("utf-8", "surrogateescape")).hexdigest()[:32]


def model_key(model):
    """La trascrizione dipende dal modello Whisper: nome e dimensione."""
    try:
        size = os.path.getsize(model)
    except OSError:
        size = 0
    return f"{os.path.basename(model)}|{size}"


def _path(key, base=None):
    return os.path.join(base or data_dir(), f"{key}.json")


def new_project(media):
    return {"version": 1, "media": os.path.realpath(media),
            "title": os.path.basename(media), "key": media_key(media),
            "transcripts": {}, "model": "", "pos": 0, "results": {},
            # guesses: le parole trovate per frase e modalità (guess_key());
            # history: risultati e posizione di ogni trascrizione messa da
            # parte, per ritrovarli se torna (set_transcript()).
            "guesses": {}, "history": {}, "updated": 0}


def load_project(media, base=None):
    """Il lavoro salvato per questo file, o uno nuovo."""
    key = media_key(media)
    try:
        with open(_path(key, base), encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and data.get("key") == key:
            fresh = new_project(media)
            fresh.update({k: v for k, v in data.items() if k in fresh})
            return fresh
    except (OSError, ValueError):
        pass
    return new_project(media)


def save_project(project, base=None):
    """Scrittura atomica, cartella 0700 e file 0600: la trascrizione e
    quello che l'utente scrive restano solo suoi."""
    base = base or data_dir()
    os.makedirs(base, mode=0o700, exist_ok=True)
    os.chmod(base, 0o700)
    project["updated"] = int(time.time())
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=base)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(project, f, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, _path(project["key"], base))
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def forget_project(project, base=None):
    try:
        os.unlink(_path(project["key"], base))
    except OSError:
        pass


def transcript_id(rows):
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def set_transcript(project, model, segments, key=None):
    """Salva le righe (di Whisper o dei sottotitoli) e le rende quelle in
    uso. key: la chiave da usare al posto di quella del modello (per i
    sottotitoli, subtitle_key())."""
    key = key or model_key(model)
    rows = [[int(s[0]), int(s[1]), str(s[2])] for s in segments]
    previous = transcript(project)
    if rows != previous:
        history = project.setdefault("history", {})
        if previous is not None:
            history[transcript_id(previous)] = [project["results"], project["pos"]]
        project["results"], project["pos"] = history.pop(transcript_id(rows), [{}, 0])
    project["transcripts"][key] = rows
    project["model"] = key


def transcript(project, model=None):
    """Le righe di Whisper salvate: per quel modello, o le ultime fatte."""
    key = model_key(model) if model else project.get("model", "")
    return project["transcripts"].get(key)


def record(project, index, score=None, shown=None):
    """Il risultato di una frase: il miglior punteggio del dettato e se il
    testo è stato mostrato."""
    r = project["results"].setdefault(str(index), {"best": 0.0, "shown": False})
    if score is not None:
        r["best"] = max(r.get("best", 0.0), float(score))
    if shown:
        r["shown"] = True
    return r


def record_spoken(project, index, score):
    """Il miglior punteggio della frase ripetuta a voce."""
    r = project["results"].setdefault(str(index), {"best": 0.0, "shown": False})
    r["spoken"] = max(r.get("spoken", 0.0), float(score))
    return r


def done_count(project):
    """Le frasi già lavorate: dettate, ripetute a voce o lette."""
    return sum(1 for r in project["results"].values()
               if r.get("shown") or r.get("best", 0) > 0 or r.get("spoken", 0) > 0)


def recent(limit=6, base=None):
    """I lavori recenti il cui file c'è ancora (ed è lo stesso)."""
    base = base or data_dir()
    found = []
    try:
        names = os.listdir(base)
    except OSError:
        return []
    for name in names:
        if not name.endswith(".json") or name.startswith("."):
            continue
        try:
            with open(os.path.join(base, name), encoding="utf-8") as f:
                data = json.load(f)
            media = data["media"]
            if not os.path.isfile(media) or media_key(media) != data.get("key"):
                continue
            found.append(data)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    found.sort(key=lambda d: d.get("updated", 0), reverse=True)
    return found[:limit]


# ── sottotitoli già pronti ──────────────────────────────────────────────────
SUBTITLE_EXT = (".srt", ".vtt")
# Le lingue dei sottotitoli nel nome del file: film.en.srt, film.eng.srt...
_EN_TAGS = ("en", "eng", "english", "en-us", "en-gb", "en_us", "en_gb")
_TIME = r"(?:(\d+):)?(\d{1,2}):(\d{2})[,.](\d{1,3})"
_CUE_TIME = re.compile(_TIME + r"\s*-->\s*" + _TIME)
# Righe che non sono parlato: [Music], (laughs), ♪ ... ♪
_NOT_SPEECH = re.compile(r"^\s*(?:\[[^\]]*\]|\([^)]*\)|♪[^♪]*♪?|[♪♫#\s]+)\s*$")


def _ms(h, m, s, frac):
    return ((int(h or 0) * 60 + int(m)) * 60 + int(s)) * 1000 + int((frac + "00")[:3])


def clean_cue(text):
    """Il testo di un sottotitolo: senza etichette (<i>, {\\an8}, <00:01.000>),
    senza righe che non sono parlato, senza il trattino di chi parla, su una
    riga sola."""
    text = re.sub(r"<[^>]*>|\{[^}]*\}", "", text)
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line or _NOT_SPEECH.match(line):
            continue
        line = re.sub(r"^[-–—]\s*", "", line)                 # - Who are you?
        line = re.sub(r"\[[^\]]*\]|\([A-Z ]+\)", "", line).strip()   # [laughs] in riga
        line = re.sub(r"^[A-Z][A-Z .'-]{1,20}:\s+", "", line)   # JOHN: Hello
        if line:
            lines.append(line)
    return " ".join(" ".join(lines).split())


def parse_subtitles(text):
    """SRT o WebVTT → righe (inizio, fine, testo), tempi in ms, in ordine.
    Accetta BOM, a capo di Windows, numeri dei blocchi o no, impostazioni
    dei blocchi WebVTT (align:start...), ore facoltative."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    out = []
    for block in re.split(r"\n\s*\n", text):
        lines = block.strip("\n").split("\n")
        for i, line in enumerate(lines):
            m = _CUE_TIME.search(line)
            if not m:
                continue
            start, end = _ms(*m.group(1, 2, 3, 4)), _ms(*m.group(5, 6, 7, 8))
            cue = clean_cue("\n".join(lines[i + 1:]))
            if cue and end > start:
                out.append((start, end, cue))
            break
    out.sort(key=lambda c: c[0])
    # Sottotitoli «a rullo» (YouTube): lo stesso testo ripetuto nella riga dopo.
    merged = []
    for c in out:
        if merged and c[2] == merged[-1][2]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], c[1]), c[2])
        else:
            merged.append(c)
    return merged


_COMMON_EN = set("""the a an and of to in is are was were it you i he she we they that this
what for on with be have has not do does don't can will would just so but at as or your my
there know like yeah okay right about if all get one think go out up""".split())


def looks_english(segments, minimum=0.12):
    """I sottotitoli sono in inglese? Almeno minimum delle parole sono fra
    le più comuni dell'inglese (in un testo inglese sono più di un quarto)."""
    words = [w.lower().strip(".,!?;:\"'()") for _a, _b, t in segments for w in t.split()]
    words = [w for w in words if w]
    if len(words) < 5:
        return False
    return sum(1 for w in words if w in _COMMON_EN) / len(words) >= minimum


def subtitle_files(media):
    """I file di sottotitoli accanto al video, dal più probabile: prima con
    la lingua inglese nel nome (talk.en.srt), poi senza lingua (talk.srt).
    I file con un'altra lingua nel nome (talk.it.srt) non si guardano."""
    folder = os.path.dirname(os.path.abspath(media))
    stem = os.path.splitext(os.path.basename(media))[0]
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    tagged, plain = [], []
    for name in sorted(names):
        base, ext = os.path.splitext(name)
        if ext.lower() not in SUBTITLE_EXT or not base.startswith(stem):
            continue
        rest = base[len(stem):]
        path = os.path.join(folder, name)
        if rest == "":
            plain.append(path)
        elif rest[0] in "._-" and rest[1:].lower() in _EN_TAGS:
            tagged.append(path)
    return tagged + plain


def subtitle_key(name):
    """La chiave della trascrizione presa da sottotitoli (non da Whisper)."""
    return f"subs|{name}"


def is_subtitle_key(key):
    return str(key).startswith("subs|")


# ── parole da ripassare ─────────────────────────────────────────────────────
def review_dir():
    return os.path.join(os.path.dirname(data_dir()), "ripasso")


def review_file():
    return os.path.join(os.path.dirname(data_dir()), "ripasso.json")


def load_review(path=None):
    """Le schede del ripasso, dalla più recente."""
    try:
        with open(path or review_file(), encoding="utf-8") as f:
            data = json.load(f)
        cards = [c for c in data.get("cards", []) if isinstance(c, dict) and c.get("id")]
    except (OSError, ValueError, AttributeError):
        cards = []
    cards.sort(key=lambda c: c.get("added", 0), reverse=True)
    return cards


def save_review(cards, path=None):
    path = path or review_file()
    base = os.path.dirname(path)
    os.makedirs(base, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=base)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "cards": cards}, f, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def new_card(word, sentence, media, start, end):
    """Una scheda: la parola (o None per la frase intera), la frase, da dove
    viene. Lo spezzone audio si aggiunge dopo (clip)."""
    return {"id": uuid.uuid4().hex[:16], "word": word, "sentence": sentence,
            "media": os.path.basename(media), "start": int(start), "end": int(end),
            "clip": "", "added": int(time.time())}


def card_word(word):
    """La parola da salvare, senza la punteggiatura intorno."""
    return word.strip(".,!?;:\"'“”‘’()[]—–-…")


def has_card(cards, word, sentence):
    return any(c.get("word") == word and c.get("sentence") == sentence for c in cards)


def remove_card(cards, card_id, clips=None):
    """Toglie la scheda e il suo spezzone audio."""
    keep = []
    for c in cards:
        if c.get("id") == card_id:
            clip = c.get("clip")
            if clip:
                try:
                    os.unlink(os.path.join(clips or review_dir(), clip))
                except OSError:
                    pass
        else:
            keep.append(c)
    return keep


class WordGuess:
    """Una casella per parola scritta. Le contrazioni si confrontano per intero."""

    def __init__(self, text, saved=None):
        self.words = text.split()
        self.parts = {i: tokens for i, w in enumerate(self.words) if (tokens := _tokens(w))}
        saved = saved if isinstance(saved, dict) else {}
        for key in ("found", "hints", "given"):
            values = saved.get(key, [])
            valid = {i for i in values if type(i) is int and i in self.parts} \
                if isinstance(values, list) else set()
            setattr(self, key, valid)
        self.given &= self.found
        self.hints -= self.given

    @property
    def remaining(self):
        return [i for i in self.parts if i not in self.found]

    def guess(self, answer, ordered=False):
        want = [t for w in answer.split() for t in _tokens(w)]
        if not want or not self.remaining:
            return False
        # Un gruppo deve essere contiguo. Una ripetizione sblocca una sola
        # occorrenza. Un gruppo può comprendere parole già indovinate.
        indices = list(self.parts)
        first = self.remaining[0]
        for offset in range(len(indices)):
            tokens, matched = [], []
            for i in indices[offset:]:
                matched.append(i)
                tokens.extend(self.parts[i])
                if tokens != want[:len(tokens)]:
                    break
                if tokens == want:
                    if (not ordered or first in matched) and any(j not in self.found for j in matched):
                        self.found.update(matched)
                        return True
                    break
        return False

    def help_next(self, reveal=False):
        if self.remaining:
            i = self.remaining[0]
            if reveal:
                self.found.add(i)
                self.given.add(i)
                self.hints.discard(i)
            else:
                self.hints.add(i)

    def display(self):
        for i, word in enumerate(self.words):
            if i not in self.parts:
                yield word, None
            elif i in self.found:
                yield word, "assisted" if i in self.given or i in self.hints else OK
            else:
                clean = word.strip(".,;:!?\"“”()")
                size = max(1, min(len(clean), 12))
                yield (clean[:1] + "‒" * (size - 1) if i in self.hints else "‒" * size), "hidden"

    def snapshot(self):
        return {key: sorted(getattr(self, key)) for key in ("found", "given", "hints")}


def guess_key(sentence, mode):
    data = [sentence["start"], sentence["end"], sentence["text"], mode]
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()
