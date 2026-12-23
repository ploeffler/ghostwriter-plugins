"""Plugin figuren: Stammbaum/Beziehungsnetz reicht Ansicht, Filter und Bildauftrag an den Kern weiter (#645, #1500)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'stammbaum.py'


class StammbaumPluginTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.book = Path(tmp.name) / 'buch'
        (self.book / 'scripts').mkdir(parents=True)
        (self.book / 'ghostwriter.yml').write_text('project:\n  title: Test\n', encoding='utf-8')

    def core(self, body):
        (self.book / 'scripts' / 'family_tree.py').write_text(body, encoding='utf-8')

    def call(self, *args, env=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                              env={**os.environ, **(env or {})}, timeout=60)

    def test_reicht_ansicht_filter_und_bildauftrag_weiter(self):
        self.core('import json, sys\ndef main(argv=None):\n    print(json.dumps(argv or sys.argv[1:]))\n')
        done = self.call(str(self.book), '--view', 'network', '--chapter', 'ch-01', '--from', '1944',
                        '--to', '1945', '--format', 'png', '--image', 'mat-nachwort',
                        '--caption', 'Beziehungen', '--text')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), [
            str(self.book), '--view', 'network', '--format', 'png', '--chapter', 'ch-01',
            '--from', '1944', '--to', '1945', '--image', 'mat-nachwort', '--caption', 'Beziehungen', '--text'])

    def test_ohne_kernskript_klare_meldung(self):
        done = self.call(str(self.book), '--view', 'network')
        self.assertNotEqual(done.returncode, 0)
        self.assertIn('Kernskript fehlt', done.stderr)

    def test_gw_book_als_vorgabe(self):
        self.core('import json, sys\ndef main(argv=None):\n    print(json.dumps(argv or sys.argv[1:]))\n')
        done = self.call('--view', 'network', env={'GW_BOOK': str(self.book)})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)[:3], [str(self.book), '--view', 'network'])

    def test_ohne_buch_klare_meldung(self):
        done = self.call('--view', 'network', env={'GW_BOOK': ''})
        self.assertNotEqual(done.returncode, 0)
        self.assertIn('Buchordner fehlt', done.stderr)


if __name__ == '__main__':
    unittest.main()
