"""RuscaLinux — test di «Update RuscaLinux», fase 0 (prova) — GPL-3.0

Si controllano, senza installer e senza dischi veri:
  * le funzioni dello script (local/update/ruscalinux-update.sh): confronto
    delle versioni e delle build, verdetto, lettura di os-release e delle
    statistiche di rsync; con busybox sh se c'e' (la shell dell'installer);
  * che lo script della fase 0 non possa scrivere sul disco: ext4 solo in
    sola lettura e senza journal, rsync solo con --dry-run, niente comandi
    che cancellano o formattano, riavvio alla fine in ogni caso;
  * l'elenco di cio' che si conserva (ruscalinux-update.keep): con rsync
    vero, una copia fra due cartelle finte lascia intatto tutto cio' che e'
    nell'elenco e sostituisce il resto; --dry-run non cambia niente;
  * l'hook che aggiunge la voce «Update RuscaLinux» ai menu GRUB e
    isolinux, su menu finti come quelli di live-build;
  * la regola dei pacchetti (si tolgono solo i file dei programmi che non
    ci sono piu');
  * il preseed update.cfg: niente partizionamento, niente late_command;
  * il BUILD_ID in build.sh e in os-release.
Si lanciano dalla radice del repository:
    python3 -m unittest tests/test_update.py
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "local", "update", "ruscalinux-update.sh")
KEEP = os.path.join(REPO, "local", "update", "ruscalinux-update.keep")
TEMPLATES = os.path.join(REPO, "local", "update", "ruscalinux-update.templates")
CUSTOM = os.path.join(REPO, "steps", "30-custom.sh")
BUSYBOX = shutil.which("busybox")
RSYNC = shutil.which("rsync")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _heredoc(name):
    """Il testo di un file scritto da steps/30-custom.sh con cat <<'EOF'."""
    text = _read(CUSTOM)
    m = re.search(r"cat <<'EOF' > [^\n]*" + re.escape(name) + r"\n(.*?)\nEOF\n", text, re.S)
    if m is None:
        raise AssertionError(f"{name} non trovato in steps/30-custom.sh")
    return m.group(1) + "\n"


def _sh(code):
    """Esegue code dopo aver caricato le funzioni dello script."""
    shell = [BUSYBOX, "sh"] if BUSYBOX else ["sh"]
    env = dict(os.environ, RUSCALINUX_UPDATE_LIB="1")
    out = subprocess.run(shell + ["-c", f'. "{SCRIPT}"; {code}'], env=env,
                         capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return out.stdout.strip()


class FunctionsTest(unittest.TestCase):
    def test_ver_cmp(self):
        for a, b, want in (("1.99.3", "1.99.3", "0"), ("2.00.0", "1.99.3", "1"),
                           ("1.99.3", "2.00.0", "-1"), ("2.00.10", "2.00.9", "1"),
                           ("2.99.0", "2.00.12", "1"), ("2.0", "2.00.0", "0"),
                           ("3.00.0", "2.99.4", "1")):
            with self.subTest(a=a, b=b):
                self.assertEqual(_sh(f'ver_cmp "{a}" "{b}"'), want)

    def test_build_key(self):
        self.assertEqual(_sh('build_key 20261211.1950-3a72d8f'), "20261211.1950")
        self.assertEqual(_sh('build_key 20261211.1950-3a72d8f-modificato'), "20261211.1950")
        self.assertEqual(_sh('build_key ""'), "")
        self.assertEqual(_sh('build_key sconosciuto'), "")

    def test_verdict(self):
        old_b, new_b = "20261209.1000-aaaaaaa", "20261211.1950-bbbbbbb"
        cases = (
            # ISO                          disco                        atteso
            (("1.99.4", "", new_b), ("1.99.3", "", old_b), "update"),
            (("1.99.3", "", old_b), ("1.99.4", "", new_b), "older"),
            (("2.00.0", "paperjet", new_b), ("2.00.0", "paperjet", old_b), "update"),
            (("2.00.0", "paperjet", old_b), ("2.00.0", "paperjet", new_b), "older"),
            (("2.00.0", "paperjet", new_b), ("2.00.0", "paperjet", new_b), "same"),
            (("2.00.0", "paperjet", new_b), ("2.00.0", "paperjet", ""), "update"),
            (("1.99.3", "", ""), ("1.99.3", "", ""), "same"),
            (("2.99.0", "", new_b), ("2.00.5", "paperjet", old_b), "update"),
            (("2.00.1", "paperjet", new_b), ("1.99.3", "", old_b), "testing"),
            (("1.99.5", "", new_b), ("2.00.1", "paperjet", old_b), "older"),
        )
        for iso, disk, want in cases:
            with self.subTest(iso=iso, disk=disk):
                args = " ".join(f'"{v}"' for v in iso + disk)
                self.assertEqual(_sh(f"verdetto {args}"), want)
                self.assertTrue(_sh(f'verdetto_testo "{want}"'))

    def test_os_release(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        osr = os.path.join(folder, "os-release")
        with open(osr, "w", encoding="utf-8") as f:
            f.write('PRETTY_NAME="RuscaLinux 2.00.0 Paperjet"\nVERSION_ID="2.00.0"\n'
                    "BUILD_ID=20261211.1950-3a72d8f\nID=ruscalinux\nVARIANT_ID=paperjet\n")
        self.assertEqual(_sh(f'osr_get "{osr}" VERSION_ID'), "2.00.0")
        self.assertEqual(_sh(f'osr_get "{osr}" ID'), "ruscalinux")
        self.assertEqual(_sh(f'osr_get "{osr}" MANCA'), "")
        self.assertEqual(_sh(f'nome_sistema "{osr}"'),
                         "RuscaLinux 2.00.0 Paperjet (build 20261211.1950-3a72d8f)")
        self.assertEqual(_sh(f'osr_get "{folder}/non-esiste" ID'), "")

    def test_rsync_stats(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        out = os.path.join(folder, "rsync.out")
        with open(out, "w") as f:
            f.write("Number of files: 312,445 (reg: 250,001, dir: 40,000)\n"
                    "Number of created files: 1,200\n"
                    "Number of deleted files: 3,456 (reg: 3,000, dir: 456)\n"
                    "Number of regular files transferred: 12,345\n")
        self.assertEqual(_sh(f'conta_rsync "{out}" "Number of regular files transferred"'), "12345")
        self.assertEqual(_sh(f'conta_rsync "{out}" "Number of deleted files"'), "3456")
        self.assertEqual(_sh(f'conta_rsync "{out}" "Number of nothing"'), "?")

    def test_package_rule(self):
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base)
        old, new = os.path.join(base, "disco"), os.path.join(base, "iso")

        def lists(root, name, files, conf=()):
            info = os.path.join(root, "var", "lib", "dpkg", "info")
            os.makedirs(info, exist_ok=True)
            with open(os.path.join(info, name + ".list"), "w") as f:
                f.write("\n".join(files) + "\n")
            if conf:
                with open(os.path.join(info, name + ".conffiles"), "w") as f:
                    f.write("\n".join(conf) + "\n")

        def touch(rel):
            path = os.path.join(old, rel.lstrip("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w").close()

        lists(old, "vecchio", ["/.", "/usr", "/usr/bin", "/usr/bin/tolto", "/usr/bin/resta",
                               "/bin/spostato", "/etc/vecchio.conf", "/usr/share/doc/vecchio",
                               "/usr/lib/mancante", "/usr/lib/link"],
              conf=["/etc/vecchio.conf"])
        lists(new, "nuovo", ["/.", "/usr", "/usr/bin", "/usr/bin/resta", "/usr/bin/spostato"])
        for rel in ("/usr/bin/tolto", "/usr/bin/resta", "/usr/bin/spostato", "/etc/vecchio.conf"):
            touch(rel)
        os.makedirs(os.path.join(old, "usr/share/doc/vecchio"))   # cartella: mai
        os.makedirs(os.path.join(old, "usr/lib"), exist_ok=True)
        os.symlink("tolto", os.path.join(old, "usr/lib/link"))      # collegamento: si'
        os.makedirs(os.path.join(old, "var/cache"))
        out = _sh(f'file_pacchetti "{old}" > "{base}/v"; file_pacchetti "{new}" > "{base}/n"; '
                  f'conffiles "{old}" > "{base}/c"; da_togliere "{base}/v" "{base}/n" "{base}/c" "{old}"')
        self.assertEqual(sorted(out.split()), ["/usr/bin/tolto", "/usr/lib/link"])

    def test_packages(self):
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base)
        root = os.path.join(base, "radice")
        info = os.path.join(root, "var", "lib", "dpkg", "info")
        os.makedirs(info)
        with open(os.path.join(root, "var", "lib", "dpkg", "status"), "w") as f:
            f.write("Package: grub-common\nStatus: install ok installed\nArchitecture: amd64\n\n"
                    "Package: tolto-a-meta\nStatus: deinstall ok config-files\n\n"
                    "Package: shim-signed\nStatus: install ok installed\nArchitecture: amd64\n")
        self.assertEqual(_sh(f'pacchetti_installati "{root}"').split(), ["grub-common", "shim-signed"])
        with open(os.path.join(info, "grub-common.list"), "w") as f:
            f.write("/usr/sbin/grub-install\n")
        with open(os.path.join(info, "shim-signed:amd64.list"), "w") as f:
            f.write("/usr/lib/shim/shimx64.efi.signed\n")
        with open(os.path.join(base, "nomi"), "w") as f:
            f.write("shim-signed\n")
        self.assertEqual(_sh(f'file_pacchetti "{root}" "{base}/nomi"'), "/usr/lib/shim/shimx64.efi.signed")
        pool = os.path.join(base, "cdrom", "pool", "main", "g", "grub2")
        os.makedirs(pool)
        open(os.path.join(pool, "grub-common_2.12-9_amd64.deb"), "w").close()
        open(os.path.join(pool, "grub-efi-amd64-signed_1+2.12+9_amd64.deb"), "w").close()
        self.assertEqual(_sh(f'nomi_pool "{base}/cdrom"').split(), ["grub-common", "grub-efi-amd64-signed"])
        with open(os.path.join(base, "a"), "w") as f:
            f.write("".join(f"p{i}\n" for i in range(12)))
        with open(os.path.join(base, "b"), "w") as f:
            f.write("p1\np3\nx\n")
        self.assertEqual(_sh(f'in_tutti_e_due "{base}/a" "{base}/b"').split(), ["p1", "p3"])
        self.assertEqual(_sh(f'elenco_breve "{base}/a" 3'), "p0, p1, p2 (+9)")
        self.assertEqual(_sh(f'elenco_breve "{base}/b"'), "p1, p3, x")

    def test_rsync_deleted_and_groups(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        out = os.path.join(folder, "rsync.out")
        with open(out, "w") as f:
            f.write(">f.st...... usr/bin/nuovo\n*deleting   var/cache/a/uno\n"
                    "*deleting   var/cache/a/\n*deleting   var/cache/b\n*deleting   etc/adjtime\n"
                    "*deleting   usr/bin/tolto\ncd+++++++++ usr/share/x/\n")
        got = _sh(f'cancellati_rsync "{out}"').split("\n")
        self.assertEqual(got, ["/etc/adjtime", "/usr/bin/tolto", "/var/cache/a/uno", "/var/cache/b"])
        groups = _sh(f'cancellati_rsync "{out}" > "{folder}/d"; raggruppa "{folder}/d"')
        self.assertTrue(groups.startswith("/var/cache/ 2; "), groups)
        self.assertIn("/etc/ 1", groups)
        with open(os.path.join(folder, "p"), "w") as f:
            f.write("/usr/bin/tolto\n")
        self.assertEqual(_sh(f'solo_in "{folder}/d" "{folder}/p"').split("\n"),
                         ["/etc/adjtime", "/var/cache/a/uno", "/var/cache/b"])
        self.assertEqual(_sh(f'righe "{folder}/d"'), "4")
        self.assertEqual(_sh(f'righe "{folder}/non-esiste"'), "0")

    def test_old_packages(self):
        # 15 dicembre 2026, 1.99.4 -> 2.00.0: restavano due kernel 6.12 e i
        # pacchetti di Debian 13
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base)
        restano = os.path.join(base, "restano")
        elenco = os.path.join(base, "elenco")
        vuoto = os.path.join(base, "vuoto")
        with open(restano, "w") as f:
            f.write("\n".join(sorted([
                "brasero", "cpp-14", "linux-headers-6.12.121+deb13-amd64",
                "linux-headers-6.12.121+deb13-common", "linux-image-6.12.118+deb13-amd64",
                "linux-image-6.12.121+deb13-amd64", "linux-image-7.3.8+deb14-amd64",
                "linux-kbuild-6.12.121+deb13", "mio-programma"])) + "\n")
        with open(elenco, "w") as f:
            f.write("brasero\ncpp-14\nfirefox-esr\nlinux-image-6.12.121+deb13-amd64\n")
        open(vuoto, "w").close()
        kernel = ["linux-headers-6.12.121+deb13-amd64", "linux-headers-6.12.121+deb13-common",
                  "linux-image-6.12.118+deb13-amd64", "linux-image-6.12.121+deb13-amd64",
                  "linux-kbuild-6.12.121+deb13"]
        # con l'elenco: kernel vecchi e pacchetti di RuscaLinux; mai quello
        # dell'utente ne' il kernel della ISO
        out = _sh(f'vecchi_da_togliere "{restano}" "{elenco}" "7.3.8+deb14-amd64"').split("\n")
        self.assertEqual(out, sorted(kernel + ["brasero", "cpp-14"]))
        # senza elenco (fino alla 1.99.3): solo i kernel vecchi
        out = _sh(f'vecchi_da_togliere "{restano}" "{vuoto}" "7.3.8+deb14-amd64"').split("\n")
        self.assertEqual(out, kernel)
        # con piu' kernel nella ISO li tiene tutti, con i loro -common e kbuild
        out = _sh(f'vecchi_da_togliere "{restano}" "{vuoto}" "7.3.8+deb14-amd64 6.12.121+deb13-amd64"')
        self.assertEqual(out, "linux-image-6.12.118+deb13-amd64")

    def test_old_packages_list_of_1_99_3(self):
        # la 1.99.3 e' stata pubblicata senza l'elenco: la ISO lo porta
        elenco = os.path.join(REPO, "local", "update", "ruscalinux-pacchetti-1.99.3.txt")
        righe = _read(elenco).split()
        self.assertGreater(len(righe), 3000)
        self.assertEqual(len(righe), len(set(righe)))      # un nome per riga, senza doppioni
        for nome in ("gnome-terminal", "brasero", "firefox-esr", "ruscawriter"):
            self.assertIn(nome, righe)
        for riga in righe:
            self.assertRegex(riga, r"^[a-z0-9][a-z0-9.+-]+$")
        custom = _read(os.path.join(REPO, "steps", "30-custom.sh"))
        self.assertIn("local/update/ruscalinux-pacchetti-*.txt", custom)
        script = _read(SCRIPT)
        self.assertIn('"$CDROM/ruscalinux-pacchetti-$ver_disco.txt"', script)

    def test_old_packages_removed(self):
        # togli_vecchi: dpkg --purge a giri; un pacchetto che serve a un altro
        # resta finche' l'altro c'e'; i kernel solo se c'e' quello nuovo
        body = re.search(r"^togli_vecchi\(\) \{.*?\n\}", _read(SCRIPT), re.S | re.M).group(0)
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base)
        r = os.path.join(base, "r")
        os.makedirs(os.path.join(r, "var", "lib", "dpkg"))
        os.makedirs(os.path.join(r, "boot"))
        work = os.path.join(base, "w")
        os.makedirs(work)

        def stato(nomi):
            with open(os.path.join(r, "var", "lib", "dpkg", "status"), "w") as f:
                for n in nomi:
                    f.write(f"Package: {n}\nStatus: install ok installed\n\n")

        def prova(vecchi, installati, kernel_nuovo=True):
            stato(installati)
            with open(os.path.join(work, "pk-vecchi"), "w") as f:
                f.write("\n".join(vecchi) + "\n")
            k = os.path.join(r, "boot", "vmlinuz-7.3.8+deb14-amd64")
            if kernel_nuovo:
                open(k, "w").close()
            elif os.path.exists(k):
                os.remove(k)
            # dpkg finto: «lib-vecchia» serve a «app-vecchia» finche' c'e'
            finto = r"""
