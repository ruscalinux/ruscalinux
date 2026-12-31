# RuscaLinux OS Apps — test delle cartelle RuscaTools e RuscaLabs — GPL-3.0-or-later
# python3 -m unittest tests/test_cartelle_gnome.py   (dalla radice del repository)
#
# Specifiche, sezione 5.3: ogni app con un .desktop ha una sola delle
# due categorie, X-RuscaTools o X-RuscaLabs; lo script ruscalinux-apps-folder
# (scritto da steps/30-custom.sh) crea le due cartelle. Lo script vero si
# prova con un gsettings finto, che tiene le chiavi in file.

import glob
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = os.path.join(ROOT, "steps", "30-custom.sh")
CATEGORIE = ("X-RuscaTools", "X-RuscaLabs")

FAKE_GSETTINGS = r'''#!/bin/sh
# gsettings finto: ogni chiave e' un file; ogni comando finisce nel registro.
echo "$*" >> "$FAKE_DB/registro"
chiave=$(printf '%s_%s' "$2" "$3" | tr '/:' '__')
case $1 in
    get) if [ -f "$FAKE_DB/$chiave" ]; then cat "$FAKE_DB/$chiave"
         elif [ "$3" = folder-children ]; then echo "@as []"
         else echo "''"; fi ;;
    set) printf '%s\n' "$4" > "$FAKE_DB/$chiave" ;;
    reset) rm -f "$FAKE_DB/$chiave" ;;
    reset-recursively) rm -f "$FAKE_DB/$(printf '%s_' "$2" | tr '/:' '__')"* ;;
esac
'''


def _script():
    """Il testo dello script, preso da steps/30-custom.sh."""
    with open(STEP, encoding="utf-8") as f:
        s = f.read()
    start = s.index("/usr/lib/ruscalinux/ruscalinux-apps-folder\n#!/bin/sh\n")
    start = s.index("#!/bin/sh\n", start)
    return s[start:s.index("\nEOF\n", start) + 1]


class Categorie(unittest.TestCase):
    def test_una_sola_categoria_per_app(self):
        trovate = {}
        for mk in sorted(glob.glob(os.path.join(ROOT, "apps", "*", "make-deb.sh"))):
            app = os.path.basename(os.path.dirname(mk))
            with open(mk, encoding="utf-8") as f:
                testo = f.read()
            righe = re.findall(r"Categories=[^\"\n]*", testo)
            if not righe:
                continue                      # i motori non hanno un .desktop
            for riga in righe:
                with self.subTest(app=app):
                    self.assertNotIn("X-RuscaLinux-", riga)
                    mie = [c for c in CATEGORIE if c + ";" in riga]
                    self.assertEqual(len(mie), 1, riga)
                    trovate[app] = mie[0]
        self.assertIn("X-RuscaTools", trovate.values())
        self.assertEqual(trovate.get("ruscamodels"), "X-RuscaTools")
        self.assertEqual(trovate.get("ruscamark"), "X-RuscaTools")


