"""Plugin autor-werk (Q529, #28): Über den Autor, weitere Bücher, Rezensionsbitte und Link im Nachspann.

Jeder Test baut ein kleines Buch im temporären Ordner; die Skripte laufen als Unterprozess wie im Satz (JSON auf
stdin, Buch über GW_BOOK). Kein Netz, kein Kern nötig.
"""
import base64
import json
import re
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')
PARTS = [{'id': 'mat-ueber', 'kind': 'plugin', 'plugin': 'autor-werk', 'part': 'ueber-den-autor', 'title': 'Über den Autor'},
         {'id': 'mat-buecher', 'kind': 'plugin', 'plugin': 'autor-werk', 'part': 'weitere-buecher', 'title': 'Weitere Bücher'},
         {'id': 'mat-rezension', 'kind': 'plugin', 'plugin': 'autor-werk', 'part': 'rezension', 'title': 'Bitte um eine Rezension'},
         {'id': 'mat-link', 'kind': 'plugin', 'plugin': 'autor-werk', 'part': 'link', 'title': 'Website und Newsletter'}]
BACK_COVER = ('# Rückseite des Umschlags\n\nNur die beiden Abschnitte unten werden gesetzt.\n\n'
              '## Klappentext\n\nWorum es geht.\n\n## Über die Autorin\n\nAnna Beispiel schreibt seit Jahren.\n')
TEMPLATE = ('# Rückseite des Umschlags\n\n## Klappentext\n\n<Worum geht es, für wen ist das Buch?>\n\n'
            '## Über die Autorin\n\n<Zwei, drei Sätze zur Person.>\n')
SETTINGS = {
    'buecher': [{'titel': 'Erster Band', 'untertitel': 'Ein Anfang', 'jahr': 2024, 'verlag': 'Beispiel Verlag'},
                {'titel': 'Zweiter Band', 'reihe': 'Andere Reihe', 'band': 2, 'jahr': 2025,
                 'link': 'https://example.org/zweiter'}],
    'link_url': 'https://example.org/anna',
    'link_text': 'Website',
}


def book(case, settings=None, parts=None, cover_text=BACK_COVER, image='cover/autor.png', author_image='cover/autor.png'):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name) / 'buch'
    (base / 'cover').mkdir(parents=True)
    config = {'project': {'title': 'Testbuch', 'author': 'Anna Beispiel', 'language': 'de'},
              'cover': {k: v for k, v in (('author_image', author_image),) if v},
              'structure': {'back_matter': [dict(p) for p in (PARTS if parts is None else parts)]},
              'plugins': {'autor-werk': dict(SETTINGS if settings is None else settings)}}
    (base / 'ghostwriter.yml').write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding='utf-8')
    (base / 'cover/rueckseite.md').write_text(cover_text, encoding='utf-8')
    if image:
        (base / image).write_bytes(PNG)
    return base


def run(base, script, payload):
    env = dict(os.environ, GW_BOOK=str(base))
    env.pop('GHOSTWRITER_SERIES_DIR', None)
    return subprocess.run([sys.executable, str(PLUGIN / script)], input=json.dumps(payload, ensure_ascii=False),
                          capture_output=True, text=True, env=env, check=True).stdout


def hook(base, **payload):
    return run(base, 'hooks/nachspann.py', dict({'hook': 'back_matter', 'output': 'text', 'language': 'de'}, **payload))


def check(base, scope='project'):
    return json.loads(run(base, 'checks/teile.py', {'check': 'teile', 'scope': scope, 'book': str(base)}))


