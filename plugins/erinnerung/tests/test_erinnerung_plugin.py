"""Plugin erinnerung: Format nach der Prüfung des Kerns, erzeugte Hülle, Anleitung und Dateien."""
import unittest
from pathlib import Path

import yaml

import check_plugins

PLUGIN = Path(__file__).resolve().parent.parent


@unittest.skipUnless(check_plugins.core_dir(), 'Kern (ploeffler/GhostWriter) nicht gefunden: GHOSTWRITER_CORE setzen')
class ErinnerungPluginTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(check_plugins.check([PLUGIN]), {'erinnerung': []})

    def test_skill(self):
        text = check_plugins.skill(PLUGIN)
        self.assertTrue(text.startswith('---\nname: plugin-erinnerung\n'))
        self.assertIn('Anekdote erfassen (AN)', text)
        self.assertIn('Nur Eigentümer und Bearbeiter', text)
        self.assertIn('Material einbringen (ME)', text)


class DateienTest(unittest.TestCase):
    def test_uebernimmt_anekdoten_und_material_mit_daten_am_platz(self):
        data = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertEqual(data['replaces'], ['anekdoten', 'material'])
        self.assertEqual(data['data_roots'], ['anekdoten/', 'quellen/'])
        self.assertEqual(data['data_levels'], ['book', 'series'])
        self.assertEqual({c['short'] for c in data['commands']}, {'AN', 'ME'})

    def test_anleitung_nennt_das_skript_und_alle_befehle(self):
        anleitung = (PLUGIN / 'ANLEITUNG.md').read_text(encoding='utf-8')
        self.assertTrue((PLUGIN / 'scripts' / 'anekdoten.py').is_file())
        self.assertIn('anekdoten.py', anleitung)
        for cmd in ('add', 'list', 'show', 'suggest', 'plan', 'use', 'check'):
            self.assertIn(f'`{cmd}`', anleitung)

    def test_anleitung_nennt_material_und_die_grenzen(self):
        anleitung = (PLUGIN / 'ANLEITUNG.md').read_text(encoding='utf-8')
        self.assertTrue((PLUGIN / 'scripts' / 'material.py').is_file())
        self.assertIn('material.py', anleitung)
        for cmd in ('add', 'prepare', 'mark', 'list'):
            self.assertIn(f'material.py . {cmd}', anleitung)
        self.assertIn('Niemanden am Gesicht erkennen', anleitung)
        self.assertIn('nie amtliche Dokumente an externe Dienste', anleitung)

    def test_material_ohne_kernimport_und_ohne_colorieren(self):
        text = (PLUGIN / 'scripts' / 'material.py').read_text(encoding='utf-8')
        self.assertNotIn('import colorize', text)
        self.assertNotIn('import plugins', text)

    def test_schemas_im_plugin(self):
        self.assertTrue((PLUGIN / 'schemas' / 'anecdote.schema.json').is_file())
        self.assertTrue((PLUGIN / 'schemas' / 'material.schema.json').is_file())


if __name__ == '__main__':
    unittest.main()
