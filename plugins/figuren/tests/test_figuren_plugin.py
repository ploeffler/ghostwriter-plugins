"""Plugin figuren: Format nach der Prüfung des Kerns, Hülle, Rückfall."""
import ast
import unittest
from pathlib import Path

import yaml

import check_plugins

PLUGIN = Path(__file__).resolve().parent.parent


@unittest.skipUnless(check_plugins.core_dir(), 'Kern (ploeffler/GhostWriter) nicht gefunden: GHOSTWRITER_CORE setzen')
class FigurenPluginTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(check_plugins.check([PLUGIN]), {'figuren': []})

    def test_skill(self):
        text = check_plugins.skill(PLUGIN)
        self.assertTrue(text.startswith('---\nname: plugin-figuren\n'))
        self.assertIn('Figurenbild', text)
        self.assertIn('Figurengespräch', text)
        self.assertIn('Kein bezahlter Aufruf ohne ausdrückliche Bestätigung', text)

    def test_umzug_passt_zum_kern(self):
        """Das Plugin übernimmt genau die Kernfunktion, die der Kern beim Update einschaltet (`plugins.migrate`)."""
        manifest = yaml.safe_load((check_plugins.core_dir() / 'ghostwriter-manifest.yml').read_text(encoding='utf-8'))
        migrate = manifest['plugins']['migrate']['figuren']
        plugin = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertEqual(migrate['plugin'], plugin['name'])
        self.assertIn(migrate['plugin'], plugin['replaces'] + [plugin['name']])
        self.assertEqual(plugin['replaces'], ['figuren'])
        for pattern in migrate['uses']:
            self.assertTrue(any(pattern == root or pattern.startswith(root) for root in plugin['data_roots']), pattern)


class SerienwissenTest(unittest.TestCase):
    """Serienwissen als Wissensgrundlage (#1627): Anleitung und plugin.yml nennen die Kernquelle und den Spoilerschutz."""

    def test_anleitung_nennt_kernskript_und_spoilerschutz(self):
        text = (PLUGIN / 'ANLEITUNG.md').read_text(encoding='utf-8')
        self.assertIn('scripts/series_knowledge.py', text)
        self.assertIn('Spoilerschutz', text)
        self.assertIn('Serienwissen', text)
        self.assertIn('fremdes Sachbuch', text)

    def test_plugin_meldet_die_faehigkeit(self):
        plugin = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertIn('serienwissen', plugin['capabilities']['chat'])
        self.assertIn('Serienwissen', plugin['description']['de'])
        self.assertIn('series knowledge', plugin['description']['en'])
        self.assertIn('1.9.25', (PLUGIN / 'ANLEITUNG.md').read_text(encoding='utf-8'))


class RueckfallTest(unittest.TestCase):
    """Ohne Plugin gilt der Kern: das Plugin-Skript darf nichts aus dem Kern brauchen und der Kern nichts vom Plugin."""
    def test_skript_ohne_kernimport(self):
        tree = ast.parse((PLUGIN / 'scripts' / 'figurenbild.py').read_text(encoding='utf-8'))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split('.')[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or '').split('.')[0])
        stdlib = {'argparse', 'datetime', 'hashlib', 'json', 'shutil', 'sys', 'pathlib', 're'}
        self.assertEqual(names - stdlib, {'yaml'})

    def test_anleitung_nennt_skript_und_kernskripte(self):
        anleitung = (PLUGIN / 'ANLEITUNG.md').read_text(encoding='utf-8')
        self.assertIn('figurenbild.py', anleitung)
        for kern in ('characters.py . profile', 'characters.py . interview', 'characters.py . update'):
            self.assertIn(kern, anleitung)
        for cmd in ('stil', 'prompt', 'variante', 'waehlen', 'liste', 'pruefen'):
            self.assertIn(f'figurenbild.py <buch> {cmd}', anleitung)

    def test_schemas_vorhanden(self):
        import json
        for name in ('image-style.schema.json', 'figure-images.schema.json'):
            json.loads((PLUGIN / 'schemas' / name).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
