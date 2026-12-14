"""Plugin fal: Format nach der Prüfung des Kerns, Hülle, Pflichtinhalte."""
import re
import unittest
from pathlib import Path

import yaml

import check_plugins

PLUGIN = Path(__file__).resolve().parent.parent
ROOT = PLUGIN.parent.parent


@unittest.skipUnless(check_plugins.core_dir(), 'Kern (ploeffler/GhostWriter) nicht gefunden: GHOSTWRITER_CORE setzen')
class FalPluginTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(check_plugins.check([PLUGIN]), {'fal': []})

    def test_skill(self):
        text = check_plugins.skill(PLUGIN)
        self.assertTrue(text.startswith('---\nname: plugin-fal\n'))
        self.assertIn('Startet bei Befehl fal (FA)', text)
        self.assertIn('Kein bezahlter Aufruf ohne ausdrückliche Bestätigung', text)
        self.assertIn('queue.fal.run', text)


class ManifestTest(unittest.TestCase):
    def test_nur_anleitung_ohne_schluessel(self):
        data = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertEqual(data['name'], PLUGIN.name)
        self.assertEqual(data['kinds'], ['instructions'])
        self.assertEqual(data.get('secrets') or [], [])
        self.assertNotIn('network', data.get('capabilities') or {})
        self.assertEqual([c.get('short') for c in data['commands']], ['FA'])


class AnleitungTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (PLUGIN / 'ANLEITUNG.md').read_text(encoding='utf-8')

    def test_stolpersteine(self):
        for phrase in ('422', 'images_data_url', '.safetensors', 'request_id',
                       '20 Referenzbilder', 'Sitzung', 'Authorization', 'queue.fal.run'):
            self.assertIn(phrase, self.text)

    def test_arbeitsregeln(self):
        for phrase in ('Kein bezahlter Aufruf ohne ausdrückliche Bestätigung',
                       'Vor jedem Generieren', 'Kosten', 'Löschen',
                       'Nichts nachbauen', 'vorbereiten', 'Pull Request erstellen',
                       'ghostwriter/buch/<slug>', 'buch/<slug>', 'main'):
            self.assertIn(phrase, self.text)

    def test_kein_schluessel_im_text(self):
        self.assertNotRegex(self.text, r'(?i)fal[_-]?key\s*[:=]')
        self.assertNotRegex(self.text, r'(?i)authorization\s*:\s*key\s+[0-9a-f]{8}-')
        self.assertNotRegex(self.text, r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')


class ReadmeTest(unittest.TestCase):
    def test_beide_sprachen(self):
        de = (PLUGIN / 'README.md').read_text(encoding='utf-8')
        en = (PLUGIN / 'README.en.md').read_text(encoding='utf-8')
        for text in (de, en):
            self.assertIn('fal.ai', text)
            self.assertIn('queue.fal.run', text)
        self.assertIn('README.en.md', de)
        self.assertIn('README.md', en)

    def test_im_plugin_verzeichnis_genannt(self):
        for name in ('README.md', 'README.en.md'):
            self.assertIn('plugins/fal/', (ROOT / name).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
