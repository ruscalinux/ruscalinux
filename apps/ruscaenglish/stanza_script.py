# -*- coding: utf-8 -*-
# stanza_script.py — RuscaEnglish 2.00.0 — GPL-3.0-or-later
#
# «La stanza»: che cosa si chiede al modello linguistico locale e come si
# controlla la risposta. Nessuna rete qui: i corpi delle richieste vanno a
# english_translate.Translator (llama-server su 127.0.0.1).
#
#   * la scena della notte: un copione «Nome: battuta», scritto come si
#     parla, con le espressioni scelte dall'elenco curato; si controlla che
#     ci siano tutte, che parlino solo i tre personaggi e che la lunghezza
#     vada bene, altrimenti si chiede una nuova versione (una volta);
#   * il biglietto sulla scrivania: un personaggio scrive al padrone di casa;
#     la risposta scritta si corregge (forma giusta e spiegazione nella
#     lingua dell'interfaccia) e il personaggio risponde;
#   * la risposta a voce: il personaggio reagisce a quello che Vosk ha
#     sentito, riformulando gli errori come fa un insegnante.
# Le istruzioni al modello sono in inglese: i modelli le seguono meglio.
import json
import re

try:
    from . import english_translate as translate
except ImportError:
    import english_translate as translate

MIN_LINES = 6
MAX_LINES = 24
MAX_LINE_WORDS = 45
SCENE_TOKENS = 1400
SHORT_TOKENS = 500


def _persona_summary(c):
    """La scheda del personaggio, accorciata (le sezioni principali)."""
    text = re.sub(r"^#.*$", "", c.get("persona", ""), flags=re.M)
    return f"### {c['name']} ({c['accent']})\n" + " ".join(text.split())[:900]


def _body(system, user, tokens, temperature=0.8):
    return {"messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": temperature, "max_tokens": tokens,
            "chat_template_kwargs": {"enable_thinking": False}}


def _landlord(state):
    return state.get("name") or "the landlord"


def _memories(state, chars):
    lines = []
    for c in chars:
        facts = state.get("memories", {}).get(c["id"], [])
        if facts:
            lines.append(f"{c['name']} remembers: " + "; ".join(facts[-6:]))
    return "\n".join(lines)


# ── la scena ────────────────────────────────────────────────────────────────
def scene_request(plan, chars, exprs, state):
    lead = next((c for c in chars if c["id"] == plan["lead"]), chars[0])
    names = ", ".join(c["name"] for c in chars)
    system = (
        "You write short radio scenes for a learner of spoken English. "
        "Setting: an isolated country house. In a room where someone unknown once lived, "
        "there is a neural universe; every night three people who once were alive appear "
        f"there and now live only in language: {names}. "
        f"The person studying is the landlord of the house, called {_landlord(state)}. "
        "Nothing they say leaves the house: the computer is not connected to anything.\n\n"
        "Characters:\n" + "\n\n".join(_persona_summary(c) for c in chars) + "\n\n"
        "Rules:\n"
        "- Write ONLY dialogue lines in the form 'Name: line', one per line, no titles, "
        "no stage directions, no narration.\n"
        f"- Between {MIN_LINES + 4} and {MAX_LINES - 6} lines. Short lines, as people really speak.\n"
        "- Everyday spoken English at about B1 level, with natural reduced forms "
        "(gonna, wanna, y'know) for the characters who would use them.\n"
        "- Use each of the given expressions exactly as written, at least once, in a "
        "context that makes its real meaning clear.\n"
        "- Keep it mysterious and a little melancholic, never horror, never explicit.\n"
        f"- The last line is {lead['name']} asking {_landlord(state)} one short, open question.")
    wanted = "\n".join(f"- {e['text']}: {e['meaning']['en']}" for e in exprs)
    memories = _memories(state, chars)
    user = (f"Night {plan['n']}. {plan['premise']}\n\n"
            + (f"Small detail in the room tonight: {plan['clue']['en']}\n\n"
               if plan.get("clue", {}).get("en") else "")
            + f"Expressions to use:\n{wanted}\n"
            + (f"\nWhat they remember about {_landlord(state)}:\n{memories}\n" if memories else ""))
    return _body(system, user, SCENE_TOKENS)


