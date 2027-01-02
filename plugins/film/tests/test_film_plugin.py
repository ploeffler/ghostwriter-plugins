"""Plugin film: Format nach der Prüfung des Kerns, erzeugte Hülle."""
import unittest
from pathlib import Path

import check_plugins

PLUGIN = Path(__file__).resolve().parent.parent


@unittest.skipUnless(check_plugins.core_dir(), 'Kern (ploeffler/GhostWriter) nicht gefunden: GHOSTWRITER_CORE setzen')
class FilmPluginTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(check_plugins.check([PLUGIN]), {'film': []})

    def test_skill(self):
        text = check_plugins.skill(PLUGIN)
        self.assertTrue(text.startswith('---\nname: plugin-film\n'))
        self.assertIn('Startet bei Befehl Film (FI)', text)
        self.assertIn('Kein bezahlter Aufruf ohne ausdrückliche Bestätigung', text)


class ScriptsDocumentedTest(unittest.TestCase):
    def test_anleitung_nennt_die_skripte(self):
        anleitung = (PLUGIN / 'ANLEITUNG.md').read_text(encoding='utf-8')
        for name in ('film_tools.py', 'film_qa.py', 'anime_export.py'):
            self.assertTrue((PLUGIN / 'scripts' / name).is_file())
            self.assertIn(name, anleitung)
        for cmd in ('init', 'check', 'status', 'budget', 'gate', 'record', 'enqueued', 'state', 'preflight', 'cutplan', 'connection'):
            self.assertIn(f'film_tools.py {cmd}', (PLUGIN / 'scripts' / 'film_tools.py').read_text(encoding='utf-8'))
        for cmd in ('list', 'export', 'verify'):
            self.assertIn(f'anime_export.py <buch> {cmd}', anleitung)

    def test_vorlagen_vorhanden(self):
        for name in ('film.yml', 'budget.yml', 'vorpruefung.yml', 'prompt-vorlagen.md', 'uebergabe.md', 'lernprotokoll.md'):
            self.assertTrue((PLUGIN / 'templates' / name).is_file(), name)


if __name__ == '__main__':
    unittest.main()
