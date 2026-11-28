"""Beispiel-Plugin „hello“: Format nach der Prüfung des Kerns, erzeugte Hülle."""
import unittest
from pathlib import Path

import check_plugins

PLUGIN = Path(__file__).resolve().parent.parent


@unittest.skipUnless(check_plugins.core_dir(), 'Kern (ploeffler/GhostWriter) nicht gefunden: GHOSTWRITER_CORE setzen')
class HelloTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(check_plugins.check([PLUGIN]), {'hello': []})

    def test_skill(self):
        text = check_plugins.skill(PLUGIN)
        self.assertTrue(text.startswith('---\nname: plugin-hello\n'))
        self.assertIn('Startet bei Befehl Hallo (HA).', text)
        self.assertIn('Nichts am Manuskript ändern', text)


if __name__ == '__main__':
    unittest.main()
