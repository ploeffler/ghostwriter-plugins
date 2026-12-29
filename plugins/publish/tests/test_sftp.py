"""Q587 / #1329: Ziel SFTP/FTPS/rsync des Plugins publish.

Geprüft werden die Schutzregeln (Zielpfad, Host-Schlüssel, Markierung, leerer Bau), Probelauf und Veröffentlichen
sowie der Umgang mit Secrets. Übertragen wird gegen eine Attrappe: `lftp`, `rsync` und `ssh` sind kleine Skripte,
die ihre Aufrufe und die Umgebung protokollieren und vorgegebene Ausgaben liefern – kein Netz, kein echter Server.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import PLUGIN, Library, core  # noqa: E402

TARGET = PLUGIN / 'targets' / 'sftp.py'
GEHEIM = 'geheim-Passwort-123'

ATTRAPPE = '''#!{python}
"""Attrappe für lftp, rsync und ssh: protokolliert Aufruf und Umgebung, liefert vorgegebene Ausgaben."""
import json, os, sys
cfg = json.load(open({cfg!r}, encoding="utf-8"))
tool = os.path.basename(sys.argv[0])
with open({log!r}, "a", encoding="utf-8") as f:
    f.write(json.dumps({{"tool": tool, "argv": sys.argv[1:],
                         "password": os.environ.get("LFTP_PASSWORD", "")}}) + "\\n")
text = " ".join(sys.argv[1:])
if tool == "lftp" and "cls" in text:
    if ".ghostwriter-publish" in text:
        sys.exit(int(cfg.get("marker_rc", 1)))
    print(cfg.get("list", ""), end="")
    sys.exit(int(cfg.get("list_rc", 0)))
if tool == "ssh":
    print(cfg.get("ssh_out", ""), end="")
    sys.exit(int(cfg.get("ssh_rc", 0)))
print(cfg.get("out", ""), end="")
sys.exit(int(cfg.get("rc", 0)))
'''


class Attrappe:
    """Fake-Werkzeuge in einem eigenen bin-Ordner; alles landet in einem Protokoll."""

    def __init__(self, tmp):
        self.root = Path(tmp)
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.cfg = self.root / 'attrappe.json'
        self.log = self.root / 'aufrufe.jsonl'
        self.set()
        for name in ('lftp', 'rsync', 'ssh'):
            path = self.bin / name
            path.write_text(ATTRAPPE.format(python=sys.executable, cfg=str(self.cfg), log=str(self.log)),
                            encoding='utf-8')
            path.chmod(0o755)

    def set(self, **cfg):
        self.cfg.write_text(json.dumps(cfg), encoding='utf-8')

    def env(self, **extra):
        env = {'PATH': f'{self.bin}:{os.environ.get("PATH", "")}'}
        env.update({k: str(v) for k, v in extra.items()})
        return env

    def aufrufe(self):
        if not self.log.is_file():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding='utf-8').splitlines() if line.strip()]


def run_sftp(library, config, apply=False, env=None):
    payload = {'target': 'sftp', 'plugin': 'publish', 'library': str(library.root), 'config': config,
               'apply': apply, 'core_version': '2.2.0'}
    full = {'PATH': os.environ.get('PATH', '')}
    full.update(env or {})
    run = subprocess.run([sys.executable, '-E', '-s', str(TARGET)], input=json.dumps(payload),
                         capture_output=True, text=True, cwd=PLUGIN, env=full, timeout=120)
    if run.returncode:
        raise AssertionError(f'Ziel endete mit {run.returncode}: {run.stderr}')
    return json.loads(run.stdout)


class FormatTest(unittest.TestCase):
    def test_ziel_angemeldet_und_feldschema_gueltig(self):
        data = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        ziel = data['targets']['sftp']
        self.assertEqual(ziel['script'], 'targets/sftp.py')
        self.assertTrue((PLUGIN / ziel['script']).is_file())
        self.assertEqual(sorted(ziel['secrets']), ['SFTP_KEY', 'SFTP_PASSWORD'])
        self.assertTrue(set(ziel['secrets']) <= set(data['secrets']), 'Secret-Namen im Plugin angemeldet')
        fields = ziel['fields']
        Draft202012Validator.check_schema(fields)
        self.assertEqual(fields['required'], ['host', 'user', 'path'])
        self.assertEqual(fields['properties']['method']['enum'], ['sftp', 'ftps', 'rsync'])
        self.assertEqual(fields['properties']['secret']['enum'], ['SFTP_KEY', 'SFTP_PASSWORD'])
        self.assertEqual(fields['additionalProperties'], False)


class ZielTest(unittest.TestCase):
    def setUp(self):
        if not core():
            self.skipTest('Kern nicht gefunden (GHOSTWRITER_CORE)')
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = Library(self.tmp.name)
        self.attrappe = Attrappe(self.tmp.name)
        self.lib.fake_build()

    def tearDown(self):
        self.tmp.cleanup()

    def config(self, **over):
        cfg = {'host': 'ftp.beispiel.test', 'user': 'web', 'path': '/var/www/seite', 'method': 'sftp',
               'host_key': 'ftp.beispiel.test ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIKtest',
               'secret': 'SFTP_PASSWORD'}
        cfg.update(over)
        return cfg

    def lauf(self, apply=False, env=None, **over):
        return run_sftp(self.lib, self.config(**over), apply=apply,
                        env=self.attrappe.env(SFTP_PASSWORD=GEHEIM, **(env or {})))

    # --- Schutzregeln: nichts läuft, wenn die Angaben nicht sicher sind ---

    def test_zielpfad_gesperrt(self):
        for pfad in ('', '   ', '/', '~', '.', './', '//', '..', '/a', '/home/../etc', '~', '/var/www/../etc'):
            out = self.lauf(path=pfad)
            self.assertIn(out['state'], ('fehler', 'warnung'), (pfad, out))
            self.assertEqual(self.attrappe.aufrufe(), [], f'kein Werkzeug bei Pfad {pfad!r}')

    def test_zielpfad_mit_verbotenen_zeichen(self):
        for pfad in ('/var/www/se"ite', "/var/www/se'ite", '/var/www/$HOME', '/var/www/sei`te'):
            out = self.lauf(path=pfad)
            self.assertEqual(out['state'], 'fehler', (pfad, out))
            self.assertIn('Zeichen', out['message'])
        self.assertEqual(self.attrappe.aufrufe(), [])

    def test_server_und_benutzer_gegen_einschleusen(self):
        for host in ('-oProxyCommand=id', 'host;rm -rf /', 'host name', 'ho"st', 'host!x'):
            out = self.lauf(host=host)
            self.assertEqual(out['state'], 'fehler', (host, out))
            self.assertIn('Server', out['message'])
        for user in ('-l root', 'web user', 'web;id', 'we"b'):
            out = self.lauf(user=user)
            self.assertEqual(out['state'], 'fehler', (user, out))
            self.assertIn('Benutzer', out['message'])
        self.assertEqual(self.attrappe.aufrufe(), [], 'kein Werkzeug bei verdächtigen Angaben')

    def test_lesefehler_ist_rot_und_loescht_nichts(self):
        self.attrappe.set(ssh_rc=255, ssh_out='Permission denied (publickey).')
        out = self.lauf(method='rsync', secret='SFTP_KEY',
                        env={'SFTP_KEY': '-----BEGIN OPENSSH PRIVATE KEY-----\nabc\n'})
        self.assertEqual(out['state'], 'fehler', out)
        self.assertIn('nicht lesbar', out['message'])
        self.assertEqual([a for a in self.attrappe.aufrufe() if a['tool'] == 'rsync'], [],
                         'ohne lesbaren Ordner wird nicht übertragen')

    def test_lftp_550_ohne_no_such_file_ist_rot(self):
        self.attrappe.set(marker_rc=1, list_rc=1, list='550 Permission denied')
        out = self.lauf(apply=True)
        self.assertEqual(out['state'], 'fehler', out)
        self.assertIn('nicht lesbar', out['message'])
        self.assertEqual([a for a in self.attrappe.aufrufe() if 'mirror' in ' '.join(a['argv'])], [])

    def test_host_schluessel_pflicht(self):
        out = self.lauf(host_key='')
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('Host-Schlüssel', out['message'])
        self.assertEqual(self.attrappe.aufrufe(), [], 'ohne Host-Schlüssel wird nicht verbunden')

    def test_fingerabdruck_reicht_nicht(self):
        out = self.lauf(host_key='SHA256:abcdefghijklmnop')
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('known_hosts', out['message'])

    def test_ohne_secret(self):
        out = run_sftp(self.lib, self.config(), env=self.attrappe.env())
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('SFTP_KEY', out['message'])
        self.assertEqual(self.attrappe.aufrufe(), [])

    def test_ftps_braucht_passwort(self):
        out = self.lauf(method='ftps', secret='SFTP_KEY')
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('SFTP_PASSWORD', out['message'])
        self.assertEqual(self.attrappe.aufrufe(), [])

    def test_rsync_braucht_schluessel(self):
        out = self.lauf(method='rsync', secret='SFTP_PASSWORD')
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('SFTP_KEY', out['message'])
        self.assertEqual(self.attrappe.aufrufe(), [])

    def test_unbekanntes_verfahren(self):
        out = self.lauf(method='smtp')
        self.assertEqual(out['state'], 'fehler')
        self.assertIn('Verfahren', out['message'])

    def test_ohne_freigabe_kein_bau(self):
        self.lib.fake_build(publish=False, reason='public.site ist nicht eingeschaltet')
        out = self.lauf()
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('public.site', out['message'])
        self.assertEqual(self.attrappe.aufrufe(), [], 'ohne Freigabe wird nichts übertragen')

    # --- Probelauf und Veröffentlichen ---

    def test_probelauf_zeigt_was_kaeme(self):
        self.attrappe.set(marker_rc=0, out='mkfile seite/index.html\nrm alt.html')
        out = self.lauf(apply=False)
        self.assertEqual(out['state'], 'ok', out)
        self.assertIn('Probelauf', out['message'])
        self.assertIn('nichts übertragen', out['message'])
        mirror = [a for a in self.attrappe.aufrufe() if a['tool'] == 'lftp' and 'mirror' in ' '.join(a['argv'])]
        self.assertEqual(len(mirror), 1)
        self.assertIn('--dry-run', ' '.join(mirror[0]['argv']), 'Probelauf schiebt nichts')
        self.assertIn('--delete', ' '.join(mirror[0]['argv']))
        self.assertNotIn(GEHEIM, ' '.join(mirror[0]['argv']), 'kein Passwort in der Befehlszeile')
        self.assertEqual(mirror[0]['password'], GEHEIM, 'Passwort nur über die Umgebung')

    def test_veroeffentlichen_mit_markierung(self):
        self.attrappe.set(marker_rc=0, out='rm alt.html')
        out = self.lauf(apply=True)
        self.assertEqual(out['state'], 'ok', out)
        self.assertIn('übertragen', out['message'])
        self.assertIn('1 gelöscht', out['message'])
        mirror = [a for a in self.attrappe.aufrufe() if 'mirror' in ' '.join(a['argv'])]
        self.assertIn('--delete', ' '.join(mirror[0]['argv']))
        self.assertNotIn('--dry-run', ' '.join(mirror[0]['argv']))

    def test_fremder_ordner_wird_nicht_geloescht(self):
        self.attrappe.set(marker_rc=1, list='fremd.html\nanderes/')
        out = self.lauf(apply=True)
        self.assertEqual(out['state'], 'fehler', out)
        self.assertIn('Markierung', out['message'])
        self.assertEqual([a for a in self.attrappe.aufrufe() if 'mirror' in ' '.join(a['argv'])], [],
                         'ein fremder Ordner wird nicht angefasst')

    def test_fremder_ordner_im_probelauf_ist_gelb(self):
        self.attrappe.set(marker_rc=1, list='fremd.html')
        out = self.lauf(apply=False)
        self.assertEqual(out['state'], 'warnung', out)
        self.assertEqual([a for a in self.attrappe.aufrufe() if 'mirror' in ' '.join(a['argv'])], [])

    def test_leerer_ordner_wird_befuellt(self):
        self.attrappe.set(marker_rc=1, list='')
        out = self.lauf(apply=True)
        self.assertEqual(out['state'], 'ok', out)
        self.assertIn('ist leer', json.dumps(out['steps'], ensure_ascii=False))
        self.assertEqual(len([a for a in self.attrappe.aufrufe() if 'mirror' in ' '.join(a['argv'])]), 1)

    def test_fehlender_ordner_gilt_als_leer(self):
        self.attrappe.set(marker_rc=1, list_rc=2, list='no such file or directory')
        out = self.lauf(apply=True)
        self.assertEqual(out['state'], 'ok', out)

    def test_schluessel_datei_statt_passwort(self):
        out = run_sftp(self.lib, self.config(secret='SFTP_KEY'),
                       env=self.attrappe.env(SFTP_KEY='-----BEGIN OPENSSH PRIVATE KEY-----\nabc\n'))
        self.assertEqual(out['state'], 'ok', out)
        aufruf = ' '.join(self.attrappe.aufrufe()[0]['argv'])
        self.assertIn('IdentitiesOnly=yes', aufruf)
        self.assertIn('StrictHostKeyChecking=yes', aufruf)
        self.assertNotIn('abc', aufruf, 'der Schlüssel steht nicht in der Befehlszeile')
        self.assertEqual(self.attrappe.aufrufe()[0]['password'], '', 'kein Passwort, wenn der Schlüssel gilt')

    def test_rsync_verfahren(self):
        self.attrappe.set(ssh_out='MARKER\nDIR\n')
        out = self.lauf(method='rsync', secret='SFTP_KEY', apply=True,
                        env={'SFTP_KEY': '-----BEGIN OPENSSH PRIVATE KEY-----\nabc\n'})
        self.assertEqual(out['state'], 'ok', out)
        rsync = [a for a in self.attrappe.aufrufe() if a['tool'] == 'rsync']
        self.assertEqual(len(rsync), 1)
        self.assertIn('--delete', rsync[0]['argv'])
        self.assertIn('web@ftp.beispiel.test:/var/www/seite/', rsync[0]['argv'][-1])
        self.assertIn('StrictHostKeyChecking=yes', ' '.join(rsync[0]['argv']))
        self.assertNotIn('abc', ' '.join(rsync[0]['argv']))

    def test_rsync_probelauf(self):
        self.attrappe.set(ssh_out='MARKER\nDIR\n', out='*deleting alt.html')
        out = self.lauf(method='rsync', secret='SFTP_KEY', apply=False,
                        env={'SFTP_KEY': '-----BEGIN OPENSSH PRIVATE KEY-----\nabc\n'})
        self.assertEqual(out['state'], 'ok', out)
        rsync = [a for a in self.attrappe.aufrufe() if a['tool'] == 'rsync']
        self.assertIn('--dry-run', rsync[0]['argv'])
        self.assertIn('Probelauf', out['message'])
        self.assertIn('1 gelöscht', out['message'])

    def test_fehlschlag_der_uebertragung_ist_rot(self):
        self.attrappe.set(marker_rc=0, rc=4, out='Verbindung abgelehnt')
        out = self.lauf(apply=True)
        self.assertEqual(out['state'], 'fehler', out)
        self.assertIn('Verbindung abgelehnt', out['message'])

    def test_secret_nie_in_der_ausgabe(self):
        self.attrappe.set(marker_rc=0, out=f'mkfile {GEHEIM}')
        out = self.lauf(apply=True)
        self.assertNotIn(GEHEIM, json.dumps(out, ensure_ascii=False))

    def test_ftps_prueft_zertifikat(self):
        out = self.lauf(method='ftps', port=21, host_key='')
        self.assertEqual(out['state'], 'ok', out)
        befehl = ' '.join(self.attrappe.aufrufe()[0]['argv'])
        self.assertIn('ftp://ftp.beispiel.test:21', befehl, 'Port 21 = FTP mit erzwungenem TLS, nicht implizites FTPS')
        self.assertNotIn('ftps://', befehl)
        self.assertIn('set ssl:verify-certificate yes', befehl)
        self.assertIn('set ssl:check-hostname yes', befehl)
        self.assertIn('set ftp:ssl-force true', befehl)

    def test_ftps_990_nutzt_implizites_tls(self):
        self.attrappe.set(marker_rc=0)
        out = self.lauf(method='ftps', port=990, host_key='')
        self.assertEqual(out['state'], 'ok', out)
        self.assertIn('ftps://ftp.beispiel.test:990', ' '.join(self.attrappe.aufrufe()[0]['argv']))

    def test_passwort_geht_nur_ueber_die_umgebung(self):
        self.attrappe.set(marker_rc=0)
        out = self.lauf(apply=True)
        self.assertEqual(out['state'], 'ok', out)
        befehl = ' '.join(self.attrappe.aufrufe()[0]['argv'])
        self.assertIn('open --env-password -u web', befehl, 'lftp liest LFTP_PASSWORD nur mit --env-password')
        self.assertNotIn(GEHEIM, befehl)
        self.assertEqual(self.attrappe.aufrufe()[0]['password'], GEHEIM)

    def test_known_hosts_datei_mit_port(self):
        self.attrappe.set(marker_rc=0)
        out = self.lauf(apply=True, port=2222)
        self.assertEqual(out['state'], 'ok', out)
        befehl = ' '.join(self.attrappe.aufrufe()[0]['argv'])
        self.assertIn('UserKnownHostsFile=', befehl)
        self.assertNotIn('UserKnownHostsFile=ftp.beispiel.test', befehl, 'kein Eintrag als Dateipfad')

    def test_sftp_prueft_host_schluessel(self):
        self.attrappe.set(marker_rc=0)
        out = self.lauf(apply=True)
        self.assertEqual(out['state'], 'ok', out)
        befehl = ' '.join(self.attrappe.aufrufe()[0]['argv'])
        self.assertIn('StrictHostKeyChecking=yes', befehl)
        self.assertIn('UserKnownHostsFile=', befehl)


if __name__ == '__main__':
    unittest.main()
