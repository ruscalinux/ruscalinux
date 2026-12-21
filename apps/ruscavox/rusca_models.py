# -*- coding: utf-8 -*-
# rusca_models.py — RuscaLinux OS Apps 2.00.0 — GPL-3.0-or-later
#
# Dove stanno i modelli dei motori di intelligenza artificiale (specifiche,
# sezione 1.10). Una cartella sola per tutti, divisa per tipo:
#
#   ~/.local/share/ruscalinux/models/<tipo>/   modelli dell'utente
#   /usr/share/ruscalinux/models/<tipo>/       modelli per tutti (amministratore)
#
# I modelli si importano con RuscaModels; le altre app li elencano e fanno
# scegliere quale usare. Le cartelle di prima (ruscallama/models,
# ruscawhisper/models…) si spostano qui con migrate(), una volta sola: al
# loro posto resta un collegamento simbolico alla cartella nuova.
#
# Il file è identico in tutte le app che lo usano (si modifica una volta e si
# copia), come rusca_markdown.py. Non usa GTK: solo GLib per le cartelle XDG.
import json
import os

from gi.repository import GLib

# tipo: (cartella di prima dell'utente, cartella di prima del sistema)
KINDS = {
    "embedding": (None, None),
    "lora": (None, None),
    "llm": ("ruscallama/models", "/usr/share/ruscallama/models"),
    "whisper": ("ruscawhisper/models", "/usr/share/ruscawhisper/models"),
    "vosk": ("ruscavosk/models", "/usr/share/ruscavosk/models"),
    "piper": ("ruscapiper/voices", "/usr/share/ruscapiper/voices"),
    "tts": ("ruscanarrator/models", "/usr/share/ruscanarrator/models"),
    "diffusion": ("ruscadiffusion/models", "/usr/share/ruscadiffusion/models"),
}
# Tipi che accettano cartelle collegate (modelli grandi su un altro disco):
# si usano dov'erano, senza copiarli.
LINKABLE = ("llm", "diffusion", "embedding", "lora")
SYSTEM_ROOT = "/usr/share/ruscalinux/models"
APP_ID = "org.ruscalinux.RuscaModels"


def _data_dir():
    return GLib.get_user_data_dir()          # ~/.local/share (i test lo sostituiscono)


def _config_dir():
    return GLib.get_user_config_dir()        # ~/.config


def user_root():
    return os.path.join(_data_dir(), "ruscalinux", "models")


def config_file():
    return os.path.join(_config_dir(), "ruscalinux", "models.json")


def user_dir(kind):
    """La cartella dei modelli dell'utente per quel tipo."""
    return os.path.join(user_root(), kind)


def legacy_user_dir(kind):
    return os.path.join(_data_dir(), KINDS[kind][0]) if KINDS[kind][0] else None


def system_dirs(kind):
    """Cartelle di sistema, in sola lettura: la nuova e quella di prima."""
    return (os.path.join(SYSTEM_ROOT, kind),) + ((KINDS[kind][1],) if KINDS[kind][1] else ())


def dirs(kind):
    """Dove cercare i modelli di un tipo: sistema prima, poi l'utente (chi
    sceglie «il più grande» o «il primo» trova prima i modelli per tutti,
    come prima). Le cartelle collegate sono a parte: linked()."""
    found = system_dirs(kind) + (user_dir(kind),)
    old = legacy_user_dir(kind)
    if old and os.path.isdir(old) and not os.path.islink(old):
        found += (old,)                  # file rimasti indietro (vedi migrate)
    return found


def ensure_user_dir(kind):
    d = user_dir(kind)
    os.makedirs(d, exist_ok=True)
    return d


