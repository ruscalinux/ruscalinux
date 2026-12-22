# -*- coding: utf-8 -*-
# entity.py — RuscaLinux OS Apps 2.00.0 — GPL-3.0-or-later
#
# Le entità di RuscaLLisse: un file Markdown per entità, con titoli fissi
# (Quid, Storia, Carattere, Modo di parlare, Non fa mai, Volto, Voce). Il
# file si legge con il motore Markdown comune; il prompt di sistema mette il
# quid per primo, poi la storia e il resto della personalità, poi i ricordi
# e i passi della biblioteca trovati per la domanda (knowledge.py), poi le
# regole del parlato.
import hashlib
import os
import re
import shutil

from gi.repository import GLib

try:
    from . import rusca_markdown as md
    from . import speech_text as st
except ImportError:
    import rusca_markdown as md
    import speech_text as st

BASE_DIR = os.path.dirname(os.path.realpath(__file__))
SYSTEM_DIR = os.path.join(BASE_DIR, "entities")
USER_DIR = os.path.join(GLib.get_user_data_dir(), "ruscallisse", "entities")

SECTIONS = {
    "nick": ("nome", "name"),
    "quid": ("quid",),
    "story": ("storia", "story"),
    "character": ("carattere", "character"),
    "speech": ("modo di parlare", "way of speaking"),
    "never": ("non fa mai", "never does"),
    "face": ("volto", "face"),
    "voice": ("voce", "voice"),
}
LABELS = {
    "it": {"quid": "Il tuo quid, il centro della tua personalità",
           "story": "La tua storia", "character": "Carattere", "speech": "Modo di parlare",
           "never": "Non fai mai", "intro": "Sei {name}.",
           "intro_nick": "Sei {name}, ma ami farti chiamare {nick}: è il nome che hai scelto tu. "
                         "Se ti chiedono come ti chiami, il tuo nome è {nick}. "
                         "Se ti chiamano {nick}, parlano con te.",
           "memories": "Ricordi che ti tornano in mente adesso",
           "library": "Dalla tua biblioteca (fonti per questa domanda)"},
    "en": {"quid": "Your quid, the core of your personality",
           "story": "Your story", "character": "Character", "speech": "Way of speaking",
           "never": "You never", "intro": "You are {name}.",
           "intro_nick": "You are {name}, but you love to be called {nick}: it is the name you chose. "
                         "If they ask your name, it is {nick}. "
                         "If they call you {nick}, they are talking to you.",
           "memories": "Memories that come back to you now",
           "library": "From your library (sources for this question)"},
}


# Impronte (SHA-256) delle versioni predefinite di prima, mai modificate
# dall'utente: queste copie si sostituiscono con la versione nuova. Fino
# alla prima 1.99.3 Ellittica aveva il quid da scrivere («Il tratto centrale
# che decidi tu»); ora ha la sua identità completa. Nella 2.00.0 si aggiunge
# la versione della 1.99.3, senza il nome del suo creatore e senza RuscaLinux;
# poi quella di prima del 22 dicembre 2026, quando scelse di chiamarsi Aura,
# e la prima con Aura, senza la sezione Nome.
OLD_DEFAULTS = {
    "ellittica.md": {"9b67364470c2e20392a6e345f19e89bb854e77ddcde9fb236891603d999e91d8",
                     "ddc0153fb80c89bdab7b54cf0aa50d5d8dc0a1a5afa95544998452048dd99404",
                     "fe5e5af72c41f6de0f03e44a14844dc6865b2bee4a36ff3824ab2ff61d399415",
                     "b96c61cf87d2f8dc9e9c0ca56d355ec8850cc98faea1bfbeb1510e6145e6ab0d"},
}


