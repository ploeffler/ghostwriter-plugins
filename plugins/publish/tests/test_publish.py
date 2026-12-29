"""Q586 / #1329: Hülle des Plugins publish und Ziel Website/PWA.

Geprüft werden die Schnittstelle zum Kern (plugin.yml, Felder, Secrets), die Zustände des Ziels und der Weg
bis in ein Seiten-Repo. Der Push läuft gegen ein lokales bare-Repository (`git_url`) mit dem echten
`scripts/site_publish.py` des Kerns; der Bau wird – wo nötig – durch ein Kernskript mit Attrappe ersetzt.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml
from jsonschema import Draft202012Validator

PLUGIN = Path(__file__).resolve().parents[1]
TARGET = PLUGIN / 'targets' / 'website.py'


def core():
    """Kernordner aus GHOSTWRITER_CORE oder dem Nachbarordner."""
    for candidate in (os.environ.get('GHOSTWRITER_CORE'), PLUGIN.parents[2] / 'GhostWriter'):
        if candidate and (Path(candidate) / 'scripts' / 'plugins.py').is_file():
            return Path(candidate)
    return None


def git(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], capture_output=True, text=True)


class Library:
    """Wegwerf-Bibliothek mit Kernskripten; `scripts/` kommt aus dem Kern, damit der echte Weg läuft."""

    def __init__(self, tmp):
        self.root = Path(tmp) / 'bibliothek'
        self.root.mkdir()
        self.write('ghostwriter.yml', 'title: Bibliothek\npublic:\n  site: true\n  site_repo: o/pages\n')
        (self.root / 'scripts').mkdir()
        site_publish = core()
        if site_publish:
            shutil.copy2(site_publish / 'scripts' / 'site_publish.py', self.root / 'scripts' / 'site_publish.py')

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def fake_build(self, publish=True, reason='veröffentlichbar', html='<html>Seite</html>'):
        """Kernskript mit Attrappe: schreibt index.html und site-status.json wie build_site.py."""
        self.write('scripts/build_site.py', f'''import argparse, json, pathlib
ap = argparse.ArgumentParser()
ap.add_argument('root', nargs='?', default='.')
ap.add_argument('-o', '--output', default='_site')
a = ap.parse_args()
out = pathlib.Path(a.output); out.mkdir(parents=True, exist_ok=True)
(out / 'index.html').write_text({html!r}, encoding='utf-8')
(out / 'site-status.json').write_text(json.dumps({{"publish": {publish!r}, "reason": {reason!r},
    "site_repo": "o/pages"}}), encoding='utf-8')
''')

    def install_publish(self):
        """Das echte Plugin als eingespielten Ordner; nur `tests/` bleibt draußen."""
        shutil.copytree(PLUGIN, self.root / '.ghostwriter' / 'plugins' / 'publish',
                        ignore=shutil.ignore_patterns('tests', '__pycache__'))

    def assistant(self, config):
        entry = {'enabled': True, 'config': {'targets': {'website': config}}}
        self.write('assistant.yml', yaml.safe_dump({'format': 1, 'plugins': {'publish': entry}}, allow_unicode=True))

    def folder_site(self, name='seite', files=None, publish=True, reason='veröffentlichbar'):
        """Fertiger Ordner mit `site-status.json`, wie ihn `build_site.py` hinterlässt."""
        rel = f'{name}/index.html'
        for path, text in (files or {rel: '<html>Seite</html>'}).items():
            self.write(path, text)
        self.write(f'{name}/site-status.json', json.dumps({'publish': publish, 'reason': reason,
                                                           'site_repo': 'o/pages'}))


def run_target(library, config, apply=False, env=None):
    payload = {'target': 'website', 'plugin': 'publish', 'library': str(library.root), 'config': config,
               'apply': apply, 'core_version': '2.2.0'}
    full = {'PATH': os.environ.get('PATH', '')}
    full.update(env or {})
    run = subprocess.run([sys.executable, '-E', '-s', str(TARGET)], input=json.dumps(payload),
                         capture_output=True, text=True, cwd=PLUGIN, env=full, timeout=120)
    if run.returncode:
        raise AssertionError(f'Ziel endete mit {run.returncode}: {run.stderr}')
    return json.loads(run.stdout)


class PluginFormatTest(unittest.TestCase):
    def setUp(self):
        self.core = core()
        if not self.core:
            self.skipTest('Kern nicht gefunden (GHOSTWRITER_CORE)')
        sys.path.insert(0, str(self.core / 'scripts'))
        spec = importlib.util.spec_from_file_location('gw_core_plugins', self.core / 'scripts' / 'plugins.py')
        self.plugins = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.plugins)
        self.plugins.SCHEMA = self.core / 'schemas' / 'plugin.schema.json'

    def test_format_und_ziel_angemeldet(self):
        self.assertEqual(self.plugins.check(PLUGIN, '9.9.9'), [])
        data = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertEqual(data['level'], 'library')
        self.assertIn('website', data['targets'])
        for name, ziel in data['targets'].items():
            self.assertTrue((PLUGIN / ziel['script']).is_file(), f'{name}: {ziel["script"]} fehlt')
            self.assertTrue(set(ziel['secrets']) <= set(data['secrets']), f'{name}: Secret nicht angemeldet')

    def test_ziel_bringt_feldschema_mit(self):
        data = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        fields = data['targets']['website']['fields']
        Draft202012Validator.check_schema(fields)
        self.assertIn('site_repo', fields['properties'])
        self.assertEqual(fields['properties']['secret']['enum'], ['SITE_TOKEN', 'SITE_DEPLOY_KEY'])


class ZielTest(unittest.TestCase):
    def setUp(self):
        if not core():
            self.skipTest('Kern nicht gefunden (GHOSTWRITER_CORE)')
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = Library(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ohne_seiten_repo_gelb(self):
        self.lib.write('ghostwriter.yml', 'title: Bibliothek\n')
        out = run_target(self.lib, {})
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('Seiten-Repo', out['message'])

    def test_website_aus_gelb(self):
        self.lib.write('ghostwriter.yml', 'title: Bibliothek\npublic:\n  site: false\n  site_repo: o/pages\n')
        out = run_target(self.lib, {})
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('public.site', out['message'])

    def test_ohne_schluessel_gelb_und_keine_ausgabe_des_werts(self):
        self.lib.folder_site()
        out = run_target(self.lib, {'source': 'folder', 'folder': 'seite', 'secret': 'SITE_TOKEN'})
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('SITE_TOKEN', out['message'])
        self.assertNotIn('***', out['message'])

    def test_trockenlauf_baut_und_schiebt_nicht(self):
        self.lib.fake_build()
        bare = Path(self.tmp.name) / 'pages.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True)
        out = run_target(self.lib, {'git_url': str(bare)}, env={'SITE_TOKEN': 'geheim-123'})
        self.assertEqual(out['state'], 'ok', out)
        self.assertIn('Probelauf', out['message'])
        self.assertNotIn('geheim-123', json.dumps(out))
        self.assertNotEqual(git(bare, 'rev-parse', '--verify', 'gh-pages').returncode, 0)

    def test_veroeffentlichen_schiebt_stand_und_entfernt_alte_seite(self):
        self.lib.fake_build()
        self.lib.folder_site(files={'seite/index.html': '<html>neu</html>', 'seite/alt.html': '<html>alt</html>'})
        bare = Path(self.tmp.name) / 'pages.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True)
        cfg = {'source': 'folder', 'folder': 'seite', 'git_url': str(bare), 'secret': 'SITE_TOKEN'}
        out = run_target(self.lib, cfg, apply=True, env={'SITE_TOKEN': 'geheim-123'})
        self.assertEqual(out['state'], 'ok', out)
        files = git(bare, 'ls-tree', '--name-only', 'gh-pages').stdout.split()
        # site-status.json gehört zum Stand: site_probe.py vergleicht die Seite damit (#925).
        self.assertEqual(sorted(files), ['alt.html', 'index.html', 'site-status.json'])
        (self.lib.root / 'seite' / 'alt.html').unlink()
        out = run_target(self.lib, cfg, apply=True, env={'SITE_TOKEN': 'geheim-123'})
        self.assertEqual(out['state'], 'ok', out)
        files = git(bare, 'ls-tree', '--name-only', 'gh-pages').stdout.split()
        self.assertEqual(files, ['index.html', 'site-status.json'])

    def test_secret_deploy_key_allein_geht_mit(self):
        self.lib.folder_site()
        self.lib.write('scripts/site_publish.py', '''import os, sys
sys.exit(0 if ("SITE_DEPLOY_KEY" in os.environ and "SITE_TOKEN" not in os.environ) else 6)
''')
        bare = Path(self.tmp.name) / 'pages.git'
        out = run_target(self.lib, {'source': 'folder', 'folder': 'seite', 'git_url': str(bare),
                                    'secret': 'SITE_DEPLOY_KEY'},
                         env={'SITE_TOKEN': 'a', 'SITE_DEPLOY_KEY': 'b'})
        self.assertEqual(out['state'], 'ok', out)

    def test_gewaehltes_secret_allein_geht_mit(self):
        self.lib.folder_site()
        self.lib.write('scripts/site_publish.py', '''import os, sys
sys.exit(0 if ("SITE_TOKEN" in os.environ and "SITE_DEPLOY_KEY" not in os.environ) else 6)
''')
        bare = Path(self.tmp.name) / 'pages.git'
        out = run_target(self.lib, {'source': 'folder', 'folder': 'seite', 'git_url': str(bare), 'secret': 'SITE_TOKEN'},
                         env={'SITE_TOKEN': 'a', 'SITE_DEPLOY_KEY': 'b'})
        self.assertEqual(out['state'], 'ok', out)

    def test_bau_nicht_veroeffentlichbar_ist_gelb(self):
        self.lib.fake_build(publish=False, reason='nicht veröffentlicht: public.site ist nicht eingeschaltet')
        out = run_target(self.lib, {}, env={'SITE_TOKEN': 'x'})
        self.assertEqual(out['state'], 'warnung')
        self.assertIn('public.site', out['message'])

    def test_ordner_ohne_freigabe_ist_gelb(self):
        self.lib.write('seite/index.html', '<html>Entwurf</html>')
        out = run_target(self.lib, {'source': 'folder', 'folder': 'seite', 'site_repo': 'o/pages'},
                         env={'SITE_TOKEN': 'x'})
        self.assertEqual(out['state'], 'warnung', out)
        self.assertIn('site-status.json', out['message'])

    def test_ordner_mit_publish_false_ist_gelb(self):
        self.lib.folder_site(publish=False, reason='nicht veröffentlicht: public.site ist nicht eingeschaltet')
        out = run_target(self.lib, {'source': 'folder', 'folder': 'seite', 'site_repo': 'o/pages'},
                         env={'SITE_TOKEN': 'x'})
        self.assertEqual(out['state'], 'warnung', out)
        self.assertIn('public.site', out['message'])

    def test_fehlender_ordner_ist_rot(self):
        out = run_target(self.lib, {'source': 'folder', 'folder': 'gibtsnicht'}, env={'SITE_TOKEN': 'x'})
        self.assertEqual(out['state'], 'fehler')

    def test_ordner_ausserhalb_der_bibliothek_ist_rot(self):
        out = run_target(self.lib, {'source': 'folder', 'folder': '../fremd'}, env={'SITE_TOKEN': 'x'})
        self.assertEqual(out['state'], 'fehler')
        self.assertIn('Bibliothek', out['message'])


class BibliothekLaufTest(unittest.TestCase):
    """Der echte Weg (Q586): der Kern ruft `plugins.library_run` auf, das Plugin liegt als Ordner in der Bibliothek.
    Damit fällt auf, wenn die plugin.yml einen Skriptpfad nennt, den es im eingespielten Ordner nicht gibt."""

    def setUp(self):
        self.core = core()
        if not self.core:
            self.skipTest('Kern nicht gefunden (GHOSTWRITER_CORE)')
        spec = importlib.util.spec_from_file_location('gw_core_plugins', self.core / 'scripts' / 'plugins.py')
        self.plugins = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.plugins)
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = Library(self.tmp.name)
        self.lib.install_publish()

    def tearDown(self):
        self.tmp.cleanup()

    def test_jeder_skriptpfad_der_plugin_yml_existiert(self):
        data = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        for name, target in data['targets'].items():
            self.assertTrue((PLUGIN / target['script']).is_file(),
                            f'Ziel {name}: {target["script"]} fehlt im Plugin-Ordner')

    def test_probelauf_ueber_library_run(self):
        self.lib.folder_site()
        self.lib.assistant({'enabled': True, 'source': 'folder', 'folder': 'seite',
                            'site_repo': 'o/pages', 'secret': 'SITE_TOKEN'})
        result = self.plugins.library_run(self.lib.root, 'publish', core='9.9.9')
        self.assertEqual([row['target'] for row in result['targets']], ['website'])
        row = result['targets'][0]
        self.assertEqual(row['state'], 'warnung', row)
        self.assertIn('SITE_TOKEN', row['message'])
        status = yaml.safe_load((self.lib.root / 'plugins' / 'publish' / 'status.yml').read_text(encoding='utf-8'))
        self.assertEqual(status['targets']['website']['state'], 'warnung')
        self.assertTrue(status['targets']['website']['dry_run'])

    def test_veroeffentlichen_ueber_library_run(self):
        bare = Path(self.tmp.name) / 'pages.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True)
        self.lib.folder_site()
        self.lib.assistant({'enabled': True, 'source': 'folder', 'folder': 'seite', 'secret': 'SITE_TOKEN',
                            'git_url': str(bare)})
        with mock.patch.dict(os.environ, {'SITE_TOKEN': 'geheim-123'}):
            result = self.plugins.library_run(self.lib.root, 'publish', apply=True, core='9.9.9')
        row = result['targets'][0]
        self.assertEqual(row['state'], 'ok', row)
        self.assertNotIn('geheim-123', json.dumps(result))
        self.assertEqual(git(bare, 'rev-parse', '--verify', 'gh-pages').returncode, 0)

    def test_nicht_eingeschaltetes_ziel_laeuft_nicht_mit(self):
        self.lib.folder_site()
        self.lib.assistant({'enabled': False, 'source': 'folder', 'folder': 'seite', 'site_repo': 'o/pages'})
        result = self.plugins.library_run(self.lib.root, 'publish', core='9.9.9')
        self.assertEqual(result['targets'], [])

    def test_unbekanntes_ziel_ist_ein_fehler(self):
        self.lib.folder_site()
        self.lib.assistant({'enabled': True, 'source': 'folder', 'folder': 'seite', 'site_repo': 'o/pages'})
        with self.assertRaises(ValueError):
            self.plugins.library_run(self.lib.root, 'publish', target='gibtsnicht', core='9.9.9')


if __name__ == '__main__':
    unittest.main()
