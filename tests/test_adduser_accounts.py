# RuscaLinux — test della creazione utente da gnome-initial-setup — GPL-3.0-or-later
# python3 -m unittest tests/test_adduser_accounts.py   (dalla radice del repository)
#
# accounts-daemon gira con ProtectSystem=strict; adduser (>= 3.157) scrive
# in /var/lib/adduser e /run/adduser. steps/30-custom.sh deve aprire quei
# due percorsi in scrittura con un drop-in e crearli al boot con tmpfiles,
# altrimenti g-i-s fallisce con «Failed to run adduser: ... code 30».

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = os.path.join(ROOT, "steps", "30-custom.sh")


def _heredoc(text, target):
    """Il contenuto del «cat <<'EOF' > <target>» di 30-custom.sh."""
    m = re.search(r"cat <<'EOF' > " + re.escape(target) + r"\n(.*?)\nEOF\n", text, re.S)
    return m.group(1) if m else None


class AdduserPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(STEP, encoding="utf-8") as f:
            cls.text = f.read()

    def test_drop_in(self):
        body = _heredoc(self.text, ".work/config/includes.chroot_after_packages/etc/systemd/"
                                   "system/accounts-daemon.service.d/ruscalinux-adduser.conf")
        self.assertIsNotNone(body)
        self.assertIn("[Service]", body)
        line = next(l for l in body.splitlines() if l.startswith("ReadWritePaths="))
        paths = line.split("=", 1)[1].split()
        self.assertEqual(sorted(paths), ["-/run/adduser", "-/var/lib/adduser"])

    def test_tmpfiles(self):
        body = _heredoc(self.text, ".work/config/includes.chroot_after_packages/usr/lib/"
                                   "tmpfiles.d/ruscalinux-adduser.conf")
        self.assertIsNotNone(body)
        rows = [l.split() for l in body.splitlines() if l and not l.startswith("#")]
        self.assertIn(["d", "/var/lib/adduser", "0755", "root", "root", "-"], rows)
        self.assertIn(["f", "/run/adduser", "0644", "root", "root", "-"], rows)


if __name__ == "__main__":
    unittest.main()