# ── cartelle collegate ────────────────────────────────────────────────────
def _read_config():
    try:
        with open(config_file(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_config(data):
    path = config_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def linked(kind):
    """Cartelle collegate a un tipo, nell'ordine in cui sono state aggiunte."""
    folders = _read_config().get("linked", {}).get(kind, [])
    return [f for f in folders if isinstance(f, str)] if isinstance(folders, list) else []


def link(kind, folder):
    if kind not in LINKABLE:
        raise ValueError(kind)
    folder = os.path.abspath(folder)
    data = _read_config()
    links = data.setdefault("linked", {})
    current = [f for f in links.get(kind, []) if isinstance(f, str)]
    if folder not in current and folder not in dirs(kind):
        current.append(folder)
    links[kind] = current
    _write_config(data)


def unlink(kind, folder):
    data = _read_config()
    links = data.setdefault("linked", {})
    links[kind] = [f for f in links.get(kind, []) if f != folder]
    _write_config(data)


# ── spostamento delle cartelle di prima ───────────────────────────────────
def _move_into(src, dest):
    """Sposta il contenuto di src in dest, senza sovrascrivere niente.
    Restituisce i nomi rimasti in src perché in dest c'erano già."""
    os.makedirs(dest, exist_ok=True)
    left = []
    for name in sorted(os.listdir(src)):
        target = os.path.join(dest, name)
        if os.path.lexists(target):
            left.append(name)
            continue
        os.rename(os.path.join(src, name), target)
    return left


def migrate(extra_linked=None):
    """Porta le cartelle dei modelli di prima nella cartella unica, una volta
    sola per utente. Ogni cartella di prima diventa un collegamento simbolico
    alla nuova, così anche chi la usava dal terminale la ritrova. Se un file
    con lo stesso nome c'è già nella nuova, quello vecchio resta dov'è (e la
    cartella di prima resta una cartella vera).

    extra_linked: {tipo: [cartelle]} da collegare, per esempio le cartelle
    aggiunte in RuscaLLama prima di RuscaModels (img_folders).
    Restituisce {tipo: [nomi non spostati]}."""
    report = {}
    for kind in KINDS:
        old = legacy_user_dir(kind)
        new = user_dir(kind)
        if not old or os.path.islink(old) or not os.path.isdir(old):
            continue
        try:
            if not os.path.exists(new):
                os.makedirs(os.path.dirname(new), exist_ok=True)
                os.rename(old, new)                     # stesso disco: istantaneo
                left = []
            else:
                left = _move_into(old, new)
            if not left:
                if old and os.path.isdir(old) and not os.path.islink(old):
                    os.rmdir(old)
                os.symlink(new, old)
            else:
                report[kind] = left
        except OSError:
            report.setdefault(kind, []).append("?")
    for kind, folders in (extra_linked or {}).items():
        for folder in folders:
            if kind in LINKABLE and isinstance(folder, str) and os.path.isdir(folder):
                try:
                    link(kind, folder)
                except OSError:
                    pass
    return report


def updated_path(path):
    """Un percorso salvato nelle impostazioni da una versione di prima
    (…/ruscallama/models/x.gguf) diventa quello nella cartella unica, se il
    file è stato spostato lì. Gli altri percorsi restano come sono."""
    if not isinstance(path, str) or not path:
        return path
    for kind in KINDS:
        old = legacy_user_dir(kind)
        if old and (path == old or path.startswith(old + os.sep)):
            new = user_dir(kind) + path[len(old):]
            if os.path.exists(new):
                return new
    return path


# ── il pannello ──────────────────────────────────────────────────────────
def open_manager(kind=None):
    """Apre RuscaModels, sulla pagina di quel tipo se indicato. Restituisce
    False se RuscaModels non è installato."""
    argv = ["ruscamodels"] + (["--page", kind] if kind in KINDS else [])
    for path in ("/usr/bin/ruscamodels", os.path.join(os.path.dirname(os.path.realpath(__file__)),
                                                      "..", "ruscamodels", "ruscamodels.py")):
        if os.path.isfile(path):
            argv[0] = os.path.realpath(path)
            break
    else:
        return False
    try:
        GLib.spawn_async(argv, flags=GLib.SpawnFlags.SEARCH_PATH)
        return True
    except GLib.Error:
        return False
