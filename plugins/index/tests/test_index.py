"""Plugin index (Q528, #1825/#30): Marke im Text, Tabelle am Buchende, Prüfung des Stands.

Jeder Test baut ein kleines Buch im temporären Ordner; die Skripte laufen als Unterprozess wie im Satz (JSON auf stdin,
Buch über GW_BOOK). Kein Netz, kein Kern nötig.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
MARK = '[{label}]{{.baustein name="index/stelle" verzeichnis="{vid}" eintrag="{eid}"}}'
CONFIG = {
    'project': {'title': 'Testbuch'},
    'structure': {'chapters': [{'id': 'ch-01', 'title': 'Kapitel', 'path': 'chapters/01', 'status': 'in_progress',
                                'sections': [{'id': 'sec-01', 'title': 'Kartoffeln', 'path': 'chapters/01/sections/01.md'},
                                             {'id': 'sec-02', 'title': 'Obst', 'path': 'chapters/01/sections/02.md'}]}]},
    'plugins': {'index': {
        'verzeichnisse': [{'id': 'psm', 'titel': 'PSM-Index', 'hinweis': 'Registerstand: BAES.'}],
        'spalten': [{'verzeichnis': 'psm', 'name': 'Wirkstoff', 'art': 'text', 'breite': 30},
                    {'verzeichnis': 'psm', 'name': 'Stand', 'art': 'datum', 'breite': 20},
                    {'verzeichnis': 'psm', 'name': 'Abschnitt', 'art': 'verweis', 'breite': 30}],
        'max_alter_tage': 365}},
}


def book(case, entries, sections=None, config=None):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name) / 'buch'
    (base / 'chapters/01/sections').mkdir(parents=True)
    (base / 'plugins/index/eintraege').mkdir(parents=True)
    (base / 'ghostwriter.yml').write_text(yaml.safe_dump(config or CONFIG, allow_unicode=True, sort_keys=False), encoding='utf-8')
    texts = sections if sections is not None else {
        '01.md': 'Kartoffeln: ' + MARK.format(label='Azadirachtin', vid='psm', eid='azadirachtin') + ' wirkt.\n',
        '02.md': 'Obst: ' + MARK.format(label='Neemöl', vid='psm', eid='neem') + ' wirkt.\n'}
    for name, text in texts.items():
        (base / 'chapters/01/sections' / name).write_text(text, encoding='utf-8')
    (base / 'plugins/index/eintraege/psm.yml').write_text(yaml.safe_dump({'stand': '2026-12-01', 'eintraege': entries}, allow_unicode=True, sort_keys=False), encoding='utf-8')
    return base


def run(base, script, payload):
    env = dict(os.environ, GW_BOOK=str(base))
    return subprocess.run([sys.executable, str(PLUGIN / script)], input=json.dumps(payload, ensure_ascii=False),
                          capture_output=True, text=True, env=env, check=True).stdout


AZADIRACHTIN = {'id': 'azadirachtin', 'titel': 'Azadirachtin', 'werte': {'Wirkstoff': 'Azadirachtin', 'Stand': '2026-12-01'}}
NEEM = {'id': 'neem', 'titel': 'Neemöl', 'stand': '2020-01-01', 'werte': {'Wirkstoff': 'Neemöl', 'Stand': '2020-01-01'}}
APFEL = {'id': 'apfelwickler', 'titel': 'Äpfel', 'werte': {'Wirkstoff': 'Apfelwickler-Granulatose', 'Stand': '2026-11-01'}}


class TableTest(unittest.TestCase):
    def test_table_with_columns_sorting_and_references(self):
        base = book(self, [NEEM, AZADIRACHTIN, APFEL])
        out = run(base, 'hooks/nachspann.py', {'hook': 'back_matter', 'output': 'text', 'language': 'de'})
        self.assertIn('# PSM-Index {.unnumbered .index}', out)
        self.assertIn('| Wirkstoff | Stand | Abschnitt |', out)
        self.assertIn('[Azadirachtin]{#idx-psm-azadirachtin}', out)
        self.assertIn('01.12.2026', out)
        self.assertIn('01.12.2026 | 1.1 |', out)
        self.assertIn('| 1.2 |', out)
        self.assertIn('Registerstand: BAES.', out)
        rows = [line for line in out.splitlines() if line.startswith('| [')]
        self.assertIn('#idx-psm-apfelwickler', rows[0], 'DIN 5007-1: Ä wie A, also vor Azadirachtin')
        self.assertIn('#idx-psm-azadirachtin', rows[1])
        self.assertIn('#idx-psm-neem', rows[2])

    def test_column_widths_reach_the_typesetter(self):
        """Pandoc achtet die Breiten nur, wenn die Trennzeile länger als die Satzbreite ist (#30)."""
        base = book(self, [AZADIRACHTIN])
        out = run(base, 'hooks/nachspann.py', {'part': 'psm'})
        line = next(l for l in out.splitlines() if l.startswith('|-'))
        shares = [len(part) for part in line.strip('|').split('|')]
        self.assertGreater(len(line), 72, 'Trennzeile muss länger als die Vorgabe von pandoc sein')
        self.assertEqual(shares, [45, 30, 45], 'Verhältnis 30:20:30 aus der Buchkonfiguration')

    def test_references_can_show_the_title(self):
        """Vorgabe ist die kurze Nummer; `verweise: titel` nennt zusätzlich den Abschnittstitel."""
        cfg = yaml.safe_load(yaml.safe_dump(CONFIG, allow_unicode=True))
        cfg['plugins']['index']['verzeichnisse'][0]['verweise'] = 'titel'
        base = book(self, [AZADIRACHTIN], config=cfg)
        out = run(base, 'hooks/nachspann.py', {'part': 'psm'})
        self.assertIn('1.1 Kartoffeln', out)

    def test_stale_state_is_marked(self):
        base = book(self, [AZADIRACHTIN, NEEM])
        out = run(base, 'hooks/nachspann.py', {'hook': 'back_matter', 'output': 'text', 'language': 'de'})
        self.assertIn('⚠ Stand prüfen', out)

    def test_only_the_requested_part_is_rendered(self):
        config = json.loads(json.dumps(CONFIG))
        config['plugins']['index']['verzeichnisse'].append({'id': 'orte', 'titel': 'Ortsverzeichnis'})
        config['plugins']['index']['spalten'].append({'verzeichnis': 'orte', 'name': 'Ort', 'art': 'text'})
        base = book(self, [AZADIRACHTIN], config=config)
        (base / 'plugins/index/eintraege/orte.yml').write_text(
            yaml.safe_dump({'eintraege': [{'id': 'molo', 'titel': 'Molo', 'werte': {'Ort': 'Molo'}}]}, allow_unicode=True), encoding='utf-8')
        both = run(base, 'hooks/nachspann.py', {'hook': 'back_matter', 'output': 'text', 'language': 'de'})
        self.assertIn('# PSM-Index', both)
        self.assertIn('# Ortsverzeichnis', both)
        out = run(base, 'hooks/nachspann.py', {'hook': 'back_matter', 'output': 'text', 'language': 'de',
                                               'part': 'psm', 'part_entry': {'id': 'mat-index-psm', 'part': 'psm'}})
        self.assertIn('# PSM-Index', out)
        self.assertNotIn('# Ortsverzeichnis', out)

    def test_unknown_part_gives_no_table(self):
        base = book(self, [AZADIRACHTIN])
        self.assertEqual(run(base, 'hooks/nachspann.py', {'hook': 'back_matter', 'output': 'text', 'part': 'orte'}).strip(), '')

    def test_no_directory_no_output(self):
        config = json.loads(json.dumps(CONFIG))
        config['plugins']['index']['verzeichnisse'] = []
        base = book(self, [AZADIRACHTIN], config=config)
        self.assertEqual(run(base, 'hooks/nachspann.py', {'hook': 'back_matter', 'output': 'text'}).strip(), '')


class MarkerTest(unittest.TestCase):
    def test_known_entry_becomes_internal_link(self):
        base = book(self, [AZADIRACHTIN])
        out = run(base, 'blocks/stelle.txt.py', {'name': 'index/stelle', 'kind': 'inline', 'output': 'text',
                                                'attributes': {'verzeichnis': 'psm', 'eintrag': 'azadirachtin'}, 'content': ''})
        self.assertEqual(out.strip(), '[Azadirachtin](#idx-psm-azadirachtin)')

    def test_own_text_is_kept(self):
        base = book(self, [AZADIRACHTIN])
        out = run(base, 'blocks/stelle.txt.py', {'name': 'index/stelle', 'kind': 'inline', 'output': 'text',
                                                'attributes': {'verzeichnis': 'psm', 'eintrag': 'azadirachtin'}, 'content': 'Neem'})
        self.assertEqual(out.strip(), '[Neem](#idx-psm-azadirachtin)')

    def test_unknown_entry_stays_plain(self):
        base = book(self, [AZADIRACHTIN])
        out = run(base, 'blocks/stelle.txt.py', {'name': 'index/stelle', 'kind': 'inline', 'output': 'text',
                                                'attributes': {'verzeichnis': 'psm', 'eintrag': 'fehlt'}, 'content': 'Unbekannt'})
        self.assertEqual(out.strip(), 'Unbekannt')


class CheckTest(unittest.TestCase):
    def check(self, base, scope='project'):
        return json.loads(run(base, 'checks/stand.py', {'check': 'stand', 'scope': scope, 'book': str(base)}))

    def test_clean_book(self):
        base = book(self, [AZADIRACHTIN, NEEM])
        result = self.check(base)
        self.assertEqual(result['errors'], [])

    def test_marker_without_entry_is_an_error(self):
        base = book(self, [AZADIRACHTIN], sections={'01.md': 'Text ' + MARK.format(label='X', vid='psm', eid='fehlt') + '\n',
                                                    '02.md': 'Nichts.\n'})
        errors = self.check(base)['errors']
        self.assertTrue(any('Eintrag fehlt' in e for e in errors), errors)

    def test_marker_without_directory_is_an_error(self):
        base = book(self, [AZADIRACHTIN], sections={'01.md': 'Text ' + MARK.format(label='X', vid='orte', eid='molo') + '\n',
                                                    '02.md': 'Nichts.\n'})
        errors = self.check(base)['errors']
        self.assertTrue(any('Verzeichnis „orte“ ist nicht eingetragen' in e for e in errors), errors)

    def test_entry_without_marker_is_a_hint(self):
        base = book(self, [AZADIRACHTIN, {'id': 'ohne', 'titel': 'Ohne Stelle', 'werte': {'Wirkstoff': 'X', 'Stand': '2026-12-01'}}])
        hints = self.check(base)['hints']
        self.assertTrue(any('„ohne“ hat keine Stelle im Text' in h for h in hints), hints)

    def test_stale_state_is_error_only_for_edition(self):
        base = book(self, [AZADIRACHTIN, NEEM])
        self.assertEqual(self.check(base)['errors'], [])
        self.assertTrue(any('vor Druck neu prüfen' in h for h in self.check(base)['hints']))
        self.assertTrue(any('vor Druck neu prüfen' in e for e in self.check(base, 'edition')['errors']))

    def test_long_word_in_a_cell_is_a_hint(self):
        lang = {'id': 'lang', 'titel': 'Lang', 'werte': {'Wirkstoff': 'Didecyldimethylammoniumchlorid', 'Stand': '2026-12-01'}}
        hints = self.check(book(self, [AZADIRACHTIN, lang]))['hints']
        self.assertTrue(any('„Didecyldimethylammoniumchlorid“ ist 30 Zeichen lang' in h for h in hints), hints)
        self.assertFalse(any('„Azadirachtin“' in h and 'Zeichen lang' in h for h in hints), hints)

    def test_long_word_hint_only_for_text_columns(self):
        lang = {'id': 'lang', 'titel': 'Lang', 'werte': {'Wirkstoff': 'Kurz', 'Stand': '2026-12-01'}}
        cfg = json.loads(json.dumps(CONFIG))
        cfg['plugins']['index']['spalten'].append({'verzeichnis': 'psm', 'name': 'Notiz', 'art': 'datum', 'breite': 20})
        base = book(self, [AZADIRACHTIN, dict(lang, werte={'Wirkstoff': 'Kurz', 'Stand': '2026-12-01', 'Notiz': 'Didecyldimethylammoniumchlorid'})],
                    config=cfg)
        self.assertFalse(any('Didecyldimethylammoniumchlorid' in h and 'Zeichen lang' in h for h in self.check(base)['hints']))

    def test_duplicate_entry_and_unknown_kind(self):
        base = book(self, [AZADIRACHTIN, dict(AZADIRACHTIN)])
        errors = self.check(base)['errors']
        self.assertTrue(any('steht doppelt' in e for e in errors), errors)
        config = json.loads(json.dumps(CONFIG))
        config['plugins']['index']['spalten'][0]['art'] = 'bild'
        base = book(self, [AZADIRACHTIN], config=config)
        self.assertTrue(any('unbekannte Art' in e for e in self.check(base)['errors']))

    def test_missing_data_file(self):
        base = book(self, [AZADIRACHTIN])
        (base / 'plugins/index/eintraege/psm.yml').unlink()
        self.assertTrue(any('psm.yml fehlt' in e for e in self.check(base)['errors']))


class FormatTest(unittest.TestCase):
    def test_plugin_yml_passes_core_check(self):
        sys.path.insert(0, str(PLUGIN.parents[1] / 'scripts'))
        try:
            import check_plugins
        except ImportError:
            self.skipTest('check_plugins nicht gefunden')
        if not check_plugins.core_dir():
            self.skipTest('Kern nicht gefunden: GHOSTWRITER_CORE setzen')
        self.assertEqual(check_plugins.check([PLUGIN]), {'index': []})

    def test_plugin_yml_names_the_parts(self):
        data = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertEqual(data['name'], 'index')
        self.assertIn('blocks', data['kinds'])
        self.assertIn('back_matter', data['hooks'])
        self.assertEqual(data['blocks']['stelle']['render']['text'], 'blocks/stelle.txt.py')
        for doc in ('ANLEITUNG.md', 'README.md', 'README.en.md'):
            self.assertTrue((PLUGIN / doc).is_file(), doc)


if __name__ == '__main__':
    unittest.main()
