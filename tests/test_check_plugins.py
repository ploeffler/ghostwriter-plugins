"""Gemeinsame Prüfung: alle Plugins im Repository bestehen die Formatprüfung des Kerns."""
import tempfile
import unittest
from pathlib import Path

import check_plugins


@unittest.skipUnless(check_plugins.core_dir(), 'Kern (ploeffler/GhostWriter) nicht gefunden: GHOSTWRITER_CORE setzen')
class CheckPluginsTest(unittest.TestCase):
    def test_all_plugins_valid(self):
        folders = check_plugins.find()
        self.assertTrue(folders)
        self.assertEqual({n: e for n, e in check_plugins.check(folders).items() if e}, {})

    def test_broken_plugin_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'kaputt'
            folder.mkdir()
            (folder / 'plugin.yml').write_text('name: kaputt\n', encoding='utf-8')
            errors = check_plugins.check([folder])['kaputt']
            self.assertIn('ANLEITUNG.md fehlt', errors)
            self.assertTrue(any('version' in e for e in errors), errors)


if __name__ == '__main__':
    unittest.main()