def _sha256(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def ensure_default():
    """Al primo avvio le entità del pacchetto si copiano nella cartella
    dell'utente; da quel momento sono sue e non si sovrascrivono. Fa
    eccezione una copia identica a una versione predefinita di prima
    (OLD_DEFAULTS): l'utente non l'ha mai toccata, e si aggiorna."""
    os.makedirs(USER_DIR, exist_ok=True)
    if not os.path.isdir(SYSTEM_DIR):
        return
    for name in os.listdir(SYSTEM_DIR):
        user = os.path.join(USER_DIR, name)
        if name.endswith(".md") and _sha256(user) in OLD_DEFAULTS.get(name, ()):
            try:
                os.remove(user)
            except OSError:
                continue
        if name.endswith(".md") and not os.path.exists(os.path.join(USER_DIR, name)):
            try:
                shutil.copyfile(os.path.join(SYSTEM_DIR, name), os.path.join(USER_DIR, name))
            except OSError:
                pass


def list_entities():
    try:
        return sorted(os.path.join(USER_DIR, n) for n in os.listdir(USER_DIR) if n.endswith(".md"))
    except OSError:
        return []


def parse(text, fallback_name="Entità"):
    """Dizionario: name, nick, quid, story, character, speech, never, face, voice, speed."""
    lines = text.replace("\r\n", "\n").split("\n")
    tokens = md.parser().parse("\n".join(lines))
    heads = []                    # (livello, riga d'inizio, riga dopo, titolo)
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open" and tok.map:
            title = tokens[i + 1].content.strip() if i + 1 < len(tokens) else ""
            heads.append((int(tok.tag[1]), tok.map[0], tok.map[1], title))
    ent = {k: "" for k in SECTIONS}
    ent["name"] = fallback_name
    for idx, (level, start, after, title) in enumerate(heads):
        if level == 1 and ent["name"] == fallback_name:
            ent["name"] = title or fallback_name
            continue
        if level != 2:
            continue
        end = len(lines)
        for lv2, s2, _a2, _t2 in heads[idx + 1:]:
            if lv2 <= 2:
                end = s2
                break
        body = "\n".join(lines[after:end]).strip()
        key = next((k for k, names in SECTIONS.items() if title.lower() in names), None)
        if key:
            ent[key] = body
    m = re.search(r"^\s*(?:si fa chiamare|likes to be called)[ \t]*:[ \t]*([^<\s].*?)\s*$", ent["nick"], re.I | re.M)
    ent["nick"] = m.group(1) if m else ""
    ent["voice_name"], ent["speed"] = "", 0.0
    for line in ent["voice"].splitlines():
        m = re.match(r"\s*(voce|voice)\s*:\s*(.+?)\s*$", line, re.I)
        if m and not m.group(2).startswith("<"):
            ent["voice_name"] = m.group(2)
        m = re.match(r"\s*(velocità|speed)\s*:\s*([\d.,]+)", line, re.I)
        if m:
            try:
                ent["speed"] = min(1.3, max(0.7, float(m.group(2).replace(",", "."))))
            except ValueError:
                pass
    return ent


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        text = ""
    name = os.path.splitext(os.path.basename(path))[0].capitalize()
    return parse(text, name)


def quid_missing(ent):
    q = ent.get("quid", "").strip()
    return not q or q == st.QUID_DA_SCRIVERE or q.startswith("<")


def slug(path):
    """Il nome dell'entità per le sue cartelle: «ellittica» da ellittica.md."""
    return os.path.splitext(os.path.basename(path))[0]


def system_prompt(ent, lang, max_words, emotions=True, memories=(), passages=()):
    """memories e passages: liste di (etichetta, testo) trovate da
    knowledge.Knowledge.search() per la domanda di questo turno."""
    lab = LABELS.get(lang, LABELS["en"])
    parts = [lab["intro_nick" if ent.get("nick") else "intro"].format(name=ent["name"], nick=ent.get("nick"))]
    if not quid_missing(ent):
        parts.append(f"{lab['quid']}:\n{ent['quid']}")
    for key in ("story", "character", "speech", "never"):
        if ent.get(key):
            parts.append(f"{lab[key]}:\n{ent[key]}")
    if memories:
        parts.append(f"{lab['memories']}:\n" + "\n\n".join(text for _l, text in memories))
    if passages:
        parts.append(f"{lab['library']}:\n" + "\n\n".join(f"[{label}]\n{text}" for label, text in passages))
    parts.append(st.rules(lang, max_words, emotions, bool(memories), bool(passages)))
    return "\n\n".join(parts)