@unittest.skipIf(shutil.which("sh") is None, "serve sh")
class Script(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.apps = os.path.join(t, "applications")
        self.db = os.path.join(t, "db")
        self.conf = os.path.join(t, "config")
        bindir = os.path.join(t, "bin")
        for d in (self.apps, self.db, self.conf, bindir):
            os.makedirs(d)
        with open(os.path.join(bindir, "gsettings"), "w") as f:
            f.write(FAKE_GSETTINGS)
        os.chmod(os.path.join(bindir, "gsettings"), 0o755)
        # Lo script vero, con le cartelle di prova e senza attese.
        testo = (_script().replace("/usr/share/applications", self.apps)
                 .replace('[ "$(id -u)" -ge 1000 ] || exit 0', ":")
                 .replace("sleep 5", ":").replace("sleep 1", ":"))
        self.script = os.path.join(t, "ruscalinux-apps-folder")
        with open(self.script, "w") as f:
            f.write(testo)
        self.env = dict(os.environ, PATH=bindir + os.pathsep + os.environ["PATH"],
                        FAKE_DB=self.db, XDG_CONFIG_HOME=self.conf)
        self.set("org.gnome.desktop.app-folders", "folder-children", "['Utilities', 'System']")

    def tearDown(self):
        self.tmp.cleanup()

    def desktop(self, app, categoria):
        with open(os.path.join(self.apps, f"org.ruscalinux.{app}.desktop"), "w") as f:
            f.write(f"[Desktop Entry]\nName={app}\nCategories=GNOME;GTK;{categoria};\n")

    def key(self, schema, key):
        return os.path.join(self.db, f"{schema}_{key}".replace("/", "_").replace(":", "_"))

    def set(self, schema, key, value):
        with open(self.key(schema, key), "w") as f:
            f.write(value + "\n")

    def get(self, schema, key):
        try:
            with open(self.key(schema, key)) as f:
                return f.read().strip()
        except OSError:
            return None

    def folder(self, name, key):
        return self.get("org.gnome.desktop.app-folders.folder:/org/gnome/desktop/app-folders/"
                        f"folders/{name}/", key)

    def run_script(self):
        subprocess.run(["sh", self.script], env=self.env, check=True)
        try:
            with open(os.path.join(self.db, "registro")) as f:
                return f.read()
        finally:
            open(os.path.join(self.db, "registro"), "w").close()

    def test_primo_accesso_poi_labs_poi_niente(self):
        self.desktop("RuscaVox", "X-RuscaTools")
        self.desktop("RuscaMark", "X-RuscaTools")
        log = self.run_script()
        self.assertEqual(self.folder("RuscaTools", "name"), "RuscaTools")
        self.assertEqual(self.folder("RuscaTools", "categories"), "['X-RuscaTools']")
        self.assertEqual(self.folder("RuscaTools", "apps"),
                         "['org.ruscalinux.RuscaMark.desktop', 'org.ruscalinux.RuscaVox.desktop']")
        self.assertIsNone(self.folder("RuscaLabs", "name"))        # nessuna app dei Labs
        self.assertEqual(self.get("org.gnome.desktop.app-folders", "folder-children"),
                         "['Utilities', 'System', 'RuscaTools']")
        self.assertIn("reset org.gnome.shell app-picker-layout", log)

        # Più tardi si installa un'app dei Labs: nasce RuscaLabs, e la
        # disposizione personale non si azzera.
        self.desktop("RuscaEnglish", "X-RuscaLabs")
        log = self.run_script()
        self.assertEqual(self.folder("RuscaLabs", "name"), "RuscaLabs")
        self.assertEqual(self.folder("RuscaLabs", "apps"), "['org.ruscalinux.RuscaEnglish.desktop']")
        self.assertEqual(self.get("org.gnome.desktop.app-folders", "folder-children"),
                         "['Utilities', 'System', 'RuscaTools', 'RuscaLabs']")
        self.assertNotIn("reset", log)
        self.assertNotIn("RuscaTools/ name", log)                  # RuscaTools non si tocca

        # Tutto fatto: lo script esce senza chiamare gsettings.
        self.assertEqual(self.run_script(), "")

    def test_tutte_e_due_al_primo_accesso(self):
        self.desktop("RuscaVox", "X-RuscaTools")
        self.desktop("RuscaLore", "X-RuscaLabs")
        self.run_script()
        self.assertEqual(self.get("org.gnome.desktop.app-folders", "folder-children"),
                         "['Utilities', 'System', 'RuscaTools', 'RuscaLabs']")
        # Le app dei Labs non entrano in RuscaTools.
        self.assertEqual(self.folder("RuscaTools", "apps"), "['org.ruscalinux.RuscaVox.desktop']")

    def test_scelte_dell_utente_restano(self):
        self.desktop("RuscaVox", "X-RuscaTools")
        self.run_script()
        self.set("org.gnome.desktop.app-folders.folder:/org/gnome/desktop/app-folders/folders/"
                 "RuscaTools/", "name", "'I miei strumenti'")
        self.assertEqual(self.run_script(), "")
        self.assertEqual(self.folder("RuscaTools", "name"), "'I miei strumenti'")

    def test_gnome_non_ha_ancora_le_sue_cartelle(self):
        self.desktop("RuscaVox", "X-RuscaTools")
        os.remove(self.key("org.gnome.desktop.app-folders", "folder-children"))
        self.run_script()                                          # si riprova dopo
        self.assertIsNone(self.folder("RuscaTools", "name"))
        self.assertFalse(os.path.exists(os.path.join(self.conf, "ruscalinux",
                                                     "ruscatools-folder.fatto")))

    # ---- da «RuscaLinux Apps» (fino alla 1.99.3) a RuscaTools -------------
    BASE = "org.gnome.desktop.app-folders.folder:/org/gnome/desktop/app-folders/folders/"
    GRIGLIA = ("[{'org.gnome.Maps.desktop': <{'position': <0>}>, "
               "'RuscaLinux-Apps': <{'position': <1>}>}]")

    def vecchia(self, name="'RuscaLinux Apps'", figli="['Utilities', 'RuscaLinux-Apps', 'System']"):
        """Il profilo di chi ha usato la 1.99.3."""
        self.desktop("RuscaVox", "X-RuscaTools")
        self.desktop("RuscaMark", "X-RuscaTools")
        os.makedirs(os.path.join(self.conf, "ruscalinux"))
        open(os.path.join(self.conf, "ruscalinux", "ruscalinux-apps-folder.fatto"), "w").close()
        old = self.BASE + "RuscaLinux-Apps/"
        self.set(old, "name", name)
        self.set(old, "categories", "['X-RuscaLinux-Apps']")
        self.set(old, "apps", "['org.ruscalinux.RuscaVox.desktop', 'org.gnome.Maps.desktop']")
        self.set(old, "excluded-apps", "['org.ruscalinux.RuscaMark.desktop']")
        self.set("org.gnome.desktop.app-folders", "folder-children", figli)
        self.set("org.gnome.shell", "app-picker-layout", self.GRIGLIA)

    def test_chi_aggiorna(self):
        self.vecchia()
        log = self.run_script()
        self.assertEqual(self.folder("RuscaTools", "name"), "'RuscaTools'")
        self.assertEqual(self.folder("RuscaTools", "categories"), "['X-RuscaTools']")
        # le app aggiunte e tolte dall'utente restano come le aveva messe
        self.assertEqual(self.folder("RuscaTools", "apps"),
                         "['org.ruscalinux.RuscaVox.desktop', 'org.gnome.Maps.desktop']")
        self.assertEqual(self.folder("RuscaTools", "excluded-apps"),
                         "['org.ruscalinux.RuscaMark.desktop']")
        # stesso posto nell'elenco e nella griglia, che non si azzera
        self.assertEqual(self.get("org.gnome.desktop.app-folders", "folder-children"),
                         "['Utilities', 'RuscaTools', 'System']")
        self.assertEqual(self.get("org.gnome.shell", "app-picker-layout"),
                         self.GRIGLIA.replace("RuscaLinux-Apps", "RuscaTools"))
        self.assertNotIn("reset org.gnome.shell", log)
        self.assertIsNone(self.folder("RuscaLinux-Apps", "name"))
        self.assertEqual(self.run_script(), "")                    # una volta sola

    def test_chi_aggiorna_con_un_nome_suo(self):
        self.vecchia(name="'I miei strumenti'")
        self.run_script()
        self.assertEqual(self.folder("RuscaTools", "name"), "'I miei strumenti'")

    def test_chi_l_aveva_eliminata(self):
        self.vecchia(figli="['Utilities', 'System']")
        self.run_script()
        self.assertIsNone(self.folder("RuscaTools", "name"))
        self.assertEqual(self.get("org.gnome.desktop.app-folders", "folder-children"),
                         "['Utilities', 'System']")
        self.assertEqual(self.run_script(), "")


if __name__ == "__main__":
    unittest.main()