class RenderTest(unittest.TestCase):
    def test_all_parts_without_a_declared_part(self):
        out = hook(book(self), parts=[])
        self.assertLess(out.index('# Über den Autor'), out.index('# Weitere Bücher'))
        self.assertLess(out.index('# Weitere Bücher'), out.index('# Bitte um eine Rezension'))
        self.assertLess(out.index('# Bitte um eine Rezension'), out.index('# Website und Newsletter'))

    def test_only_the_requested_part_is_rendered(self):
        base = book(self)
        out = hook(base, part='weitere-buecher', part_entry=PARTS[1])
        self.assertIn('# Weitere Bücher', out)
        self.assertNotIn('# Über den Autor', out)
        self.assertNotIn('# Website und Newsletter', out)

    def test_unknown_part_gives_nothing(self):
        self.assertEqual(hook(book(self), part='leseprobe').strip(), '')

    def test_title_of_the_part_entry_wins(self):
        entry = dict(PARTS[3], title='Mehr über die Autorin')
        self.assertIn('# Mehr über die Autorin {.unnumbered}', hook(book(self), part='link', part_entry=entry))

    def test_bio_comes_from_the_back_cover(self):
        out = hook(book(self), part='ueber-den-autor', part_entry=PARTS[0])
        self.assertIn('Anna Beispiel schreibt seit Jahren.', out)
        self.assertNotIn('Worum es geht.', out)

    def test_own_text_wins_over_the_back_cover(self):
        base = book(self, dict(SETTINGS, autor_text='Eigener, längerer Text über Anna.'))
        out = hook(base, part='ueber-den-autor', part_entry=PARTS[0])
        self.assertIn('Eigener, längerer Text über Anna.', out)
        self.assertNotIn('schreibt seit Jahren', out)

    def test_placeholders_of_the_template_never_reach_the_book(self):
        base = book(self, {'link_url': 'https://example.org/anna'}, cover_text=TEMPLATE)
        out = hook(base, parts=[])
        self.assertNotIn('<', out)
        self.assertNotIn('Über den Autor', out, 'ohne Text gibt es keine Seite')

    def test_author_image_from_the_cover_settings(self):
        base = book(self)
        out = hook(base, part='ueber-den-autor', part_entry=PARTS[0])
        self.assertIn(f'![]({(base / "cover/autor.png").as_posix()}){{width=40%}}', out)

    def test_own_image_and_width(self):
        base = book(self, dict(SETTINGS, autor_bild='cover/portrait.png', autor_bild_breite=25), image='cover/portrait.png')
        out = hook(base, part='ueber-den-autor', part_entry=PARTS[0])
        self.assertIn(f'({(base / "cover/portrait.png").as_posix()}){{width=25%}}', out)

    def test_books_keep_their_order_and_show_their_fields(self):
        out = hook(book(self), part='weitere-buecher', part_entry=PARTS[1])
        self.assertIn('- *Erster Band* – Ein Anfang · Beispiel Verlag 2024', out)
        self.assertIn('- *Zweiter Band* · Andere Reihe, Band 2 · 2025 · [Mehr erfahren](https://example.org/zweiter)', out)
        self.assertLess(out.index('Erster Band'), out.index('Zweiter Band'))

    def test_english_titles_and_link_label(self):
        base = book(self, {'buecher': [{'titel': 'A Book', 'link': 'https://example.org/b'}]})
        out = hook(base, part='weitere-buecher', part_entry={'title': ''}, language='en')
        self.assertIn('# More Books {.unnumbered}', out)
        self.assertIn('[Learn more](https://example.org/b)', out)

    def test_review_text_default_and_own(self):
        base = book(self)
        self.assertIn('Eine kurze Rezension hilft anderen Leserinnen und Lesern', hook(base, part='rezension'))
        own = book(self, dict(SETTINGS, rezension_text='Bitte bewerten Sie das Buch.'))
        self.assertIn('Bitte bewerten Sie das Buch.', hook(own, part='rezension'))
        self.assertNotIn('kurze Rezension', hook(own, part='rezension'))

    def test_each_part_can_be_switched_off(self):
        base = book(self, dict(SETTINGS, teile=['weitere-buecher']))
        self.assertEqual(hook(base, part='ueber-den-autor', part_entry=PARTS[0]).strip(), '')
        self.assertEqual(hook(base, part='link').strip(), '')
        self.assertIn('Weitere Bücher', hook(base, part='weitere-buecher'))
        self.assertEqual(hook(base, parts=[]).count('#'), 1, 'ohne Teil nur der eingeschaltete eine')

    def test_link_without_qr(self):
        self.assertEqual(hook(book(self), part='link').strip(), '# Website und Newsletter {.unnumbered}\n\n'
                                                                '[Website](https://example.org/anna)')

    def test_link_with_qr_writes_a_readable_png(self):
        base = book(self, dict(SETTINGS, link_qr='an', link_qr_breite=3))
        out = hook(base, part='link')
        self.assertIn('{width=3.0cm}', out)
        self.assertIn('QR-Code: example.org/anna', out)
        self.assertNotIn('![QR-Code', out, 'keine Bildunterschrift, damit im PDF keine Abbildungsnummer steht')
        target = Path(re.search(r'!\[[^\]]*\]\(([^)]+)\)', out).group(1))
        self.assertTrue(target.is_file(), out)
        self.assertFalse(str(target).startswith(str(base)), 'der Code liegt nicht im Buch')
        self.assertEqual(self.decode(target), 'https://example.org/anna')

    def test_link_with_qr_missing_for_too_long_address(self):
        base = book(self, dict(SETTINGS, link_url='https://example.org/' + 'a' * 220, link_qr='an'))
        self.assertEqual(hook(base, part='link').strip(),
                         '# Website und Newsletter {.unnumbered}\n\n[Website](https://example.org/' + 'a' * 220 + ')')

    def test_link_without_address_gives_nothing(self):
        self.assertEqual(hook(book(self, {}), part='link').strip(), '')

    def test_empty_book_gives_no_parts(self):
        base = book(self, {'teile': []}, parts=[], cover_text='# Nichts\n', image=None, author_image=None)
        self.assertEqual(hook(base, parts=[]).strip(), '')

    def test_book_without_configuration_shows_only_the_review_default(self):
        base = book(self, {}, parts=[], cover_text='# Nichts\n', image=None, author_image=None)
        out = hook(base, parts=[])
        self.assertIn('# Bitte um eine Rezension', out)
        self.assertNotIn('# Über den Autor', out)
        self.assertNotIn('# Weitere Bücher', out)

    @staticmethod
    def decode(path):
        """QR-Code aus dem PNG lesen (OpenCV); ohne OpenCV entfällt die Prüfung der Lesbarkeit."""
        try:
            import cv2
            from PIL import Image
        except ImportError:
            raise unittest.SkipTest('OpenCV/Pillow fehlen für die Prüfung der Lesbarkeit')
        import numpy
        image = numpy.array(Image.open(path).convert('L'))
        return cv2.QRCodeDetector().detectAndDecode(cv2.resize(image, None, fx=2, fy=2))[0]


