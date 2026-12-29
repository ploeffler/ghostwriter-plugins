"""Q587 / #1329: Ziel SFTP/FTPS/rsync gegen echte Werkzeuge (lokaler sshd).

Kein Netz: ein eigener `sshd` auf 127.0.0.1 mit hohem Port, Wegwerf-Schlüssel und eigenem Zielordner. Geprüft wird,
was eine Attrappe nicht zeigen kann – Anmeldung mit Schlüssel, Host-Schlüssel-Prüfung, Auflistung mit versteckten
Dateien, Löschen im eigenen Ordner und Abbruch bei einem fremden Ordner. Fehlen `sshd`, `lftp`, `rsync` oder
`ssh-keygen`, werden die Tests übersprungen (mit Grund).
"""
import os
import pwd
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import Library, core  # noqa: E402
from test_sftp import run_sftp  # noqa: E402

SSHD = shutil.which('sshd') or ('/usr/sbin/sshd' if Path('/usr/sbin/sshd').is_file() else None)
SFTP_SERVER = next((p for p in ('/usr/lib/openssh/sftp-server', '/usr/libexec/openssh/sftp-server',
                                '/usr/libexec/sftp-server') if Path(p).is_file()), None)
WERKZEUGE = [w for w in (SSHD, SFTP_SERVER, shutil.which('lftp'), shutil.which('rsync'), shutil.which('ssh'),
                         shutil.which('ssh-keygen'), shutil.which('ssh-keyscan')) if w]
FEHLT = len(WERKZEUGE) != 7


