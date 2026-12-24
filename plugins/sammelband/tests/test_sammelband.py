"""Q524 / #1579: Sammelband-Verweise auflösen und kaputte Verweise melden."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN / 'scripts'))
import sammelband  # noqa: E402

CHECK = PLUGIN / 'checks' / 'verweise.py'

BAND = {
    'title': 'Nordadria',
    'subtitle': 'Golf von Venedig bis Kvarner',
    'source': 'latest',
    'parts': [
        {'book': 'buch/b', 'chapter': 'ch-05-venedig'},
        {'book': 'buch/a', 'chapter': 'ch-02-zwei', 'sections': ['02'],
         'title': 'Von Ancona bis Ravenna'},
    ],
}

CHAPTERS_A = [
    {'id': 'ch-01-ueberblick', 'title': 'Revier im Überblick', 'sections': [
        {'id': 'sec-01-01-gebrauch', 'title': 'Gebrauch des Buchs', 'path': 'chapters/ch-01-ueberblick/sections/01.md'},
        {'id': 'sec-01-02-bora', 'title': 'Bora', 'path': 'chapters/ch-01-ueberblick/sections/02.md'},
    ]},
    {'id': 'ch-02-zwei', 'title': 'Zweites Kapitel', 'sections': [
        {'id': 'sec-02-01-ancona', 'title': 'Ancona', 'path': 'chapters/ch-02-zwei/sections/01.md'},
        {'id': 'sec-02-02-ravenna', 'title': 'Ravenna', 'path': 'chapters/ch-02-zwei/sections/02.md'},
    ]},
]
CHAPTERS_B = [
    {'id': 'ch-05-venedig', 'title': 'Golf von Venedig', 'sections': [
        {'id': 'sec-05-01-lagune', 'title': 'Lagune', 'path': 'chapters/ch-05-venedig/sections/01.md'},
    ]},
]


class Library:
    """Testbibliothek: Standard-Branch als Bibliothek, Bücher als Branches buch/*."""

    def __init__(self, base):
        self.root = Path(base) / 'bibliothek'
        self.root.mkdir()
        self.git('init', '-q')
        self.git('symbolic-ref', 'HEAD', 'refs/heads/main')
        (self.root / 'ghostwriter-manifest.yml').write_text(
            yaml.safe_dump({'name': 'Test', 'version': '1.9.28'}), encoding='utf-8')
        (self.root / 'plugins' / 'sammelband').mkdir(parents=True)
        self.git('add', '-A')
        self.commit('Bibliothek angelegt')

    def git(self, *args, cwd=None):
        return subprocess.run(['git', '-C', str(cwd or self.root), *args],
                              capture_output=True, text=True, check=True)

    def commit(self, message='stand', cwd=None):
        self.git('add', '-A', cwd=cwd)
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.org',
                 'commit', '-qm', message, cwd=cwd)

    def write_band(self, slug, data):
        path = self.root / 'plugins' / 'sammelband' / f'{slug}.yml'
        path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding='utf-8')
        return path

    def add_book(self, branch, title, chapters, texts=None):
        work = self.root.parent / ('work-' + branch.replace('/', '-'))
        self.git('worktree', 'add', '-q', '-b', branch, str(work), 'main')
        (work / 'ghostwriter.yml').write_text(yaml.safe_dump(
            {'project': {'title': title}, 'structure': {'chapters': chapters}},
            allow_unicode=True, sort_keys=False), encoding='utf-8')
        for chapter in chapters:
            for section in chapter.get('sections') or []:
                path = work / section['path']
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f"---\nstatus: approved\n---\n\n{section['title']} im Quellbuch.\n",
                                encoding='utf-8')
        for rel, text in (texts or {}).items():
            path = work / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
        self.git('add', '-A', cwd=work)
        self.commit(f'{branch} angelegt', cwd=work)
        self.git('worktree', 'remove', '--force', str(work))
        return work

    def edit_text(self, branch, rel, text):
        work = self.root.parent / ('work-' + branch.replace('/', '-'))
        self.git('worktree', 'add', '-q', str(work), branch)
        (work / rel).write_text(text, encoding='utf-8')
        self.git('add', '-A', cwd=work)
        self.commit('Korrektur im Quellbuch', cwd=work)
        self.git('worktree', 'remove', '--force', str(work))

    def remove_file(self, branch, rel):
        work = self.root.parent / ('work-' + branch.replace('/', '-'))
        self.git('worktree', 'add', '-q', str(work), branch)
        self.git('rm', '-q', rel, cwd=work)
        self.commit('Abschnittsdatei entfernt', cwd=work)
        self.git('worktree', 'remove', '--force', str(work))


class SammelbandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.lib = Library(self.tmp.name)
        self.lib.add_book('buch/a', 'Ostadria', CHAPTERS_A)
        self.lib.add_book('buch/b', 'Italiens Ostküste', CHAPTERS_B)
        self.lib.write_band('nordadria', BAND)
        self.lib.commit('Sammelband')

    def resolve(self, with_text=False):
        band = sammelband.load_band(self.lib.root, 'nordadria')
        self.assertIsNotNone(band)
        return sammelband.resolve(self.lib.root, band, with_text=with_text)

    def test_reihenfolge_titel_und_abschnitte(self):
        data, errors = self.resolve()
        self.assertEqual(errors, [])
        self.assertEqual([part['book'] for part in data['parts']], ['buch/b', 'buch/a'])
        self.assertEqual(data['title'], 'Nordadria')
        self.assertEqual(data['subtitle'], 'Golf von Venedig bis Kvarner')
        self.assertEqual(data['parts'][0]['title'], 'Golf von Venedig')
        self.assertEqual(data['parts'][1]['title'], 'Von Ancona bis Ravenna')
        self.assertEqual([s['title'] for s in data['parts'][1]['sections']], ['Ravenna'])
        self.assertEqual(data['parts'][1]['sections'][0]['path'], 'chapters/ch-02-zwei/sections/02.md')

    def test_ganzes_kapitel_hat_alle_abschnitte_in_reihenfolge(self):
        self.lib.write_band('ganz', {'title': 'Ganz', 'parts': [{'book': 'buch/a', 'chapter': '1'}]})
        band = sammelband.load_band(self.lib.root, 'ganz')
        data, errors = sammelband.resolve(self.lib.root, band)
        self.assertEqual(errors, [])
        self.assertEqual([s['title'] for s in data['parts'][0]['sections']],
                         ['Gebrauch des Buchs', 'Bora'])

    def test_aufloesung_beim_lesen_zeigt_korrektur_im_quellbuch(self):
        data, _ = self.resolve(with_text=True)
        self.assertIn('Ravenna im Quellbuch.', data['parts'][1]['sections'][0]['text'])
        self.lib.edit_text('buch/a', 'chapters/ch-02-zwei/sections/02.md',
                           '---\nstatus: approved\n---\n\nRavenna, überarbeitet.\n')
        data, errors = self.resolve(with_text=True)
        self.assertEqual(errors, [])
        self.assertEqual(data['parts'][1]['sections'][0]['text'], 'Ravenna, überarbeitet.')
        self.assertNotIn('Ravenna im Quellbuch.', sammelband.as_text(data))

    def test_check_meldet_keine_fehler(self):
        errors, hints = sammelband.problems(self.lib.root)
        self.assertEqual(errors, [])
        self.assertTrue(any('isbn' in hint for hint in hints), hints)

    def test_check_meldet_kaputte_verweise(self):
        self.lib.write_band('kaputt', {
            'title': 'Kaputt',
            'source': 'irgendwann',
            'parts': [
                {'book': 'buch/gibt-es-nicht', 'chapter': 'ch-01'},
                {'book': 'buch/a', 'chapter': 'ch-99-fehlend'},
                {'book': 'buch/a', 'chapter': 'ch-01-ueberblick', 'sections': ['03-gibt-es-nicht']},
                {'book': 'buch/a', 'chapter': 'ch-02-zwei', 'sections': ['01', '01']},
            ],
        })
        errors, _ = sammelband.problems(self.lib.root)
        joined = '\n'.join(errors)
        self.assertIn('Buch „buch/gibt-es-nicht“ nicht gefunden', joined)
        self.assertIn('Kapitel „ch-99-fehlend“ fehlt', joined)
        self.assertIn('Abschnitt „03-gibt-es-nicht“ fehlt', joined)
        self.assertIn('doppelt eingetragen', joined)
        self.assertIn('source „irgendwann“ ist unbekannt', joined)

    def test_check_meldet_fehlende_abschnittsdatei(self):
        self.lib.remove_file('buch/b', 'chapters/ch-05-venedig/sections/01.md')
        errors, _ = sammelband.problems(self.lib.root)
        self.assertTrue(any('Abschnittsdatei „chapters/ch-05-venedig/sections/01.md“ fehlt' in e
                            for e in errors), errors)

    def test_pruefskript_spricht_das_kernprotokoll(self):
        self.lib.write_band('kaputt', {'title': 'Kaputt', 'parts': [{'book': 'buch/fehlt', 'chapter': '1'}]})
        result = subprocess.run([sys.executable, str(CHECK)], cwd=self.lib.root, text=True,
                                input=json.dumps({'check': 'verweise', 'scope': 'project',
                                                  'book': str(self.lib.root)}),
                                capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(sorted(payload), ['errors', 'hints'])
        self.assertTrue(any('buch/fehlt' in e for e in payload['errors']), payload)

    def test_ohne_sammelbanddaten_meldet_die_pruefung_nichts(self):
        empty = Path(self.tmp.name) / 'leer'
        empty.mkdir()
        self.assertEqual(sammelband.problems(empty), ([], []))


class PluginAngabenTest(unittest.TestCase):
    """plugin.yml muss die Bibliotheksebene anmelden und eine Mindestversion nennen, die das Feld `level` kennt.

    Das Feld `level` kam mit v1.9.29 in `schemas/plugin.schema.json`; eine ältere Ausgabe lehnt die
    plugin.yml ab (additionalProperties: false). Steht hier eine zu niedrige Mindestversion, hält der
    Kern das Plugin für lauffähig und bricht erst beim Prüfen der Datei."""

    def setUp(self):
        self.angaben = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))

    def test_bibliotheksebene_angemeldet(self):
        self.assertEqual(self.angaben['level'], 'library')
        self.assertEqual(self.angaben['data_levels'], ['library'])

    def test_mindestversion_kennt_die_bibliotheksebene(self):
        # 1.9.29 kennt das Feld `level`; Bau und Regal-Eintrag bringt der Kern ab v2.0.0 (ANLEITUNG)
        self.assertEqual(self.angaben['ghostwriter'], '>=1.9.29')

    def test_pruefung_ist_angemeldet(self):
        self.assertIn('verweise', self.angaben['checks'])
        self.assertTrue((PLUGIN / self.angaben['checks']['verweise']['script']).is_file())


if __name__ == '__main__':
    unittest.main()