def retry_request(body, answer, problems):
    """La stessa richiesta, con la versione scartata e che cosa correggere."""
    messages = body["messages"] + [
        {"role": "assistant", "content": answer},
        {"role": "user", "content": "Rewrite the whole scene. Fix these problems: "
                                    + "; ".join(problems)}]
    return dict(body, messages=messages)


_STAGE = re.compile(r"\([^)]*\)|\[[^\]]*\]|\*[^*]*\*")


def _speaker_ids(chars):
    """Nome (minuscolo) → id: il nome intero, ogni parola del nome che non
    sia un titolo, l'id."""
    out = {}
    for c in chars:
        out[c["name"].lower()] = c["id"]
        out[c["id"]] = c["id"]
        for w in c["name"].lower().split():
            if w not in ("professor", "prof", "dr", "mr", "mrs", "ms"):
                out[w] = c["id"]
    return out


def parse_script(text, chars):
    """Il copione: [(id, battuta)]. Le righe che non sono battute si
    ignorano; le indicazioni di scena (fra parentesi o asterischi) si tolgono.
    Le righe di un parlante sconosciuto vengono restituite con id None."""
    ids = _speaker_ids(chars)
    out = []
    for raw in (text or "").splitlines():
        line = raw.strip().strip("*_ ")
        m = re.match(r"^([A-Za-z][A-Za-z .'-]{0,30}?)\s*[:：]\s*(.+)$", line)
        if not m:
            continue
        who = m.group(1).strip(" *_").lower()
        said = " ".join(_STAGE.sub("", m.group(2)).split()).strip(" *_\"“”")
        if not said:
            continue
        out.append((ids.get(who) or ids.get(who.split()[-1]), said))
    return out


# Passati irregolari dei verbi delle espressioni (ran into, got it, caught up).
IRREGULAR = {"run": ("ran",), "get": ("got", "gotten"), "catch": ("caught",),
             "give": ("gave", "given"), "make": ("made",), "hang": ("hung",),
             "bear": ("bore", "borne"), "go": ("went", "gone"), "take": ("took", "taken"),
             "say": ("said",), "think": ("thought",), "come": ("came",)}


def _same(got, want):
    return got == want or (len(want) > 2 and got.startswith(want)) or \
        got in IRREGULAR.get(want, ())


def _norm(text):
    text = text.lower().replace("’", "'").replace("‘", "'")
    return re.findall(r"[a-z0-9']+", text)


def contains(lines, expr_text):
    """L'espressione c'è? Parola per parola, con le forme flesse dei verbi
    (catch → catching, figure → figured): ogni parola dell'espressione è
    l'inizio della parola corrispondente."""
    want = _norm(expr_text)
    if not want:
        return True
    for _who, said in lines:
        got = _norm(said)
        for i in range(len(got) - len(want) + 1):
            if all(_same(g, w) for g, w in zip(got[i:i + len(want)], want)):
                return True
    return False


def check_script(lines, exprs):
    """I problemi del copione, in inglese (per la nuova richiesta)."""
    problems = []
    if len(lines) < MIN_LINES:
        problems.append(f"the scene is too short: write at least {MIN_LINES + 4} lines")
    if len(lines) > MAX_LINES:
        problems.append(f"the scene is too long: at most {MAX_LINES - 6} lines")
    if any(who is None for who, _s in lines):
        problems.append("only the three characters may speak")
    if any(len(s.split()) > MAX_LINE_WORDS for _w, s in lines):
        problems.append("some lines are too long: split them")
    for e in exprs:
        if not contains(lines, e["text"]):
            problems.append(f"the expression \"{e['text']}\" is missing")
    return problems