def freier_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@unittest.skipIf(FEHLT, 'sshd, sftp-server, lftp, rsync, ssh, ssh-keygen oder ssh-keyscan fehlt')
class EchtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.port = freier_port()
        cls.user = pwd.getpwuid(os.getuid()).pw_name
        for name in ('hostkey', 'clientkey', 'fremdkey'):
            subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(cls.root / name)],
                           check=True)
        shutil.copy2(cls.root / 'clientkey.pub', cls.root / 'authorized_keys')
        os.chmod(cls.root / 'authorized_keys', 0o600)
        os.chmod(cls.root / 'clientkey', 0o600)
        (cls.root / 'sshd_config').write_text(f"""Port {cls.port}
ListenAddress 127.0.0.1
HostKey {cls.root / 'hostkey'}
PidFile {cls.root / 'sshd.pid'}
AuthorizedKeysFile {cls.root / 'authorized_keys'}
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
UsePAM no
StrictModes no
Subsystem sftp {SFTP_SERVER}
LogLevel ERROR
""", encoding='utf-8')
        cls.log = cls.root / 'sshd.log'
        run = subprocess.run([SSHD, '-f', str(cls.root / 'sshd_config'), '-E', str(cls.log)],
                             capture_output=True, text=True)
        if run.returncode:
            raise unittest.SkipTest(f'sshd startet nicht: {run.stderr.strip()}')
        cls.warte()
        scan = subprocess.run(['ssh-keyscan', '-p', str(cls.port), '-t', 'ed25519', '127.0.0.1'],
                              capture_output=True, text=True)
        cls.host_key = next((z for z in scan.stdout.splitlines() if z and not z.startswith('#')), '')
        cls.lib = Library(cls.tmp.name)
        cls.lib.fake_build()

    @classmethod
    def warte(cls):
        for _ in range(100):
            with socket.socket() as s:
                if s.connect_ex(('127.0.0.1', cls.port)) == 0:
                    return
            time.sleep(0.1)
        raise unittest.SkipTest('sshd nimmt keine Verbindung an')

    @classmethod
    def tearDownClass(cls):
        pid = cls.root / 'sshd.pid'
        if pid.is_file():
            try:
                os.kill(int(pid.read_text().strip()), 15)
            except (OSError, ValueError):
                pass
        cls.tmp.cleanup()

    def setUp(self):
        if not core():
            self.skipTest('Kern nicht gefunden (GHOSTWRITER_CORE)')
        self.ziel = Path(self.tmp.name) / f'ziel-{self._testMethodName}'
        self.ziel.mkdir()

    def config(self, **over):
        cfg = {'host': '127.0.0.1', 'port': self.port, 'user': self.user, 'path': str(self.ziel),
               'method': 'sftp', 'host_key': self.host_key, 'secret': 'SFTP_KEY'}
        cfg.update(over)
        return cfg

    def lauf(self, apply=True, keyfile='clientkey', **over):
        key = (self.root / keyfile).read_text(encoding='utf-8')
        return run_sftp(self.lib, self.config(**over), apply=apply, env={'SFTP_KEY': key})

    def fremdschluessel(self):
        """Host-Schlüssel eines anderen Servers: die Prüfung muss scheitern."""
        scan = subprocess.run(['ssh-keyscan', '-p', str(self.port), '-t', 'ed25519', '127.0.0.1'],
                              capture_output=True, text=True)
        zeile = next(z for z in scan.stdout.splitlines() if z and not z.startswith('#'))
        fremd = subprocess.run(['ssh-keygen', '-y', '-f', str(self.root / 'fremdkey')],
                               capture_output=True, text=True).stdout.split()
        return f"{zeile.split()[0]} {fremd[0]} {fremd[1]}"

    # --- SFTP mit echtem sshd ---

    def test_sftp_leerer_ordner_wird_befuellt(self):
        out = self.lauf()
        self.assertEqual(out['state'], 'ok', out)
        self.assertTrue((self.ziel / 'index.html').is_file())
        self.assertTrue((self.ziel / '.ghostwriter-publish').is_file())

    def test_sftp_zweiter_lauf_entfernt_alte_datei(self):
        self.assertEqual(self.lauf()['state'], 'ok')
        (self.ziel / 'alt.html').write_text('alt', encoding='utf-8')
        out = self.lauf()
        self.assertEqual(out['state'], 'ok', out)
        self.assertFalse((self.ziel / 'alt.html').exists(), 'nicht mehr gebaute Datei wird entfernt')
        self.assertIn('gelöscht', out['message'])

    def test_sftp_fremder_ordner_mit_htaccess_bleibt_unberuehrt(self):
        (self.ziel / '.htaccess').write_text('fremd', encoding='utf-8')
        out = self.lauf()
        self.assertEqual(out['state'], 'fehler', out)
        self.assertIn('Markierung', out['message'])
        self.assertEqual(sorted(p.name for p in self.ziel.iterdir()), ['.htaccess'], 'nichts angefasst')

    def test_sftp_probelauf_aendert_nichts(self):
        out = self.lauf(apply=False)
        self.assertEqual(out['state'], 'ok', out)
        self.assertIn('Probelauf', out['message'])
        self.assertEqual(list(self.ziel.iterdir()), [])

    def test_sftp_falscher_host_schluessel_ist_rot(self):
        out = self.lauf(host_key=self.fremdschluessel())
        self.assertEqual(out['state'], 'fehler', out)
        self.assertIn('nicht lesbar', out['message'])
        self.assertEqual(list(self.ziel.iterdir()), [])

    def test_sftp_unbekannter_ordner_ist_leer(self):
        self.ziel.rmdir()
        out = self.lauf()
        self.assertEqual(out['state'], 'ok', out)
        self.assertTrue((self.ziel / 'index.html').is_file(), 'fehlender Ordner wird angelegt')

    # --- rsync über SSH mit echtem sshd ---

    def test_rsync_leerer_ordner_und_zweiter_lauf(self):
        out = self.lauf(method='rsync')
        self.assertEqual(out['state'], 'ok', out)
        self.assertTrue((self.ziel / 'index.html').is_file())
        (self.ziel / 'alt.html').write_text('alt', encoding='utf-8')
        out = self.lauf(method='rsync')
        self.assertEqual(out['state'], 'ok', out)
        self.assertFalse((self.ziel / 'alt.html').exists())

    def test_rsync_fremder_ordner_bleibt_unberuehrt(self):
        (self.ziel / '.htaccess').write_text('fremd', encoding='utf-8')
        out = self.lauf(method='rsync')
        self.assertEqual(out['state'], 'fehler', out)
        self.assertEqual(sorted(p.name for p in self.ziel.iterdir()), ['.htaccess'])

    def test_rsync_falscher_host_schluessel_ist_rot(self):
        out = self.lauf(method='rsync', host_key=self.fremdschluessel())
        self.assertEqual(out['state'], 'fehler', out)
        self.assertEqual(list(self.ziel.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