class CheckTest(unittest.TestCase):
    def test_clean_book(self):
        result = check(book(self))
        self.assertEqual(result['errors'], [])
        self.assertEqual(result['hints'], [])

    def test_unknown_and_duplicate_part(self):
        base = book(self, parts=[PARTS[0], dict(PARTS[1], part='leseprobe')])
        errors = check(base)['errors']
        self.assertTrue(any('„leseprobe“ in structure.back_matter ist unbekannt' in e for e in errors), errors)
        doubled = book(self, parts=[PARTS[0], dict(PARTS[0], id='mat-ueber-2')])
        self.assertTrue(any('steht mehrfach im Nachspann' in e for e in check(doubled)['errors']))

    def test_unknown_switch(self):
        errors = check(book(self, dict(SETTINGS, teile=['leseprobe'])))['errors']
        self.assertTrue(any('teile: „leseprobe“ ist unbekannt' in e for e in errors), errors)

    def test_book_without_title_or_with_bad_link(self):
        base = book(self, {'buecher': [{'untertitel': 'Ohne Titel'}, {'titel': 'X', 'link': 'example.org'}]})
        errors = check(base)['errors']
        self.assertTrue(any('Eintrag ohne Titel' in e for e in errors), errors)
        self.assertTrue(any('beginnt nicht mit http://' in e for e in errors), errors)

    def test_doubled_book(self):
        base = book(self, {'buecher': [{'titel': 'X'}, {'titel': 'x'}]})
        self.assertTrue(any('„x“ steht doppelt' in e for e in check(base)['errors']))

    def test_unpublished_title_is_an_error(self):
        errors = check(book(self, {'buecher': [{'titel': 'Kommt erst', 'jahr': 2999}]}))['errors']
        self.assertTrue(any('unveröffentlichte Titel gehören nicht in den Nachspann' in e for e in errors), errors)

    def test_series_volume_is_an_error(self):
        base = book(self, {'buecher': [{'titel': 'Band zwei', 'reihe': 'Die Reihe', 'band': 2}],
                           'link_url': 'https://example.org/anna'})
        (base / 'series/reihe').mkdir(parents=True)
        (base / 'series/reihe/series.yml').write_text(yaml.safe_dump(
            {'id': 'reihe', 'title': 'Die Reihe', 'kind': 'continuous'}, allow_unicode=True), encoding='utf-8')
        self.assertTrue(any('Ebenfalls in dieser Reihe' in e for e in check(base)['errors']))
        (base / 'series/reihe/series.yml').write_text(yaml.safe_dump(
            {'id': 'reihe', 'title': 'Die Reihe', 'kind': 'continuous', 'also_in_series': False},
            allow_unicode=True), encoding='utf-8')
        self.assertEqual(check(base)['errors'], [], 'ohne die Seite des Kerns ist die Nennung erlaubt')

    def test_missing_author_image_is_an_error(self):
        base = book(self, dict(SETTINGS, autor_bild='cover/fehlt.png'))
        self.assertTrue(any('Autorenbild „cover/fehlt.png“ fehlt im Buch' in e for e in check(base)['errors']))

    def test_empty_author_page_is_a_hint(self):
        base = book(self, {}, cover_text='# Nur Klappentext\n\n## Klappentext\n\nText.\n')
        self.assertTrue(any('„Über den Autor“ bleibt leer' in h for h in check(base)['hints']))

    def test_empty_part_is_an_error_in_an_edition(self):
        base = book(self, {'link_url': 'https://example.org/a'},
                    cover_text='# Nur Klappentext\n\n## Klappentext\n\nText.\n')
        self.assertEqual(check(base)['errors'], [])
        self.assertTrue(any('„Über den Autor“ bleibt leer' in e for e in check(base, 'edition')['errors']))

    def test_missing_link_address_is_an_error(self):
        base = book(self, {})
        self.assertTrue(any('braucht plugins.autor-werk.link_url' in e for e in check(base)['errors']))

    def test_too_long_address_for_the_qr_code_is_an_error(self):
        base = book(self, dict(SETTINGS, link_url='https://example.org/' + 'a' * 220, link_qr='an'))
        self.assertTrue(any('länger als 213 Byte' in e for e in check(base)['errors']))

    def test_empty_list_is_a_hint(self):
        base = book(self, {'buecher': [], 'link_url': 'https://example.org/a'})
        self.assertTrue(any('„Weitere Bücher“ bleibt leer' in h for h in check(base)['hints']))

    def test_switched_off_part_is_not_reported(self):
        base = book(self, {'teile': ['link'], 'link_url': 'https://example.org/a'}, parts=[])
        self.assertEqual(check(base)['hints'], [], 'abgeschaltete Teile werden nicht bemängelt')