def final_question(lines, lead):
    """La domanda per la risposta a voce: l'ultima battuta del personaggio
    guida che finisce con un punto interrogativo."""
    for who, said in reversed(lines):
        if who == lead and said.rstrip().endswith("?"):
            return said
    for who, said in reversed(lines):
        if said.rstrip().endswith("?"):
            return said
    return ""


# ── il biglietto e la risposta a voce ──────────────────────────────────────
def _json_answer(text):
    """Il primo oggetto JSON della risposta (i modelli a volte aggiungono
    testo o ```json intorno)."""
    text = text or ""
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(text[start:i + 1])
                        if isinstance(data, dict):
                            return data
                    except ValueError:
                        break
                    break
        start = text.find("{", start + 1)
    return {}


def note_request(c, plan, state):
    system = (_persona_summary(c) + "\n\nYou are this character. You live in a neural "
              f"universe inside a room of {_landlord(state)}'s house. Write a short handwritten "
              f"note (2-4 sentences) to {_landlord(state)}, who is learning English, about "
              "tonight's events, ending with a question they can answer in writing. "
              "Simple, natural English. Only the note, no signature line.")
    return _body(system, f"Night {plan['n']}. {plan['premise']}", SHORT_TOKENS)


def correct_request(c, note, reply, lang, state):
    """La correzione del biglietto: JSON con la risposta del personaggio e
    gli errori (forma sbagliata, forma giusta, spiegazione)."""
    explain = translate.language_name(lang)
    system = (_persona_summary(c) + "\n\nYou are this character and also a careful English "
              f"teacher. {_landlord(state)} answered your note in English. "
              "Return ONLY a JSON object with these keys:\n"
              '"corrections": a list of at most 5 objects {"wrong": exact words from the '
              'answer, "right": the corrected words, "why": a short explanation in '
              f"{explain}}}; an empty list if the answer is correct;\n"
              '"reply": your answer to them, in character, in simple English, 1-3 sentences;\n'
              '"fact": one short fact about them worth remembering, or "".')
    user = f"Your note:\n{note}\n\nTheir answer:\n{reply}"
    return _body(system, user, SHORT_TOKENS, temperature=0.3)


def parse_correction(text, reply):
    """{"reply", "corrections", "fact"}; si tengono solo le correzioni che
    citano parole che ci sono davvero nella risposta."""
    data = _json_answer(text)
    found = []
    for c in data.get("corrections") or []:
        if not isinstance(c, dict):
            continue
        wrong, right = str(c.get("wrong", "")).strip(), str(c.get("right", "")).strip()
        if wrong and right and wrong != right and wrong.lower() in reply.lower():
            found.append({"wrong": wrong, "right": right, "why": str(c.get("why", "")).strip()})
    return {"reply": str(data.get("reply") or "").strip(), "corrections": found,
            "fact": str(data.get("fact") or "").strip()}


def answer_request(c, question, heard, lang, state):
    """La reazione a voce: il personaggio risponde e riformula."""
    explain = translate.language_name(lang)
    system = (_persona_summary(c) + "\n\nYou are this character. You asked "
              f"{_landlord(state)} a question and they answered aloud; speech recognition wrote "
              "what it heard, so small mistakes may come from the recognizer. "
              "Return ONLY a JSON object with these keys:\n"
              '"reply": your spoken answer in character, 1-3 short sentences of natural '
              "spoken English; if their English had a mistake, naturally repeat the correct "
              "form in your answer (a recast), without saying it was a mistake;\n"
              f'"tip": one short tip in {explain} about their English, or "";\n'
              '"fact": one short fact about them worth remembering, or "".')
    return _body(system, f"Your question: {question}\nWhat they said: {heard}", SHORT_TOKENS,
                 temperature=0.6)


def parse_answer(text):
    data = _json_answer(text)
    reply = str(data.get("reply") or "").strip()
    if not reply and text and "{" not in text:
        reply = text.strip()            # il modello ha risposto senza JSON
    return {"reply": reply, "tip": str(data.get("tip") or "").strip(),
            "fact": str(data.get("fact") or "").strip()}