in_target() {
    shift 2
    tieni=""
    rest=$(awk '/^Package: /{print $2}' "$R/var/lib/dpkg/status")
    for p in $rest; do
        via=0
        for q in "$@"; do [ "$p" = "$q" ] && via=1; done
        if [ "$p" = lib-vecchia ] && printf '%s\n' $rest | grep -qx app-vecchia; then
            for q in "$@"; do [ "$q" = app-vecchia ] && break; done
            via=0
        fi
        [ "$via" = 1 ] || tieni="$tieni $p"
    done
    : > "$R/var/lib/dpkg/status"
    for p in $tieni; do printf 'Package: %s\nStatus: install ok installed\n\n' "$p" >> "$R/var/lib/dpkg/status"; done
    echo "dpkg --purge $*" >> "$WORK/chiamate"
}
log() { :; }
"""
            out = _sh(f'R="{r}"; WORK="{work}"; NUOVO_K="7.3.8+deb14-amd64"; rm -f "$WORK/chiamate"; '
                      + finto + body + '\ntogli_vecchi; echo "$VECCHI_TOLTI|$VECCHI_RESTANO"; '
                      'awk \'/^Package: /{print $2}\' "$R/var/lib/dpkg/status" | tr "\\n" " "')
            return out.split("\n")

        tolti, rimasti = prova(["app-vecchia", "lib-vecchia", "linux-image-6.12.121+deb13-amd64"],
                               ["app-vecchia", "firefox", "lib-vecchia", "linux-image-6.12.121+deb13-amd64",
                                "linux-image-7.3.8+deb14-amd64"])
        self.assertEqual(tolti, "3|")
        self.assertEqual(rimasti.split(), ["firefox", "linux-image-7.3.8+deb14-amd64"])
        # senza il kernel nuovo sul disco i kernel vecchi restano
        tolti, rimasti = prova(["app-vecchia", "linux-image-6.12.121+deb13-amd64"],
                               ["app-vecchia", "linux-image-6.12.121+deb13-amd64"], kernel_nuovo=False)
        self.assertEqual(tolti, "1|")
        self.assertEqual(rimasti.split(), ["linux-image-6.12.121+deb13-amd64"])

    def test_old_packages_folders_put_back(self):
        # 16 dicembre 2026, Acer 1.99.4 -> Paperjet: il postrm di un pacchetto
        # vecchio (dh_apparmor) toglie /etc/apparmor.d/disable, cartella vuota
        # di apparmor. rimetti_cartelle la rimette dalla ISO. Non rimette le
        # cartelle che mancavano gia' prima della pulizia (PC fisso 1.99.3 ->
        # 1.99.4: /var/log/nvidia-mps, che la copia non porta perche' /var/log
        # resta quello del disco), ne' quelle di nessun pacchetto che resta.
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base)
        sq = os.path.join(base, "sq")
        r = os.path.join(sq, "mnt")
        work = os.path.join(base, "w")
        for d in ("etc/apparmor.d/disable", "etc/apparmor.d/local", "var/log/nvidia-mps",
                  "usr/lib/live", "tmp", "mnt"):
            os.makedirs(os.path.join(sq, d), exist_ok=True)
        for d in ("etc/apparmor.d/disable", "etc/apparmor.d/local", "var/log", "var/lib/dpkg"):
            os.makedirs(os.path.join(r, d))
        os.makedirs(work)
        with open(os.path.join(work, "file-che-restano"), "w") as f:
            f.write("/etc\n/etc/apparmor.d\n/etc/apparmor.d/disable\n/etc/apparmor.d/local\n"
                    "/etc/apparmor.d/usr.bin.foo\n/var\n/var/log\n/var/log/nvidia-mps\n")
        testo = _read(SCRIPT)
        corpi = "\n".join(re.search(r"^" + n + r"\(\) \{.*?\n\}", testo, re.S | re.M).group(0)
                          for n in ("cartelle_mancanti", "rimetti_cartelle"))
        finto = ('chroot() { cp "$1/tmp/cartelle" "$WORK/rsync-chiamato"; }\n'
                 'log() { echo "LOG $1"; }\navviso() { echo "AVVISO $1"; }\n')
        out = _sh(f'R="{r}"; SQ="{sq}"; WORK="{work}"; LOG=/dev/null; ' + finto + corpi
                  + '\ncartelle_mancanti "$WORK/cartelle-mancanti-prima"'
                  + '\nrmdir "$R/etc/apparmor.d/disable"'          # il postrm del pacchetto vecchio
                  + '\nrimetti_cartelle')
        self.assertEqual(_read(os.path.join(work, "cartelle-mancanti-prima")), "var/log/nvidia-mps\n")
        self.assertEqual(_read(os.path.join(work, "rsync-chiamato")), "etc/apparmor.d/disable\n")
        self.assertIn("LOG cartelle tolte dagli script dei pacchetti vecchi, rimesse dalla ISO: 1", out)
        self.assertNotIn("AVVISO", out)

    @unittest.skipUnless(shutil.which("dpkg") and shutil.which("dpkg-deb"), "serve dpkg")
    def test_old_packages_keep_shared_files(self):
        # 16 dicembre 2026, PC fisso 1.99.4 -> Paperjet: un file passato da un
        # pacchetto vecchio a uno nuovo; dopo la copia il database li da' a
        # tutti e due e «dpkg --purge» del vecchio lo cancellava (GDM non
        # partiva). Con dpkg vero: il file, il conffile e il file con /lib
        # (/usr unito) restano; il file solo del vecchio se ne va.
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base)
        r = os.path.join(base, "r")
        work = os.path.join(base, "w")
        os.makedirs(work)
        for d in ("var/lib/dpkg/info", "var/lib/dpkg/updates", "var/lib/dpkg/triggers", "usr/lib", "boot"):
            os.makedirs(os.path.join(r, d))
        os.symlink("usr/lib", os.path.join(r, "lib"))
        for n in ("status", "available"):
            open(os.path.join(r, "var/lib/dpkg", n), "w").close()

        def deb(nome, files, conf=()):
            d = os.path.join(base, nome)
            os.makedirs(os.path.join(d, "DEBIAN"))
            with open(os.path.join(d, "DEBIAN", "control"), "w") as f:
                f.write(f"Package: {nome}\nVersion: 1\nArchitecture: all\n"
                        "Maintainer: x <x@x>\nDescription: x\n")
            if conf:
                with open(os.path.join(d, "DEBIAN", "conffiles"), "w") as f:
                    f.write("".join(c + "\n" for c in conf))
            for p in files:
                os.makedirs(os.path.dirname(d + p), exist_ok=True)
                with open(d + p, "w") as f:
                    f.write(nome + "\n")
            subprocess.run(["dpkg-deb", "-b", d], check=True, capture_output=True)
            return d + ".deb"

        dpkg = ["dpkg", f"--root={r}", "--force-not-root", "--force-script-chrootless", "--log=/dev/null"]
        # dpkg vuole trovare ldconfig e start-stop-daemon nel PATH, anche con
        # --root; un utente normale non ha /usr/sbin e /sbin nel PATH, e dpkg
        # si fermava con «2 expected programs not found» (codice 2).
        env = dict(os.environ, PATH=os.pathsep.join(
            [os.environ.get("PATH", ""), "/usr/local/sbin", "/usr/sbin", "/sbin"]))
        vecchio = deb("app-vecchia", ["/usr/lib/x/comune.so", "/usr/lib/x/solo-vecchio",
                                      "/usr/lib/y/unito.so", "/etc/app.conf"], ["/etc/app.conf"])
        nuovo = deb("app-nuova", ["/usr/lib/x/comune.so", "/usr/lib/y/unito.so", "/etc/app.conf"],
                    ["/etc/app.conf"])
        subprocess.run(dpkg + ["-i", vecchio], check=True, capture_output=True, env=env)
        subprocess.run(dpkg + ["--force-overwrite", "--force-confnew", "-i", nuovo],
                       check=True, capture_output=True, env=env)
        # Come dopo la copia dell'update: il pacchetto vecchio ha ancora
        # tutti i suoi file (uno scritto con /lib) e il suo conffile.
        info = os.path.join(r, "var/lib/dpkg/info/app-vecchia.list")
        with open(info, "a") as f:
            f.write("/usr/lib/x/comune.so\n/lib/y/unito.so\n/etc/app.conf\n")
        st = os.path.join(r, "var/lib/dpkg/status")
        testo = _read(st)
        stanza = re.search(r"Package: app-vecchia\n.*?(?=\n\n|\Z)", testo, re.S).group(0)
        if "Conffiles:" not in stanza:
            nuova = stanza + "\nConffiles:\n /etc/app.conf 00000000000000000000000000000000"
            testo = testo.replace(stanza, nuova)
        with open(st, "w") as f:
            f.write(testo)
        with open(os.path.join(work, "pk-vecchi"), "w") as f:
            f.write("app-vecchia\n")
        finto = ('in_target() { shift; dpkg --root="$R" --force-not-root --force-script-chrootless '
                 '--log=/dev/null "$@" > /dev/null 2>&1; }\nlog() { :; }\navviso() { echo "AVVISO $1"; }\n')
        testo_script = _read(SCRIPT)
        corpi = "\n".join(re.search(r"^" + n + r"\(\) \{.*?\n\}", testo_script, re.S | re.M).group(0)
                          for n in ("proteggi_condivisi", "rimetti_condivisi", "cartelle_mancanti", "rimetti_cartelle", "togli_vecchi"))
        out = _sh(f'PATH="$PATH:/usr/local/sbin:/usr/sbin:/sbin"; '
                  f'R="{r}"; WORK="{work}"; SQ="{base}/sq"; NUOVO_K=""; LOG=/dev/null; '
                  + finto + corpi + '\ntogli_vecchi; echo "$VECCHI_TOLTI|$VECCHI_RESTANO"; '
                  'wc -l < "$WORK/file-condivisi"')
        righe = out.split("\n")
        self.assertEqual(righe[0], "1|")
        self.assertGreaterEqual(int(righe[1]), 3)
        for p in ("usr/lib/x/comune.so", "usr/lib/y/unito.so", "etc/app.conf"):
            with self.subTest(p=p):
                self.assertEqual(_read(os.path.join(r, p)), "app-nuova\n")
        self.assertFalse(os.path.exists(os.path.join(r, "usr/lib/x/solo-vecchio")))
        self.assertNotIn("app-vecchia", _read(st))
        verifica = subprocess.run(dpkg + ["-V", "app-nuova"], capture_output=True, text=True,
                                  env=env)
        self.assertEqual(verifica.stdout, "")

    def test_remove_through_symlink(self):
        # 14 dicembre 2026: /usr/share/X11/xkb da cartella a collegamento
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base)
        r = os.path.join(base, "radice")
        nuova = os.path.join(r, "usr", "share", "xkeyboard-config-2", "symbols")
        os.makedirs(nuova)
        open(os.path.join(nuova, "us"), "w").close()
        os.makedirs(os.path.join(r, "usr", "share", "X11"))
        os.symlink("../xkeyboard-config-2", os.path.join(r, "usr", "share", "X11", "xkb"))
        os.makedirs(os.path.join(r, "usr", "bin"))
        open(os.path.join(r, "usr", "bin", "vecchio"), "w").close()
        os.symlink("vecchio", os.path.join(r, "usr", "bin", "collegamento"))
        elenco = os.path.join(base, "elenco")
        with open(elenco, "w") as f:
            f.write("/usr/share/X11/xkb/symbols/us\n/usr/bin/vecchio\n/usr/bin/collegamento\n/usr/bin/manca\n")
        out = _sh(f'togli_file "{r}" "{elenco}"; echo "$TOLTI $SALTATI"')
        self.assertEqual(out, "2 1")
        self.assertTrue(os.path.exists(os.path.join(nuova, "us")))
        self.assertFalse(os.path.lexists(os.path.join(r, "usr", "bin", "vecchio")))
        self.assertFalse(os.path.lexists(os.path.join(r, "usr", "bin", "collegamento")))

    def test_power(self):
        # 14 dicembre 2026: sull'Acer di prova l'installer ha detto «a batteria»
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base)

        def caso(nome, voci):
            sys_ = os.path.join(base, nome)
            for voce, valori in voci.items():
                d = os.path.join(sys_, "class", "power_supply", voce)
                os.makedirs(d)
                for k, v in valori.items():
                    with open(os.path.join(d, k), "w") as f:
                        f.write(v + "\n")
            return _sh(f'RUSCALINUX_SYS="{sys_}"; if alimentatore_ok; then echo si; else echo no; fi; echo "$ALIMENTAZIONE"').split("\n")

        bat = lambda stato: {"type": "Battery", "status": stato}
        rete = lambda acceso: {"type": "Mains", "online": acceso}
        self.assertEqual(caso("fisso", {}), ["si", "no battery"])
        self.assertEqual(caso("acer", {"ACAD": rete("1"), "BAT1": bat("Full")}),
                         ["si", "ACAD=online:1 BAT1=Full"])
        self.assertEqual(caso("staccato", {"ACAD": rete("0"), "BAT1": bat("Discharging")})[0], "no")
        # la batteria dice «Full» ma l'alimentatore dice staccato: vale l'alimentatore
        self.assertEqual(caso("staccato-pieno", {"ACAD": rete("0"), "BAT1": bat("Full")})[0], "no")
        # nessuna voce dell'alimentatore (manca il modulo ac): vale la batteria
        for stato, atteso in (("Charging", "si"), ("Full", "si"), ("Not charging", "si"),
                              ("Discharging", "no"), ("Unknown", "no")):
            self.assertEqual(caso("senza-ac-" + stato.replace(" ", ""), {"BAT1": bat(stato)})[0], atteso)
        # USB-C collegato, la voce AC classica staccata
        self.assertEqual(caso("usbc", {"AC": rete("0"), "ucsi": {"type": "USB", "online": "1"},
                                       "BAT0": bat("Charging")})[0], "si")


class SafetyTest(unittest.TestCase):
    """Fuori da aggiorna_davvero lo script non scrive sul disco;
    aggiorna_davvero parte solo dopo l'alimentatore, la preparazione e la
    conferma finale. Lo si controlla nel testo."""

    def setUp(self):
        full = "\n".join(l for l in _read(SCRIPT).splitlines() if not l.lstrip().startswith("#"))
        self.full = full
        m = re.search(r"^aggiorna_davvero\(\) \{(.*?)\n\}", full, re.S | re.M)
        self.real = m.group(1)
        self.code = full.replace(m.group(0), "")
        self.code = re.sub(r"^in_target\(\) \{.*?\n\}", "", self.code, flags=re.S | re.M)
        # togli_vecchi (dpkg --purge dei pacchetti vecchi) parte solo da aggiorna_davvero
        m2 = re.search(r"^togli_vecchi\(\) \{.*?\n\}", self.code, flags=re.S | re.M)
        self.vecchi = m2.group(0)
        self.code = self.code.replace(self.vecchi, "")
        # proteggi_condivisi e rimetti_condivisi scrivono sul disco: solo da togli_vecchi
        for nome in ("proteggi_condivisi", "rimetti_condivisi", "rimetti_cartelle"):
            m3 = re.search(r"^" + nome + r"\(\) \{.*?\n\}", self.code, flags=re.S | re.M)
            self.code = self.code.replace(m3.group(0), "")
            self.assertEqual(self.full.count(nome), 2)              # definizione e chiamata
            self.assertIn(nome, self.vecchi)

    def test_real_update_only_after_two_confirmations(self):
        # conferma, alimentatore, preparazione, conferma finale, aggiornamento
        idx_call = self.full.index('if aggiorna_davvero "$PART"')
        before = self.full[:idx_call]
        order = ["chiedi confirm || exit 0", "if alimentatore_ok", 'prova_copia "$PART" || exit 0',
                 '*"NOT ENOUGH"*)', "chiedi confirm-real || exit 0"]
        pos = [before.rindex(x) for x in order]
        self.assertEqual(pos, sorted(pos))
        self.assertIn('if [ "$RET" != "true" ]; then', before[before.rindex("chiedi confirm-real"):])
        self.assertEqual(self.full.count("aggiorna_davvero \""), 1)
        self.assertNotIn("rusca.update", self.full)

    def test_real_update_body(self):
        for word in ("rm -rf", "mkfs", "dd if=", "parted", "sfdisk", "wipefs", "userdel", "--delete"):
            self.assertNotIn(word, self.real)
        self.assertEqual(len(re.findall(r"-t ext4 -o rw", self.real)), 1)
        self.assertIn('monta -t ext4 -o rw "$DEV/$part" "$R"', self.real)
        self.assertIn('togli_file "$R" "$WORK/da-togliere-pacchetti"', self.real)
        self.assertEqual(self.full.count('togli_file "'), 1)
        self.assertIn("ruscalinux-postinstall.sh --update", self.real)
        self.assertIn("\n    togli_vecchi\n", self.real)
        self.assertEqual(self.full.count("togli_vecchi"), 2)      # definizione e chiamata
        self.assertIn("in_target dpkg --purge", self.vecchi)
        self.assertNotIn("apt-get", self.vecchi)
        # ambiente pulito dentro il sistema: niente debconf dell'installer
        body = re.search(r"^in_target\(\) \{(.*?)\n\}", self.full, re.S | re.M).group(1)
        self.assertIn("/usr/bin/env -i DEBIAN_FRONTEND=noninteractive", body)
        # la copia di sicurezza prima della copia
        self.assertLess(self.real.index('cp -a "$R/etc"'), self.real.index("rsync -aHAX"))

    def test_ext4_read_only(self):
        mounts = re.findall(r"mount[^\n]*ext4[^\n]*", self.code)
        self.assertTrue(mounts)
        for line in mounts:
            self.assertIn("ro,noload", line)
        self.assertNotIn("remount", self.code)

    def test_rsync_dry_run_only(self):
        calls = [l for l in self.code.splitlines() if re.search(r"rsync -[a-zA-Z]", l)]
        self.assertTrue(calls)
        for line in calls:
            self.assertIn("--dry-run", line)

    def test_nothing_destructive(self):
        for word in ("rm -rf", "mkfs", "dd if=", "parted", "sfdisk", "wipefs", "grub-install",
                     "update-grub", "userdel", "dpkg", "apt-get"):
            # \b: udpkg (i pacchetti dell'installer, in memoria) e' permesso
            # parole come comandi, non dentro un percorso (/var/lib/dpkg/info)
            self.assertNotRegex(self.code, r"(?<![\w/-])" + re.escape(word) + r"(?![\w/])")

    def test_always_reboots(self):
        self.assertIn("trap fine EXIT", self.code)
        fine = re.search(r"^fine\(\) \{(.*?)\n\}", self.code, re.S | re.M).group(1)
        self.assertIn("reboot", fine)

    def test_templates(self):
        text = _read(TEMPLATES)
        names = set(re.findall(r"^Template: ruscalinux-update/(\S+)$", text, re.M))
        used = set(re.findall(r'(?:chiedi|subst) "?([a-z-]+)"?', self.code))
        used |= {"title", "progress-title", "progress-info"}
        self.assertEqual(sorted(used - names - {"$d"}), [])
        for block in text.strip().split("\n\n"):
            self.assertRegex(block, r"^Template: \S+\nType: (title|select|boolean|error|note|text)\n")


@unittest.skipUnless(RSYNC, "serve rsync")
class KeepListTest(unittest.TestCase):
    """L'elenco con rsync vero, fra un «sistema nuovo» e un «disco» finti."""

    KEPT = ("home/nunzio/.thunderbird/prefs.js", "home/nunzio/.mozilla/firefox/profiles.ini",
            "root/.bashrc", "etc/passwd", "etc/shadow", "etc/group", "etc/hostname",
            "etc/fstab", "etc/machine-id", "etc/ssh/ssh_host_ed25519_key",
            "etc/locale.conf", "etc/default/keyboard", "etc/gdm3/daemon.conf",
            "etc/NetworkManager/system-connections/casa.nmconnection",
            "var/lib/AccountsService/users/nunzio", "var/lib/bluetooth/aa/info",
            "var/lib/flatpak/repo/config", "var/lib/ruscalinux/autologin.done",
            "usr/local/sbin/ruscalinux-setup-autologin",
            "etc/default/grub.d/90-ruscalinux-nvidia.cfg", "boot/grub/grub.cfg",
            "boot/efi/EFI/debian/grubx64.efi", "var/log/syslog", "var/tmp/nvidia-mem",
            "etc/locale.gen", "etc/adjtime", "etc/mailname", "etc/network/interfaces",
            "etc/initramfs-tools/conf.d/resume", "etc/default/grub", "etc/ufw/user.rules",
            "etc/default/console-setup")

    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base)
        self.new = os.path.join(self.base, "nuovo")
        self.disk = os.path.join(self.base, "disco")
        for rel in self.KEPT:
            self._write(self.disk, rel, "vecchio, dell'utente")
            self._write(self.new, rel, "della ISO")
        for rel in ("boot/grub/grubenv", "boot/grub/x86_64-efi/normal.mod"):
            self._write(self.disk, rel, "vecchio, dell'utente")
            self._write(self.new, rel, "della ISO")
        self._write(self.disk, "boot/grub/themes/ruscalinux/theme.txt", "RuscaLinux 1.99.3")
        self._write(self.new, "boot/grub/themes/ruscalinux/theme.txt", "della ISO")
        self._write(self.disk, "usr/bin/vecchio-programma", "da togliere")
        self._write(self.disk, "usr/lib/os-release", 'VERSION_ID="2.00.0"\n')
        self._write(self.new, "usr/lib/os-release", 'VERSION_ID="2.00.1"\n')
        self._write(self.new, "usr/bin/nuovo-programma", "nuovo")
        # i file della ISO sono di un altro momento (rsync confronta data e
        # dimensione, come nell'aggiornamento vero)
        for folder, _dirs, files in os.walk(self.new):
            for name in files:
                os.utime(os.path.join(folder, name), (2_000_000_000, 2_000_000_000))

    def _write(self, root, rel, text):
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def _snapshot(self, root):
        found = {}
        for folder, _dirs, files in os.walk(root):
            for name in files:
                path = os.path.join(folder, name)
                with open(path) as f:
                    found[os.path.relpath(path, root)] = f.read()
        return found

    def _rsync(self, *extra):
        return subprocess.run([RSYNC, "-aH", "--delete", "--stats", f"--exclude-from={KEEP}",
                               *extra, self.new + "/", self.disk + "/"],
                              capture_output=True, text=True, timeout=60)

    def test_dry_run_changes_nothing(self):
        before = self._snapshot(self.disk)
        out = self._rsync("--dry-run")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self._snapshot(self.disk), before)
        self.assertIn("Number of deleted files: 1", out.stdout)

    def test_real_copy_keeps_the_list(self):
        out = self._rsync()
        self.assertEqual(out.returncode, 0, out.stderr)
        after = self._snapshot(self.disk)
        for rel in self.KEPT:
            with self.subTest(file=rel):
                self.assertEqual(after.get(rel), "vecchio, dell'utente")
        self.assertNotIn("usr/bin/vecchio-programma", after)
        self.assertEqual(after["usr/bin/nuovo-programma"], "nuovo")
        self.assertEqual(after["usr/lib/os-release"], 'VERSION_ID="2.00.1"\n')
        # il tema di GRUB e' della versione nuova; il resto di /boot/grub resta
        self.assertEqual(after["boot/grub/themes/ruscalinux/theme.txt"], "della ISO")
        self.assertEqual(after["boot/grub/grubenv"], "vecchio, dell'utente")
        self.assertEqual(after["boot/grub/x86_64-efi/normal.mod"], "vecchio, dell'utente")

    def test_list_format(self):
        for line in _read(KEEP).splitlines():
            if line.strip() and not line.startswith("#"):
                with self.subTest(line=line):
                    self.assertTrue(line.startswith("/") or line.startswith("+ /"),
                                    "ogni riga parte dalla radice")
                    self.assertEqual(line, line.strip())


