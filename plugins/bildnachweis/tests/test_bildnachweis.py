"""Plugin bildnachweis (Q530, #29): Urheber, Abbildungsverzeichnis, Prüfung.

Jeder Test baut ein kleines Buch im temporären Ordner; die Skripte laufen als Unterprozess wie im Satz (JSON auf stdin,
Buch über GW_BOOK). Kein Netz, kein Kern nötig.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
PNG = bytes.fromhex('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6360000002000154a24f5f0000000049454e44ae426082')


def section_text(head, manuscript):
    front = yaml.safe_dump(head, allow_unicode=True, sort_keys=False)
    return f'---\n{front}---\n\n# {head.get("title", "Teil")}\n\n## Manuskript\n\n{manuscript}\n'


def image_file(folder, iid, caption, credit='', source='own', ai=False, status='approved', section='sec-01'):
    folder.mkdir(parents=True, exist_ok=True)
    meta = {'id': iid, 'section_id': section, 'file': f'{iid}.png', 'caption': caption, 'status': status,
            'ai_generated': ai, 'source': source}
    if credit:
        meta['credit'] = credit
    (folder / f'{iid}.png').write_bytes(PNG)
    (folder / f'{iid}.yml').write_text(yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding='utf-8')


def grant(base, kind, entity_id, manuscript=None):
    path = base / 'approvals.yml'
    data = yaml.safe_load(path.read_text(encoding='utf-8')) if path.is_file() else {'entries': []}
    entry = {'kind': kind, 'id': entity_id, 'action': 'granted', 'at': '2026-12-01T10:00:00Z', 'by': 'test'}
    if manuscript is not None:
        entry['note'] = 'content_sha256=' + hashlib.sha256(manuscript.encode('utf-8')).hexdigest()
    data.setdefault('entries', []).append(entry)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding='utf-8')


def config(extra_parts=True, settings=None, section2_status='approved'):
    back = [{'id': 'mat-nachweis', 'kind': 'plugin', 'plugin': 'bildnachweis', 'part': 'nachweis', 'title': 'Bildnachweis'},
            {'id': 'mat-abbildungen', 'kind': 'plugin', 'plugin': 'bildnachweis', 'part': 'verzeichnis', 'title': 'Abbildungsverzeichnis'}]
    return {
        'project': {'title': 'Testbuch', 'language': 'de'},
        'structure': {
            'front_matter': [{'id': 'mat-vorwort', 'kind': 'foreword', 'title': 'Vorwort', 'path': 'matter/vorwort.md'}],
            'chapters': [{'id': 'ch-01', 'title': 'Kapitel', 'path': 'chapters/01', 'status': 'approved',
                          'sections': [{'id': 'sec-01', 'title': 'Kartoffeln', 'path': 'chapters/01/sections/01.md'},
                                       {'id': 'sec-02', 'title': 'Obst', 'path': 'chapters/01/sections/02.md'}]}],
            'back_matter': back if extra_parts else [],
        },
        'plugins': {'bildnachweis': settings or {}},
    }


def book(case, settings=None, section2_status='approved', extra_parts=True):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name) / 'buch'
    for folder in ('chapters/01/sections', 'matter', 'chapters/01/images/sec-01', 'chapters/01/images/sec-02',
                   'matter/images/mat-vorwort'):
        (base / folder).mkdir(parents=True)
    (base / 'ghostwriter.yml').write_text(
        yaml.safe_dump(config(extra_parts, settings, section2_status), allow_unicode=True, sort_keys=False), encoding='utf-8')
    (base / 'approvals.yml').write_text(yaml.safe_dump({'entries': []}), encoding='utf-8')
    vorwort = 'Ein Feld am Morgen.\n\n![](bild:img-feld)'
    (base / 'matter/vorwort.md').write_text(
        section_text({'id': 'mat-vorwort', 'kind': 'foreword', 'title': 'Vorwort', 'status': 'approved',
                      'approvals': {'writing': True, 'section': True}}, vorwort), encoding='utf-8')
    sec1 = 'Kartoffeln gedeihen.\n\n![](bild:img-kartoffel)'
    sec2 = 'Obst reift.\n\n![](bild:img-ernte)'
    (base / 'chapters/01/sections/01.md').write_text(
        section_text({'id': 'sec-01', 'number': '1.1', 'title': 'Kartoffeln', 'status': 'approved',
                      'approvals': {'writing': True, 'section': True}}, sec1), encoding='utf-8')
    (base / 'chapters/01/sections/02.md').write_text(
        section_text({'id': 'sec-02', 'number': '1.2', 'title': 'Obst',
                      'status': section2_status, 'approvals': {'writing': True, 'section': section2_status == 'approved'}}, sec2),
        encoding='utf-8')
    image_file(base / 'matter/images/mat-vorwort', 'img-feld', 'Feld am Morgen', credit='Grafik Beispiel', section='mat-vorwort')
    image_file(base / 'chapters/01/images/sec-01', 'img-kartoffel', 'Kartoffelfeld', credit='Foto Muster')
    image_file(base / 'chapters/01/images/sec-02', 'img-ernte', 'Ernte', credit='Foto Muster', section='sec-02')
    grant(base, 'chapter', 'ch-01')
    grant(base, 'matter', 'mat-vorwort', vorwort)
    grant(base, 'section', 'sec-01', sec1)
    if section2_status == 'approved':
        grant(base, 'section', 'sec-02', sec2)
    return base


def run(base, script, payload):
    env = dict(os.environ, GW_BOOK=str(base))
    return subprocess.run([sys.executable, str(PLUGIN / script)], input=json.dumps(payload, ensure_ascii=False),
                          capture_output=True, text=True, env=env, check=True).stdout


def rewrite_section(base, path, head, manuscript, kind='section'):
    """Abschnitt neu schreiben und bei Status approved wieder freigeben (der Hash muss zum Text passen)."""
    (base / path).write_text(section_text(head, manuscript), encoding='utf-8')
    if head.get('status') == 'approved':
        grant(base, kind, head['id'], manuscript)


def hook(base, part=None, title=''):
    payload = {'hook': 'back_matter', 'output': 'text', 'language': 'de'}
    if part:
        payload['part'] = part
        payload['part_entry'] = {'id': f'mat-{part}', 'kind': 'plugin', 'plugin': 'bildnachweis',
                                 'part': part, 'title': title or {'nachweis': 'Bildnachweis', 'verzeichnis': 'Abbildungsverzeichnis'}.get(part, '')}
    return run(base, 'hooks/nachspann.py', payload)


class HookTest(unittest.TestCase):
    def test_nachweis_groups_credits_and_names_places(self):
        base = book(self)
        out = hook(base, 'nachweis')
        self.assertIn('# Bildnachweis {.unnumbered .bildnachweis}', out)
        self.assertEqual(out.count('**Foto Muster**'), 1)
        self.assertIn('**Grafik Beispiel**', out)
        self.assertIn('[Kartoffelfeld](#img-kartoffel)', out)
        self.assertIn('[Ernte](#img-ernte)', out)
        self.assertIn('1.1 Kartoffeln', out)
        self.assertIn('1.2 Obst', out)
        self.assertIn('Vorwort', out)
        self.assertLess(out.index('**Foto Muster**'), out.index('**Grafik Beispiel**'), 'Urheber alphabetisch')

    def test_verzeichnis_lists_all_images_in_book_order(self):
        base = book(self)
        out = hook(base, 'verzeichnis')
        self.assertIn('# Abbildungsverzeichnis {.unnumbered .abbildungsverzeichnis}', out)
        self.assertLess(out.index('[Feld am Morgen]'), out.index('[Kartoffelfeld]'))
        self.assertLess(out.index('[Kartoffelfeld]'), out.index('[Ernte]'))
        self.assertIn('— 1.2 Obst', out)

    def test_unapproved_section_and_unused_image_are_omitted(self):
        base = book(self, section2_status='writing')
        image_file(base / 'chapters/01/images/sec-01', 'img-unbenutzt', 'Nirgends', credit='Foto Muster')
        out = hook(base, 'nachweis') + hook(base, 'verzeichnis')
        self.assertNotIn('Ernte', out)
        self.assertNotIn('Nirgends', out)

    def test_empty_book_gives_no_page(self):
        base = book(self, extra_parts=False)
        rewrite_section(base, 'matter/vorwort.md',
                        {'id': 'mat-vorwort', 'kind': 'foreword', 'title': 'Vorwort', 'status': 'approved',
                         'approvals': {'writing': True, 'section': True}}, 'Ohne Bild.', kind='matter')
        rewrite_section(base, 'chapters/01/sections/01.md',
                        {'id': 'sec-01', 'number': '1.1', 'title': 'Kartoffeln', 'status': 'approved',
                         'approvals': {'writing': True, 'section': True}}, 'Ohne Bild.')
        rewrite_section(base, 'chapters/01/sections/02.md',
                        {'id': 'sec-02', 'number': '1.2', 'title': 'Obst', 'status': 'approved',
                         'approvals': {'writing': True, 'section': True}}, 'Ohne Bild.')
        for path in base.glob('**/img-*.yml'):
            path.unlink()
        self.assertEqual(hook(base, 'nachweis').strip(), '')
        self.assertEqual(hook(base, 'verzeichnis').strip(), '')

    def test_own_image_without_credit_is_shown_as_own(self):
        base = book(self)
        image_file(base / 'chapters/01/images/sec-01', 'img-eigen', 'Eigene Skizze', source='own', ai=False)
        rewrite_section(base, 'chapters/01/sections/01.md',
                        {'id': 'sec-01', 'number': '1.1', 'title': 'Kartoffeln', 'status': 'approved',
                         'approvals': {'writing': True, 'section': True}},
                        'Kartoffeln.\n\n![](bild:img-kartoffel)\n\n![](bild:img-eigen)')
        out = hook(base, 'nachweis')
        self.assertIn('**Eigenes Bild**', out)
        self.assertIn('[Eigene Skizze](#img-eigen)', out)

    def test_ohne_credit_auslassen_keeps_it_out_of_the_nachweis_only(self):
        base = book(self, settings={'ohne_credit': 'auslassen'})
        image_file(base / 'chapters/01/images/sec-01', 'img-eigen', 'Eigene Skizze', source='own', ai=False)
        rewrite_section(base, 'chapters/01/sections/01.md',
                        {'id': 'sec-01', 'number': '1.1', 'title': 'Kartoffeln', 'status': 'approved',
                         'approvals': {'writing': True, 'section': True}},
                        'Kartoffeln.\n\n![](bild:img-kartoffel)\n\n![](bild:img-eigen)')
        self.assertNotIn('Eigene Skizze', hook(base, 'nachweis'))
        self.assertIn('[Eigene Skizze](#img-eigen)', hook(base, 'verzeichnis'))

    def test_fundstelle_off_and_hint(self):
        base = book(self, settings={'fundstelle': False, 'hinweis': 'Alle Rechte bei den Urhebern.'})
        out = hook(base, 'nachweis')
        self.assertNotIn('1.1 Kartoffeln', out)
        self.assertIn('Alle Rechte bei den Urhebern.', out)
        self.assertTrue(out.rstrip().endswith('Alle Rechte bei den Urhebern.'))

    def test_without_part_only_the_nachweis_appears(self):
        base = book(self)
        out = hook(base)
        self.assertIn('# Bildnachweis', out)
        self.assertNotIn('# Abbildungsverzeichnis', out)

    def test_unknown_part_gives_nothing(self):
        base = book(self)
        self.assertEqual(hook(base, 'register').strip(), '')

    def test_title_comes_from_the_back_matter_entry(self):
        base = book(self)
        self.assertIn('# Herkunft der Bilder {.unnumbered .bildnachweis}', hook(base, 'nachweis', 'Herkunft der Bilder'))


class CheckTest(unittest.TestCase):
    def check(self, base, scope='project'):
        return json.loads(run(base, 'checks/nachweis.py', {'check': 'nachweis', 'scope': scope, 'book': str(base)}))

    def test_clean_book(self):
        base = book(self)
        result = self.check(base)
        self.assertEqual(result['errors'], [])
        self.assertEqual(result['hints'], [])

    def test_own_image_without_credit_is_a_hint(self):
        base = book(self)
        image_file(base / 'chapters/01/images/sec-01', 'img-eigen', 'Eigene Skizze', source='own', ai=False)
        rewrite_section(base, 'chapters/01/sections/01.md',
                        {'id': 'sec-01', 'number': '1.1', 'title': 'Kartoffeln', 'status': 'approved',
                         'approvals': {'writing': True, 'section': True}},
                        'Kartoffeln.\n\n![](bild:img-kartoffel)\n\n![](bild:img-eigen)')
        hints = self.check(base)['hints']
        self.assertTrue(any('keinen Bildnachweis (credit)' in h and 'img-eigen' in h for h in hints), hints)

    def test_external_image_without_credit_is_left_to_the_core(self):
        base = book(self)
        image_file(base / 'chapters/01/images/sec-01', 'img-fremd', 'Fremdes Foto', source='copy', ai=False)
        rewrite_section(base, 'chapters/01/sections/01.md',
                        {'id': 'sec-01', 'number': '1.1', 'title': 'Kartoffeln', 'status': 'approved',
                         'approvals': {'writing': True, 'section': True}},
                        'Kartoffeln.\n\n![](bild:img-kartoffel)\n\n![](bild:img-fremd)')
        hints = self.check(base)['hints']
        self.assertFalse(any('keinen Bildnachweis (credit)' in h and 'img-fremd' in h for h in hints), hints)

    def test_unknown_and_duplicate_part_are_errors(self):
        base = book(self)
        cfg = yaml.safe_load((base / 'ghostwriter.yml').read_text(encoding='utf-8'))
        cfg['structure']['back_matter'].append({'id': 'mat-register', 'kind': 'plugin', 'plugin': 'bildnachweis',
                                                'part': 'register', 'title': 'Register'})
        cfg['structure']['back_matter'].append({'id': 'mat-nachweis-2', 'kind': 'plugin', 'plugin': 'bildnachweis',
                                                'part': 'nachweis', 'title': 'Noch ein Bildnachweis'})
        (base / 'ghostwriter.yml').write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding='utf-8')
        errors = self.check(base)['errors']
        self.assertTrue(any('unbekannter Teil „register“' in e for e in errors), errors)
        self.assertTrue(any('steht mehrfach' in e for e in errors), errors)

    def test_part_without_images_is_a_hint(self):
        base = book(self, section2_status='writing')
        cfg = yaml.safe_load((base / 'ghostwriter.yml').read_text(encoding='utf-8'))
        cfg['structure']['chapters'][0]['status'] = 'writing'
        cfg['structure']['front_matter'] = []
        (base / 'ghostwriter.yml').write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding='utf-8')
        hints = self.check(base)['hints']
        self.assertTrue(any('kein Bild steht in der Auflage' in h for h in hints), hints)

    def test_approved_unused_image_is_a_hint(self):
        base = book(self)
        image_file(base / 'chapters/01/images/sec-01', 'img-unbenutzt', 'Nirgends', credit='Foto Muster')
        hints = self.check(base)['hints']
        self.assertTrue(any('img-unbenutzt' in h and 'fehlt im Nachweis' in h for h in hints), hints)


class AnchorTest(unittest.TestCase):
    def anchors(self, markdown):
        return run(self.book(), 'hooks/bildanker.py', {'hook': 'before_typesetting', 'output': 'html',
                                                       'markdown': markdown})

    def book(self):
        if not hasattr(self, '_book'):
            self._book = book(self)
        return self._book

    def test_first_occurrence_becomes_a_div_anchor(self):
        md = ('![Kartoffelfeld](bild.png){#img-kartoffel width=100%}\n\n'
              '- [Kartoffelfeld](#img-kartoffel)\n\n'
              '![Nochmal](bild.png){#img-kartoffel width=100%}\n')
        out = self.anchors(md)
        self.assertEqual(out.count('::: {#img-kartoffel}'), 1)
        self.assertIn('::: {#img-kartoffel}\n![Kartoffelfeld](bild.png){width=100%}\n:::', out)
        self.assertIn('![Nochmal](bild.png){width=100%}', out)
        self.assertIn('- [Kartoffelfeld](#img-kartoffel)', out)

    def test_other_attributes_and_alt_text_stay(self):
        md = '![Feld](bild.png){#img-feld alt="Ein Feld" gwpos=left width=60%}\n'
        out = self.anchors(md)
        self.assertIn('alt="Ein Feld"', out)
        self.assertIn('gwpos=left', out)
        self.assertIn('width=60%', out)
        self.assertNotIn('#img-feld alt', out)

    def test_running_twice_changes_nothing(self):
        md = '![Feld](bild.png){#img-feld width=100%}\n'
        once = self.anchors(md)
        self.assertEqual(self.anchors(once), once)

    def test_links_and_images_without_id_stay(self):
        md = '- [Feld](#img-feld)\n\n![Feld](bild.png){width=100%}\n'
        self.assertEqual(self.anchors(md), md)

    def test_page_numbers_only_in_latex_and_only_in_the_lists(self):
        md = ('# Bildnachweis {.unnumbered .bildnachweis}\n\n'
              '- [Feld](#img-feld) — 1.1 Acker\n\n'
              '# Abbildungsverzeichnis {.unnumbered .abbildungsverzeichnis}\n\n'
              '- [Feld](#img-feld)\n\n'
              '# Kapitel\n\n'
              '- [Feld](#img-feld)\n')
        out = run(self.book(), 'hooks/bildanker.py', {'hook': 'before_typesetting', 'output': 'latex',
                                                       'language': 'de', 'markdown': md})
        self.assertEqual(out.count('`\\pageref{img-feld}`{=latex}'), 2)
        self.assertIn('— 1.1 Acker, S. `\\pageref{img-feld}`{=latex}', out)
        self.assertTrue(out.rstrip().endswith('- [Feld](#img-feld)'))
        self.assertEqual(self.anchors(md), md)

    def test_page_number_for_english_uses_p(self):
        md = '# Bildnachweis {.bildnachweis}\n\n- [Field](#img-feld)\n'
        out = run(self.book(), 'hooks/bildanker.py', {'hook': 'before_typesetting', 'output': 'latex',
                                                       'language': 'en', 'markdown': md})
        self.assertIn(', p. `\\pageref{img-feld}`{=latex}', out)

    def test_page_numbers_are_not_doubled(self):
        md = '# Bildnachweis {.bildnachweis}\n\n- [Feld](#img-feld), S. `\\pageref{img-feld}`{=latex}\n'
        out = run(self.book(), 'hooks/bildanker.py', {'hook': 'before_typesetting', 'output': 'latex',
                                                       'language': 'de', 'markdown': md})
        self.assertEqual(out.count('\\pageref'), 1)


class FormatTest(unittest.TestCase):
    def test_plugin_yml_passes_core_check(self):
        sys.path.insert(0, str(PLUGIN.parents[1] / 'scripts'))
        try:
            import check_plugins
        except ImportError:
            self.skipTest('check_plugins nicht gefunden')
        if not check_plugins.core_dir():
            self.skipTest('Kern nicht gefunden: GHOSTWRITER_CORE setzen')
        self.assertEqual(check_plugins.check([PLUGIN]), {'bildnachweis': []})

    def test_plugin_yml_names_the_parts(self):
        data = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertEqual(data['name'], 'bildnachweis')
        self.assertIn('blocks', data['kinds'])
        self.assertIn('checks', data['kinds'])
        self.assertIn('back_matter', data['hooks'])
        self.assertEqual(data['hooks']['back_matter']['script'], 'hooks/nachspann.py')
        self.assertEqual(data['hooks']['before_typesetting']['script'], 'hooks/bildanker.py')
        self.assertEqual(data['checks']['nachweis']['scopes'], ['project', 'edition'])
        for doc in ('ANLEITUNG.md', 'README.md', 'README.en.md'):
            self.assertTrue((PLUGIN / doc).is_file(), doc)


if __name__ == '__main__':
    unittest.main()