class FormatTest(unittest.TestCase):
    def test_plugin_yml_passes_core_check(self):
        sys.path.insert(0, str(PLUGIN.parents[1] / 'scripts'))
        try:
            import check_plugins
        except ImportError:
            self.skipTest('check_plugins nicht gefunden')
        if not check_plugins.core_dir():
            self.skipTest('Kern nicht gefunden: GHOSTWRITER_CORE setzen')
        self.assertEqual(check_plugins.check([PLUGIN]), {'autor-werk': []})

    def test_plugin_yml_names_the_parts(self):
        data = yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertEqual(data['name'], 'autor-werk')
        self.assertIn('blocks', data['kinds'])
        self.assertIn('back_matter', data['hooks'])
        self.assertEqual(sorted(data['settings']['properties']['teile']['items']['enum']),
                         ['link', 'rezension', 'ueber-den-autor', 'weitere-buecher'])
        for doc in ('ANLEITUNG.md', 'README.md', 'README.en.md'):
            self.assertTrue((PLUGIN / doc).is_file(), doc)


class QrTest(unittest.TestCase):
    """Der QR-Code entsteht ohne fremde Pakete; die Vergleichsfälle stammen aus einer unabhängigen Umsetzung."""

    FAELLE = Path(__file__).resolve().parent / 'qr-faelle.json'

    def setUp(self):
        sys.path.insert(0, str(PLUGIN / 'scripts'))
        import qr
        self.qr = qr

    def test_matches_the_reference_matrices(self):
        data = json.loads(self.FAELLE.read_text(encoding='utf-8'))
        self.assertGreaterEqual(len(data['faelle']), 6)
        for case in data['faelle']:
            with self.subTest(text=case['text'][:24], version=case['version']):
                matrix = self.qr.encode(case['text'])
                self.assertEqual(len(matrix), case['version'] * 4 + 17)
                self.assertEqual([''.join(str(c) for c in row) for row in matrix], case['modules'])

    def test_each_mask_gives_its_own_complete_code(self):
        matrices = {mask: self.qr.encode('https://example.org/anna', mask=mask) for mask in range(8)}
        self.assertEqual(len({tuple(map(tuple, m)) for m in matrices.values()}), 8, 'je Maske ein eigener Code')
        for matrix in matrices.values():
            size = len(matrix)
            for corner in (0, size - 7):
                self.assertEqual(matrix[corner][0:7], [1] * 7, 'Suchtmuster')
                self.assertEqual(matrix[size - 1 - corner][0:7], [1] * 7, 'Suchtmuster')
            self.assertEqual([matrix[6][x] for x in range(8, size - 8)], [(x + 1) % 2 for x in range(8, size - 8)],
                             'Taktmuster')

    def test_decode_with_a_scanner(self):
        try:
            import cv2
            import numpy
            from PIL import Image
        except ImportError:
            self.skipTest('OpenCV/Pillow fehlen für die Prüfung der Lesbarkeit')
        for text in ('https://example.org/anna', 'https://example.org/newsletter/anmeldung?quelle=buch', 'x' * 200):
            with self.subTest(text=text[:24]):
                with tempfile.TemporaryDirectory() as tmp:
                    image = numpy.array(Image.open(self.qr.path(text, folder=tmp)).convert('L'))
                found = cv2.QRCodeDetector().detectAndDecode(cv2.resize(image, None, fx=2, fy=2))[0]
                self.assertEqual(found, text)

    def test_png_has_the_expected_size(self):
        modules = self.qr.encode('x')
        png = self.qr.png_bytes(modules, scale=2, border=1)
        self.assertTrue(png.startswith(b'\x89PNG\r\n\x1a\n'))
        width = (len(modules) + 2) * 2
        self.assertIn(bytes([width >> 24 & 255, width >> 16 & 255, width >> 8 & 255, width & 255]), png[:24])

    def test_too_long_text_is_refused(self):
        with self.assertRaises(ValueError):
            self.qr.encode('x' * (self.qr.MAX_BYTES + 1))
        self.assertIsNone(self.qr.version_for('x' * (self.qr.MAX_BYTES + 1)))


if __name__ == '__main__':
    unittest.main()