# --- Lo script intero, con comandi finti ------------------------------------
#
# mount, umount, chroot, reboot e debconf sono finti: niente si monta davvero
# e il computer non si riavvia. Si controlla il percorso dello script: che
# cosa monta e come, quali domande fa, che riavvii sempre.

STUBS = {
    "mount": r"""#!/bin/sh
echo "mount $*" >> "$T/chiamate"
tutto="$*"
for a; do dest=$a; done
tipo=""; src=""
while [ $# -gt 0 ]; do
    case "$1" in
        -t) tipo=$2; shift 2 ;;
        -o) shift 2 ;;
        *) [ -z "$src" ] && src=$1; shift ;;
    esac
done
case "$tipo" in
    ext4)
        nome=$(basename "$src")
        [ -d "$T/dischi/$nome" ] || exit 32
        mkdir -p "$dest" && cp -R "$T/dischi/$nome/." "$dest/" ;;
    vfat)
        nome=$(basename "$src")
        [ -e "$T/chiavette/$nome" ] || exit 32
        mkdir -p "$dest" ;;
    squashfs)
        case "$tutto" in *"-o loop"*) if [ -n "${NO_LOOP:-}" ]; then echo "mount: can't setup loop device" >&2; exit 1; fi ;; esac
        mkdir -p "$dest/usr/bin" "$dest/mnt" "$dest/proc" "$dest/dev" "$dest/tmp" "$dest/boot"
        [ -d "$T/sistema_iso" ] && cp -R "$T/sistema_iso/." "$dest/"
        : > "$dest/usr/bin/rsync"; chmod +x "$dest/usr/bin/rsync"
        : > "$dest/boot/vmlinuz-6.18.1-amd64" ;;
esac
exit 0
""",
    "umount": r"""#!/bin/sh
echo "umount $*" >> "$T/chiamate"
for a; do d=$a; done
case "$d" in */disco) rm -rf "${d:?}"/* ;; esac
exit 0
""",
    "chroot": r"""#!/bin/sh
echo "chroot $*" >> "$T/chiamate"
case "$*" in
    *--dry-run*|*--version*) ;;
    *rsync*-aHAX*)
        if [ -n "${RSYNC_23:-}" ]; then
            echo 'rsync: [generator] delete_file: rmdir(usr/lib/esempio) failed: Directory not empty (39)' >&2
            echo 'rsync error: some files/attrs were not transferred (see previous errors) (code 23)' >&2
            exit 23
        fi
        printf 'Number of regular files transferred: 98,765\n'; exit 0 ;;
esac
case "$*" in
    *--version*) echo "rsync  version 3.4.1  protocol version 32" ;;
    *--dry-run*) printf '>f.st...... usr/bin/resta\n*deleting   usr/bin/tolto\n*deleting   var/cache/x/a\n*deleting   var/cache/x/b\n*deleting   etc/adjtime\nNumber of deleted files: 1,234 (reg: 1,000, dir: 234)\nNumber of regular files transferred: 98,765\nTotal transferred file size: 2,147,483,648 bytes\n' ;;
esac
exit 0
""",
    "reboot": "#!/bin/sh\necho reboot >> \"$T/chiamate\"\n",
    "losetup": r"""#!/bin/sh
echo "losetup $*" >> "$T/chiamate"
case "$1" in
    -f) echo /dev/loop7 ;;
    -r) [ -z "${NO_LOSETUP:-}" ] || { echo "losetup: failed" >&2; exit 1; } ;;
esac
exit 0
""",
    "sleep": "#!/bin/sh\necho \"sleep $*\" >> \"$T/chiamate\"\n",
    "modprobe": "#!/bin/sh\nexit 0\n",
    "logger": "#!/bin/sh\nexit 0\n",
    "df": "#!/bin/sh\necho 'Filesystem 1K-blocks Used Available Use% Mounted'\necho '/dev/x 100000000 1 50000000 1% /x'\n",
    "debconf-loadtemplate": "#!/bin/sh\necho \"loadtemplate $*\" >> \"$T/chiamate\"\n",
}

