# -*- coding: utf-8 -*-
# stanza_world.py — RuscaEnglish 2.00.0 — GPL-3.0-or-later
#
# «La stanza»: il mondo della serie. Una casa di campagna isolata (il
# computer, che non è collegato a niente); in una stanza dove è vissuto
# qualcuno che non si conosce c'è un universo neuronale (i modelli sul
# disco); ogni notte vi si manifestano tre personaggi che un tempo furono
# persone e ora vivono nel mondo linguistico. Il padrone di casa è chi usa
# il computer.
#
# Questo modulo non usa GTK: legge i personaggi, la trama delle notti e le
# espressioni (cartella stanza/), e tiene lo stato di chi studia in
# ~/.local/share/ruscaenglish/stanza/stato.json (0600): nome, notte,
# espressioni capite (i neuroni accesi), biglietti, ricordi dei personaggi,
# tappe fatte. Niente rete.
import json
import os
import random
import re
import tempfile
import time

BASE_DIR = os.path.dirname(os.path.realpath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "stanza")
STEPS = ("scene", "meaning", "note", "voice")
EXPRESSIONS_PER_NIGHT = 3
MEMORIES_PER_CHARACTER = 12
STATE_VERSION = 1


def _load(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def characters():
    """I tre personaggi, con la loro scheda (persona) letta dal file .md."""
    out = []
    for c in _load("personaggi.json")["characters"]:
        c = dict(c)
        try:
            with open(os.path.join(DATA_DIR, c["file"]), encoding="utf-8") as f:
                c["persona"] = f.read().strip()
        except OSError:
            c["persona"] = ""
        out.append(c)
    return out


def suggestions():
    """Che cosa conviene scaricare (le voci e i modelli non sono nella ISO):
    {"voices": [(nome del personaggio, voce)], "vosk": [modelli]}."""
    data = _load("personaggi.json")
    return {"voices": [(c["name"], c["suggested_voice"]) for c in data["characters"]
                       if c.get("suggested_voice")],
            "vosk": list(data.get("suggested_vosk", []))}


def character(chars, cid):
    for c in chars:
        if c["id"] == cid:
            return c
    return chars[0]


def expressions():
    return _load("espressioni.json")["expressions"]


def night_plan(n):
    """La trama della notte n (da 1): quella scritta, o una notte libera."""
    data = _load("notti.json")
    for night in data["nights"]:
        if night["n"] == n:
            return dict(night, free=False)
    free = dict(data["free"], n=n, free=True)
    if not free.get("lead"):
        free["lead"] = ("organizer", "programmer", "professor")[n % 3]
    return free


def localized(field, lang):
    """Un campo {"en", "it"}: l'italiano per l'italiano, l'inglese per le
    altre lingue dell'interfaccia."""
    if isinstance(field, dict):
        return field.get("it" if lang.startswith("it") else "en") or field.get("en", "")
    return field or ""


# ── stato di chi studia ─────────────────────────────────────────────────────
def state_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"),
                                                           ".local", "share")
    return os.path.join(base, "ruscaenglish", "stanza")


def state_file():
    return os.path.join(state_dir(), "stato.json")


def new_state():
    return {"version": STATE_VERSION, "name": "", "address": "", "night": 1,
            "learned": {}, "notes": [], "memories": {}, "nights": {}, "started": 0}


def load_state(path=None):
    state = new_state()
    try:
        with open(path or state_file(), encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k, v in data.items():
                if k in state and isinstance(v, type(state[k])):
                    state[k] = v
    except (OSError, ValueError):
        pass
    state["night"] = max(1, int(state["night"]))
    return state


def save_state(state, path=None):
    path = path or state_file()
    folder = os.path.dirname(path)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def tonight(state):
    """Il lavoro della notte in corso: tappe fatte, copione, espressioni,
    domanda, biglietto. Si crea la prima volta."""
    key = str(state["night"])
    night = state["nights"].get(key)
    if not isinstance(night, dict):
        night = state["nights"][key] = {"done": [], "script": [], "expressions": [],
                                       "question": "", "note": "", "audio": ""}
    return night


def mark_done(state, step):
    night = tonight(state)
    if step in STEPS and step not in night["done"]:
        night["done"].append(step)


def night_complete(state, require_voice=True):
    return all(s in tonight(state)["done"] for s in STEPS if require_voice or s != "voice")


def next_night(state):
    """La notte finisce: si passa alla successiva (la vecchia resta,
    senza audio)."""
    state["night"] += 1
    tonight(state)


def pick_expressions(state, exprs, n=EXPRESSIONS_PER_NIGHT, rng=None):
    """Le espressioni nuove della notte: prima quelle mai capite, nell'ordine
    dell'elenco (le più comuni per prime), poi a caso fra le capite."""
    night = tonight(state)
    if night["expressions"]:
        return [e for e in exprs if e["id"] in night["expressions"]]
    fresh = [e for e in exprs if e["id"] not in state["learned"]]
    chosen = fresh[:n]
    if len(chosen) < n:
        rest = [e for e in exprs if e not in chosen]
        (rng or random).shuffle(rest)
        chosen += rest[:n - len(chosen)]
    night["expressions"] = [e["id"] for e in chosen]
    return chosen


def learn(state, expr_id):
    """Un'espressione capita accende un neurone."""
    state["learned"].setdefault(expr_id, int(time.time()))


def neurons(state, review_cards=()):
    """Quanti neuroni sono accesi: espressioni capite e parole del ripasso."""
    return len(state["learned"]) + len(review_cards)


def remember(state, cid, fact):
    """Un fatto che il personaggio ricorderà nelle notti dopo (gli ultimi)."""
    fact = " ".join(str(fact).split())[:240]
    if not fact:
        return
    facts = state["memories"].setdefault(cid, [])
    facts.append(fact)
    del facts[:-MEMORIES_PER_CHARACTER]


def add_note(state, cid, text, reply="", corrections=()):
    state["notes"].append({"night": state["night"], "character": cid, "text": text,
                           "reply": reply, "corrections": list(corrections),
                           "time": int(time.time())})


# ── la stanza si accende ────────────────────────────────────────────────────
# Le cose che servono, nell'ordine in cui la storia le chiede. Ciascuna è
# (chiave, presente): l'interfaccia mostra le mancanti come la prima scena.
def requirements(vosk_ok, llm_ok, piper_ok):
    return [("need_llm", llm_ok), ("need_piper", piper_ok), ("need_vosk", vosk_ok)]


def lit(reqs):
    return all(ok for _k, ok in reqs)


# ── parole note (per la copertura del copione) ─────────────────────────────
_WORD = re.compile(r"[A-Za-z][A-Za-z']*")


def words(text):
    return [w.lower().strip("'") for w in _WORD.findall(text)]


def local_scene(plan, exprs):
    """Una scena breve e un giro di esempi dalle espressioni del quiz."""
    scenes = _load("scene.json")
    lines = list(scenes.get(str(plan["n"]), scenes["free"]))
    question = lines.pop()[1]
    lead = plan["lead"]
    lines.append([lead, "Before you answer, let's practise a few everyday expressions."])
    for speaker, expr in zip(("organizer", "programmer", "professor"), exprs):
        lines.append([speaker, expr["examples"][0]])
    lines.append([lead, question])
    return lines


def voice_enabled(reqs):
    available = dict(reqs)
    return available["need_llm"] and available["need_vosk"]