CONFMODULE = r"""
db_settitle() { echo "settitle $1" >> "$T/chiamate"; }
db_subst() { echo "subst $1 $2=$3" >> "$T/chiamate"; }
db_fset() { :; }
db_input() { echo "input $2" >> "$T/chiamate"; return 0; }
db_go() { return 0; }
db_get() { RET=$(sed -n "s|^$1=||p" "$T/risposte"); echo "get $1=$RET" >> "$T/chiamate"; }
db_progress() { echo "progress $*" >> "$T/chiamate"; }
"""


@unittest.skipUnless(BUSYBOX or shutil.which("sh"), "serve una shell")
class RunTest(unittest.TestCase):
    OLD = 'PRETTY_NAME="RuscaLinux 2.00.0 Paperjet"\nVERSION_ID="2.00.0"\nID=ruscalinux\nVARIANT_ID=paperjet\nBUILD_ID=20261209.1000-aaaaaaa\n'

    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.t)
        bin_ = os.path.join(self.t, "bin")
        os.makedirs(bin_)
        for name, text in STUBS.items():
            path = os.path.join(bin_, name)
            with open(path, "w") as f:
                f.write(text)
            os.chmod(path, 0o755)
        with open(os.path.join(self.t, "confmodule"), "w") as f:
            f.write(CONFMODULE)
        self.cdrom = os.path.join(self.t, "cdrom")
        os.makedirs(os.path.join(self.cdrom, ".disk"))
        os.makedirs(os.path.join(self.cdrom, "live"))
        shutil.copy(KEEP, self.cdrom)
        shutil.copy(TEMPLATES, self.cdrom)
        with open(os.path.join(self.cdrom, "live", "filesystem.size"), "w") as f:
            f.write("8000000000\n")
        open(os.path.join(self.cdrom, "live", "filesystem.squashfs"), "w").close()
        with open(os.path.join(self.cdrom, "live", "filesystem.packages-remove"), "w") as f:
            f.write("live-boot live-config prova\n")
        open(os.path.join(self.cdrom, "ruscalinux-postinstall.sh"), "w").close()
        self.iso("2.00.0", "20261211.1950-bbbbbbb")
        os.makedirs(os.path.join(self.t, "dev"))
        self.partitions = ["sda1", "sda2", "sdb1", "sr0", "loop0"]
        open(os.path.join(self.t, "dev", "sdc1"), "w").close()
        for p in self.partitions:
            open(os.path.join(self.t, "dev", p), "w").close()
        self.answers = {}
        info = os.path.join(self.t, "sistema_iso", "var", "lib", "dpkg", "info")
        os.makedirs(info)
        with open(os.path.join(info, "prova.list"), "w") as f:
            f.write("/usr/bin/resta\n")
        with open(os.path.join(self.t, "sistema_iso", "var", "lib", "dpkg", "status"), "w") as f:
            f.write("Package: prova\nStatus: install ok installed\n\n"
                    "Package: nuovo\nStatus: install ok installed\n")
        pool = os.path.join(self.cdrom, "pool", "main", "g", "grub2")
        os.makedirs(pool)
        open(os.path.join(pool, "grub-common_2.12-9_amd64.deb"), "w").close()
        # /sys finto: sdc e' una chiavetta USB (FAT se c'e' $T/chiavette/sdc1)
        self.sys = os.path.join(self.t, "sys")
        target = os.path.join(self.t, "devices", "usb1", "sdc")
        os.makedirs(os.path.join(target, "sdc1"))
        with open(os.path.join(target, "removable"), "w") as f:
            f.write("1\n")
        os.makedirs(os.path.join(self.sys, "block"))
        os.symlink(target, os.path.join(self.sys, "block", "sdc"))
        os.makedirs(os.path.join(self.t, "chiavette"))

    def iso(self, version, build):
        with open(os.path.join(self.cdrom, ".disk", "ruscalinux-build"), "w") as f:
            f.write(f'PRETTY_NAME="RuscaLinux {version} Paperjet"\nVERSION_ID="{version}"\n'
                    f'VARIANT_ID=paperjet\nBUILD_ID={build}\n')

    def disk(self, part, os_release):
        root = os.path.join(self.t, "dischi", part)
        os.makedirs(os.path.join(root, "etc", "default"))
        with open(os.path.join(root, "etc", "hostname"), "w") as f:
            f.write("portatile\n")
        os.makedirs(os.path.join(root, "usr", "lib"))
        os.makedirs(os.path.join(root, "boot"))
        open(os.path.join(root, "boot", "vmlinuz-6.17.2-amd64"), "w").close()
        info = os.path.join(root, "var", "lib", "dpkg", "info")
        os.makedirs(info)
        with open(os.path.join(info, "prova.list"), "w") as f:
            f.write("/usr/bin/resta\n/usr/bin/tolto\n")
        # GRUB: solo sul disco (lo mette l'installer), il .deb e' nella ISO
        with open(os.path.join(info, "grub-common.list"), "w") as f:
            f.write("/usr/sbin/grub-install\n")
        with open(os.path.join(info, "mio-programma.list"), "w") as f:
            f.write("/usr/bin/mio\n")
        with open(os.path.join(root, "var", "lib", "dpkg", "status"), "w") as f:
            for name in ("grub-common", "mio-programma", "prova"):
                f.write(f"Package: {name}\nStatus: install ok installed\n\n")
        os.makedirs(os.path.join(root, "usr", "bin"))
        os.makedirs(os.path.join(root, "usr", "sbin"))
        for rel in ("usr/bin/resta", "usr/bin/tolto", "usr/bin/mio", "usr/sbin/grub-install"):
            open(os.path.join(root, rel), "w").close()
        if os_release:
            with open(os.path.join(root, "usr", "lib", "os-release"), "w") as f:
                f.write(os_release)

    def run_script(self, ui=True, **extra):
        with open(os.path.join(self.t, "partitions"), "w") as f:
            f.write("major minor  #blocks  name\n\n")
            for p in self.partitions:
                f.write(f"   8        0  1000 {p}\n")
        with open(os.path.join(self.t, "risposte"), "w") as f:
            for k, v in self.answers.items():
                f.write(f"ruscalinux-update/{k}={v}\n")
        env = {"PATH": os.path.join(self.t, "bin") + ":" + os.environ["PATH"], "T": self.t,
               "RUSCALINUX_CDROM": self.cdrom, "RUSCALINUX_WORK": os.path.join(self.t, "lavoro"),
               "RUSCALINUX_CONFMODULE": os.path.join(self.t, "confmodule"),
               "RUSCALINUX_PARTITIONS": os.path.join(self.t, "partitions"),
               "RUSCALINUX_DEV": os.path.join(self.t, "dev"), "RUSCALINUX_ATTESA": "0",
               "RUSCALINUX_SYS": self.sys, "RUSCALINUX_MOUNTS": os.path.join(self.t, "nessun-mount"),
               "RUSCALINUX_FILESYSTEMS": os.path.join(self.t, "filesystems")}
        with open(env["RUSCALINUX_FILESYSTEMS"], "w") as f:
            f.write("\tsquashfs\n\tvfat\n\text4\n")
        if ui:
            env["DEBIAN_HAS_FRONTEND"] = "1"
        cmdline = os.path.join(self.t, "cmdline")
        with open(cmdline, "w") as f:
            f.write("vga=788 file=/cdrom/update.cfg " + extra.pop("CMDLINE", "") + " --- quiet\n")
        env["RUSCALINUX_CMDLINE"] = cmdline
        env.update(extra)
        shell = [BUSYBOX, "sh"] if BUSYBOX else ["sh"]
        out = subprocess.run(shell + [SCRIPT], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        calls = _read(os.path.join(self.t, "chiamate")) if os.path.exists(os.path.join(self.t, "chiamate")) else ""
        self.assertTrue(calls.rstrip().endswith("reboot"), "lo script deve finire con il riavvio")
        # in scrittura solo dopo il «si'» alla seconda conferma, una volta
        before, _sep, after = calls.partition("get ruscalinux-update/confirm-real=true")
        for line in before.splitlines():
            if line.startswith("mount") and "ext4" in line:
                self.assertIn("-o ro,noload", line)
        self.assertLessEqual(after.count("-t ext4 -o rw"), 1)
        self.assertNotIn("sr0", calls)
        self.assertNotIn("loop0", calls)
        return calls

    def test_update_found(self):
        self.disk("sda2", self.OLD)
        self.disk("sdb1", "")                      # un altro Linux, non RuscaLinux
        self.answers = {"confirm": "true"}
        calls = self.run_script()
        self.assertIn("subst ruscalinux-update/confirm PART=", calls)
        self.assertIn("/sda2", calls)
        self.assertIn("input ruscalinux-update/confirm", calls)
        self.assertNotIn("input ruscalinux-update/choose", calls)
        self.assertIn("mount -t squashfs -o loop,ro", calls)
        self.assertIn("--dry-run", calls)
        # il riepilogo nella conferma finale (predefinita No: qui non scrive)
        self.assertIn("subst ruscalinux-update/confirm-real SUMMARY=98765 files of the system to copy "
                      "or replace (2048 MB), 1 files of programs that are no longer there to remove, "
                      "1 new packages, 0 old packages to remove (old kernels: 0).", calls)
        self.assertIn("input ruscalinux-update/confirm-real", calls)
        self.assertNotIn("-t ext4 -o rw", calls)
        self.assertIn("--itemize-changes", calls)
        self.assertIn("progress STOP", calls)
        self.assertNotIn("ruscalinux-update/result", calls)
        self.assertNotIn("save-usb", calls)
        # gli elenchi della preparazione restano nel registro
        registro = _read(os.path.join(self.t, "lavoro", "registro"))
        for text in ("copiare 98765 file", "regola dei pacchetti 1", "rsync --delete 1234 (3 non di pacchetti",
                     "dalla ISO 1", "restano 1", "nuovi 1", "the update copies 2048 MB",
                     "kernel on this disc: 6.18.1-amd64", "solo sul disco, dalla ISO (pool): grub-common",
                     "solo sul disco, restano: mio-programma"):
            self.assertIn(text, registro)
        self.assertNotIn("NOT ENOUGH", registro)

    def test_real_update(self):
        self.disk("sda2", self.OLD)
        self.answers = {"confirm": "true", "confirm-real": "true"}
        calls = self.run_script()
        self.assertIn("input ruscalinux-update/confirm-real", calls)
        target = os.path.join(self.t, "lavoro", "sistema", "mnt")
        steps = ["input ruscalinux-update/confirm", "mount -t squashfs -o loop,ro",
                 "input ruscalinux-update/confirm-real", "mount -t ext4 -o rw",
                 "rsync -aHAX --force --stats --exclude-from=/tmp/keep / /mnt/",
                 "apt-get -y --purge remove prova",
                 "dpkg -i --force-confold /media/ruscalinux-cdrom/pool/main/g/grub2/grub-common_2.12-9_amd64.deb",
                 "locale-gen", "/tmp/ruscalinux-postinstall.sh --update",
                 "input ruscalinux-update/done", "reboot"]
        pos = [calls.index(step) for step in steps]
        self.assertEqual(pos, sorted(pos), calls)
        self.assertNotIn("--delete --stats --exclude", calls.split("input ruscalinux-update/confirm-real")[1])
        # la regola dei pacchetti: via /usr/bin/tolto, il resto resta
        self.assertFalse(os.path.exists(os.path.join(target, "usr", "bin", "tolto")))
        for rel in ("usr/bin/resta", "usr/bin/mio", "usr/sbin/grub-install", "etc/hostname"):
            self.assertTrue(os.path.exists(os.path.join(target, rel)), rel)
        backups = os.listdir(os.path.join(target, "var", "backups"))
        self.assertEqual(len(backups), 1)
        b = os.path.join(target, "var", "backups", backups[0])
        self.assertEqual(_read(os.path.join(b, "etc", "hostname")), "portatile\n")
        self.assertIn("Package: mio-programma", _read(os.path.join(b, "status-pacchetti-che-restano")))
        self.assertNotIn("Package: prova", _read(os.path.join(b, "status-pacchetti-che-restano")))
        self.assertTrue(_read(os.path.join(target, "var", "lib", "dpkg", "status"))
                        .rstrip().endswith("Package: mio-programma\nStatus: install ok installed"))
        self.assertIn("Update RuscaLinux", _read(os.path.join(target, "var", "log", "ruscalinux-update.log")))
        self.assertFalse(os.path.exists(os.path.join(target, "usr", "sbin", "policy-rc.d")))

    def test_real_update_copy_stopped(self):
        # 14 dicembre 2026, 1.99.3 -> 2.00.0: rsync codice 23 e la schermata
        # diceva «nothing was changed»; il registro si e' perso al riavvio.
        self.disk("sda2", self.OLD)
        self.answers = {"confirm": "true", "confirm-real": "true"}
        calls = self.run_script(RSYNC_23="1")
        self.assertIn("input ruscalinux-update/failed-real", calls)
        self.assertNotIn("input ruscalinux-update/failed ", calls + " ")
        self.assertIn("Directory not empty", calls)
        self.assertNotIn("dpkg -i", calls)
        target = os.path.join(self.t, "lavoro", "sistema", "mnt")
        registro = _read(os.path.join(target, "var", "log", "ruscalinux-update.log"))
        self.assertIn("rsync: codice 23", registro)
        self.assertIn("reboot", calls)

    def test_real_update_refused_on_battery(self):
        self.disk("sda2", self.OLD)
        for name, kind, online in (("BAT0", "Battery", None), ("AC", "Mains", "0")):
            d = os.path.join(self.sys, "class", "power_supply", name)
            os.makedirs(d)
            with open(os.path.join(d, "type"), "w") as f:
                f.write(kind + "\n")
            if online is not None:
                with open(os.path.join(d, "online"), "w") as f:
                    f.write(online + "\n")
        self.answers = {"confirm": "true", "confirm-real": "true"}
        calls = self.run_script()
        self.assertIn("running on battery", calls)
        self.assertNotIn("input ruscalinux-update/confirm-real", calls)
        self.assertNotIn("-t ext4 -o rw", calls)
        # lo dice prima della preparazione: niente attesa inutile
        self.assertNotIn("squashfs", calls)

    def test_real_update_not_confirmed(self):
        self.disk("sda2", self.OLD)
        self.answers = {"confirm": "true", "confirm-real": "false"}
        calls = self.run_script()
        self.assertIn("input ruscalinux-update/confirm-real", calls)
        self.assertNotIn("-t ext4 -o rw", calls)
        self.assertNotIn("dpkg -i", calls)

    def test_loop_with_losetup(self):
        # 12 dicembre 2026: «mount -o loop» non riusciva nell'installer
        self.disk("sda2", self.OLD)
        self.answers = {"confirm": "true"}
        calls = self.run_script(NO_LOOP="1")
        self.assertIn("losetup -r /dev/loop7", calls)
        self.assertIn("mount -t squashfs -o ro /dev/loop7", calls)
        self.assertIn("input ruscalinux-update/confirm-real", calls)
        self.assertIn("losetup -d /dev/loop7", calls)

    def test_cannot_open_system(self):
        self.disk("sda2", self.OLD)
        self.answers = {"confirm": "true"}
        calls = self.run_script(NO_LOOP="1", NO_LOSETUP="1")
        self.assertIn("input ruscalinux-update/failed", calls)
        self.assertRegex(calls, r"ERROR=cannot open .*filesystem.squashfs \(kernel .*squashfs: (yes|no); "
                                r"loop: (yes|no);.*mount said: mount: can't setup loop device\)")
        self.assertNotIn("chroot", calls)

    def test_user_says_no(self):
        self.disk("sda2", self.OLD)
        self.answers = {"confirm": "false"}
        calls = self.run_script()
        self.assertIn("input ruscalinux-update/confirm", calls)
        self.assertNotIn("squashfs", calls)
        self.assertNotIn("chroot", calls)

    def test_nothing_installed(self):
        self.disk("sdb1", "")
        calls = self.run_script()
        self.assertIn("input ruscalinux-update/none", calls)
        self.assertNotIn("input ruscalinux-update/confirm", calls)

    def test_older_disc(self):
        self.disk("sda2", self.OLD.replace("20261209.1000", "20261212.0800"))
        calls = self.run_script()
        self.assertIn("input ruscalinux-update/refused", calls)
        self.assertIn("OLDER", calls)
        self.assertNotIn("squashfs", calls)

    def test_same_build(self):
        self.iso("2.00.0", "20261209.1000-aaaaaaa")
        self.disk("sda2", self.OLD)
        calls = self.run_script()
        self.assertIn("input ruscalinux-update/refused", calls)
        self.assertNotIn("squashfs", calls)

    def test_choose_between_two(self):
        self.disk("sda1", self.OLD.replace("aaaaaaa", "ccccccc"))
        self.disk("sda2", self.OLD)
        self.answers = {"choose": "/dev/sda2: RuscaLinux 2.00.0 Paperjet (build 20261209.1000-aaaaaaa)",
                        "confirm": "true"}
        calls = self.run_script()
        self.assertIn("input ruscalinux-update/choose", calls)
        self.assertRegex(calls, r"mount -t ext4 -o ro,noload \S+/sda2 \S+/sistema/mnt")

    def test_without_interface(self):
        self.disk("sda2", self.OLD)
        calls = self.run_script(ui=False)
        self.assertNotIn("input ", calls)
        self.assertIn("senza interfaccia", _read(os.path.join(self.t, "lavoro", "registro")))
        self.assertNotIn("squashfs", calls)


class MenuHookTest(unittest.TestCase):
    GRUB = ('source /boot/grub/config.cfg\n\n'
            'menuentry "Start installer" --hotkey=i {\n'
            '\tlinux\t/install/gtk/vmlinuz vga=788 file=/cdrom/preseed.cfg --- quiet\n'
            '\tinitrd\t/install/gtk/initrd.gz\n}\n'
            'menuentry "Start installer with NVIDIA driver" {\n'
            '\tlinux\t/install/gtk/vmlinuz rusca.driver=nvidia vga=788 file=/cdrom/preseed.cfg --- quiet\n'
            '\tinitrd\t/install/gtk/initrd.gz\n}\n')
    ISOLINUX = ('label installstart\n\tmenu label Start ^installer\n\tmenu default\n'
                '\tlinux /install/gtk/vmlinuz\n\tinitrd /install/gtk/initrd.gz\n'
                '\tappend vga=788 file=/cdrom/preseed.cfg --- quiet\n\n'
                'label installstart-nvidia\n\tmenu label Start installer with NVIDIA driver\n'
                '\tlinux /install/gtk/vmlinuz\n'
                '\tappend rusca.driver=nvidia vga=788 file=/cdrom/preseed.cfg --- quiet\n')

    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base)
        self.hook = os.path.join(self.base, "hook.sh")
        with open(self.hook, "w") as f:
            f.write(_heredoc("9020-ruscalinux-update-menu.hook.binary"))
        binary = os.path.join(self.base, "binary")
        os.makedirs(os.path.join(binary, "boot", "grub"))
        os.makedirs(os.path.join(binary, "isolinux"))
        for name in ("ruscalinux-update.sh", "update.cfg"):
            open(os.path.join(binary, name), "w").close()
        self.grub = os.path.join(binary, "boot", "grub", "install_start.cfg")
        self.iso = os.path.join(binary, "isolinux", "install_start.cfg")
        with open(self.grub, "w") as f:
            f.write(self.GRUB)
        with open(self.iso, "w") as f:
            f.write(self.ISOLINUX)

    def _run(self):
        out = subprocess.run(["sh", self.hook], cwd=self.base, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out

    def test_entries(self):
        self._run()
        grub = _read(self.grub)
        # 14 dicembre 2026: una voce sola, «Update RuscaLinux»
        self.assertEqual(grub.count('menuentry "Update RuscaLinux" {'), 1)
        self.assertEqual(grub.count("Update RuscaLinux"), 1)
        voce = grub.split('menuentry "Update RuscaLinux"')[1].split("}")[0]
        self.assertIn("file=/cdrom/update.cfg", voce)
        self.assertNotIn("rusca.update", voce)
        self.assertNotIn("preseed.cfg", voce)
        self.assertNotIn("nvidia", voce)
        # la voce dell'installazione resta com'era, e predefinita
        self.assertIn('menuentry "Start installer" --hotkey=i {', grub)
        self.assertEqual(grub.count("file=/cdrom/preseed.cfg"), 2)
        iso = _read(self.iso)
        self.assertIn("label ruscalinux-update\n\tmenu label Update RuscaLinux\n", iso)
        self.assertEqual(iso.count("Update RuscaLinux"), 1)
        self.assertEqual(iso.count("menu default"), 1)
        self.assertEqual(iso.count("file=/cdrom/update.cfg"), 1)
        self.assertNotIn("rusca.update", iso)

    def test_twice(self):
        self._run()
        first = (_read(self.grub), _read(self.iso))
        self._run()
        self.assertEqual((_read(self.grub), _read(self.iso)), first)


class PreseedTest(unittest.TestCase):
    def test_update_cfg(self):
        text = _heredoc("includes.binary/update.cfg")
        self.assertIn("d-i partman/early_command string sh /cdrom/ruscalinux-update.sh", text)
        for word in ("partman-auto", "partman/confirm", "late_command", "grub-installer",
                     "pkgsel", "partman/choose_partition"):
            self.assertNotIn(word, text)

    def test_files_copied(self):
        text = _read(CUSTOM)
        for name in ("ruscalinux-update.sh", "ruscalinux-update.templates", "ruscalinux-update.keep"):
            self.assertIn(name, text)
            self.assertTrue(os.path.isfile(os.path.join(REPO, "local", "update", name)))


class PostinstallTest(unittest.TestCase):
    """ruscalinux-postinstall.sh --update: solo le parti sicure."""

    def setUp(self):
        text = _read(CUSTOM)
        m = re.search(r"cat <<'POSTINSTALL' > [^\n]*\n(.*?)\nPOSTINSTALL\n", text, re.S)
        self.script = m.group(1)

    def test_syntax(self):
        out = subprocess.run(["sh", "-n", "-c", self.script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)

    def test_update_mode(self):
        block = re.search(r'if \[ "\$MODO" = "aggiornamento" \]; then(.*?)\nfi\n', self.script, re.S).group(1)
        for step in ("pacchetti_live", "tema_e_initramfs", "grub_aggiorna", "apt_spento", "residui_live",
                     "uefi_ordine", "driver"):
            self.assertIn(step, block)
        self.assertLess(block.index("pacchetti_live"), block.index("tema_e_initramfs"))
        for step in ("nome_computer", "utente_provvisorio_e_lingua", "accesso_automatico"):
            self.assertNotIn(step, block)
        self.assertIn("exit 0", block)
        # userdel solo dentro utente_provvisorio_e_lingua
        body = re.search(r"^utente_provvisorio_e_lingua\(\) \{(.*?)\n\}", self.script, re.S | re.M).group(1)
        self.assertIn("userdel", body)
        code = "\n".join(l for l in self.script.splitlines() if not l.lstrip().startswith("#"))
        self.assertEqual(code.count("userdel"), 1)

    def test_install_mode_unchanged(self):
        tail = self.script.split('    exit 0\nfi\n')[-1]
        order = ["pacchetti_live", "tema_e_initramfs", "nome_computer", "utente_provvisorio_e_lingua", "accesso_automatico",
                 "grub_aggiorna", "apt_spento", "residui_live", "uefi_ordine", "driver"]
        pos = [tail.index("\n" + name + "\n") for name in order]
        self.assertEqual(pos, sorted(pos))


    def test_live_packages(self):
        # 14 dicembre 2026: live-boot restava sul sistema installato
        body = re.search(r"^pacchetti_live\(\) \{.*?\n\}", self.script, re.S | re.M).group(0)
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base)
        for name, code in (
            ("dpkg-query", '#!/bin/sh\ncase "$4" in live-boot|live-config|live-config-systemd) printf "install ok installed" ;; *) exit 1 ;; esac\n'),
            ("dpkg", '#!/bin/sh\necho "dpkg $*" >> "%s/chiamate"\n[ -z "$RIFIUTA" ]\n' % base),
        ):
            path = os.path.join(base, name)
            with open(path, "w") as f:
                f.write(code)
            os.chmod(path, 0o755)
        env = dict(os.environ, PATH=base + ":" + os.environ["PATH"])
        out = subprocess.run(["sh", "-c", body + "\npacchetti_live"], env=env, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(_read(os.path.join(base, "chiamate")).strip(),
                         "dpkg --purge live-config-systemd live-config live-boot")
        self.assertIn("tolti", out.stdout)
        env["RIFIUTA"] = "1"
        out = subprocess.run(["sh", "-ec", body + "\npacchetti_live"], env=env, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("non tolti", out.stdout)
        self.assertNotIn("apt-get", body)


class BuildIdTest(unittest.TestCase):
    def test_build_id(self):
        build = _read(os.path.join(REPO, "build.sh"))
        self.assertIn('-e "s|@BUILD_ID@|$BUILD_ID|g"', build)
        self.assertRegex(build, r'BUILD_ID="\$\(date -u \+%Y%m%d\.%H%M\)-')
        custom = _read(CUSTOM)
        self.assertIn("BUILD_ID=@BUILD_ID@\nID=ruscalinux", custom)
        self.assertIn("includes.binary/.disk/ruscalinux-build", custom)
        forky = _read(os.path.join(REPO, "tools", "ruscalinux-forky.sh"))
        self.assertIn("export RUSCALINUX_COMMIT RUSCALINUX_MODIFICATO", forky)


if __name__ == "__main__":
    unittest.main()
