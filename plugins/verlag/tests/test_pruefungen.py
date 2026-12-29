"""Tests der Plattformprüfung (Q603, #655)."""
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pruefungen'))
import epubpruef  # noqa: E402
import pdfpruef  # noqa: E402
import plattform as P  # noqa: E402

PDFINFO = shutil.which('pdfinfo') is not None


def mini_pdf(path, w_mm, h_mm, pages=1):
    w, h = w_mm / pdfpruef.PT_MM, h_mm / pdfpruef.PT_MM
    objs = ['<< /Type /Catalog /Pages 2 0 R >>',
            f'<< /Type /Pages /Kids [{" ".join(f"{3 + i} 0 R" for i in range(pages))}] /Count {pages} >>']
    objs += [f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w:.2f} {h:.2f}] >>'] * pages
    body, offs = b'%PDF-1.4\n', []
    for i, o in enumerate(objs, 1):
        offs.append(len(body))
        body += f'{i} 0 obj\n{o}\nendobj\n'.encode()
    x = len(body)
    body += f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n'.encode()
    body += ''.join(f'{o:010d} 00000 n \n' for o in offs).encode()
    body += f'trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n'.encode()
    Path(path).write_bytes(body)


def mini_epub(path, title='T', nav=True, stored=True):
    opf = ('<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="i"><metadata '
           'xmlns:dc="http://purl.org/dc/elements/1.1/">' + (f'<dc:title>{title}</dc:title>' if title else '') +
           '<dc:language>de</dc:language><dc:identifier id="i">x</dc:identifier></metadata><manifest>'
           '<item id="c" href="c.xhtml" media-type="application/xhtml+xml"' + (' properties="nav"' if nav else '') + '/>'
           '</manifest></package>')
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip',
                   compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
        z.writestr('META-INF/container.xml', '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr('content.opf', opf)
        z.writestr('c.xhtml', '<html/>')


def book(tmp, project=None, extra=None, daten=None):
    cfg = {'project': {'title': 'Buch', 'author': 'A', 'description': 'Text'}, 'typesetting': {'page_size': 'a5'},
           'print': {'profile': 'kdp', 'paper': 'white'}}
    cfg['project'].update(project or {})
    cfg.update(extra or {})
    (Path(tmp) / 'ghostwriter.yml').write_text(yaml.safe_dump(cfg), encoding='utf-8')
    d = Path(tmp) / 'plugins' / 'verlag'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'pruefung.yml').write_text(yaml.safe_dump(daten or {'plattformen': ['kdp']}), encoding='utf-8')
    return tmp


class Vorgaben(unittest.TestCase):
    def test_vier_plattformen_mit_quelle(self):
        v = P.lade_vorgaben()
        self.assertEqual(sorted(v), ['bod', 'epubli', 'kdp', 'tolino'])
        for key, data in v.items():
            self.assertEqual(P.vorgaben_fehler(data), [], key)

    def test_geprueft_braucht_datum(self):
        data = dict(P.lade_vorgaben()['kdp'], status='geprueft', geprueft=None)
        self.assertTrue(any('geprueft' in e for e in P.vorgaben_fehler(data)))
        self.assertEqual(P.vorgaben_fehler(dict(data, geprueft='2026-12-01')), [])

    def test_ohne_quelle_fehler(self):
        self.assertTrue(P.vorgaben_fehler(dict(P.lade_vorgaben()['kdp'], quellen=[])))


class Isbn(unittest.TestCase):
    def test_isbn(self):
        self.assertTrue(P.isbn_ok('978-3-16-148410-0'))
        self.assertTrue(P.isbn_ok('3-16-148410-X'))
        self.assertFalse(P.isbn_ok('978-3-16-148410-1'))


class Parser(unittest.TestCase):
    def test_fonts(self):
        text = ('name type encoding emb sub uni object ID\n' + '-' * 60 + '\n'
                'ABCD+Pagella CID TrueType Identity-H yes yes yes 5 0\n'
                'Helvetica Type 1 WinAnsi no no no 7 0\n')
        self.assertEqual(pdfpruef.parse_fonts(text), ['Helvetica'])

    def test_images(self):
        text = ('page num type width height color comp bpc enc interp object ID x-ppi y-ppi size ratio\n' + '-' * 90 + '\n'
                '1 0 image 100 100 rgb 3 8 image no 5 0 300 300 1K 5%\n'
                '2 1 image 100 100 rgb 3 8 image no 6 0 150 200 1K 5%\n')
        self.assertEqual(pdfpruef.parse_images(text), 150)
        self.assertIsNone(pdfpruef.parse_images('x\n-\n'))


class Epub(unittest.TestCase):
    def test_gut_und_fehler(self):
        with tempfile.TemporaryDirectory() as t:
            ok = Path(t) / 'a.epub'
            mini_epub(ok)
            self.assertEqual(epubpruef.pruefen(ok)[0], [])
            bad = Path(t) / 'b.epub'
            mini_epub(bad, title='', nav=False, stored=False)
            errs = ' '.join(epubpruef.pruefen(bad)[0])
            self.assertIn('unkomprimiert', errs)
            self.assertIn('Titel', errs)
            self.assertIn('Navigationsdokument', errs)
            junk = Path(t) / 'c.epub'
            junk.write_text('x')
            self.assertIn('kein gültiges EPUB', epubpruef.pruefen(junk)[0][0])


class Pruefung(unittest.TestCase):
    def run_one(self, key='kdp', dateien=None, **kw):
        with tempfile.TemporaryDirectory() as t:
            book(t, **kw)
            dat = {k: (Path(t) / v if v else None) for k, v in (dateien or {}).items()}
            for k, fn in (kw.get('_make') or {}).items():
                pass
            return P.pruefe(t, [key], dat)[0]

    def test_ungeprueft_ist_hinweis(self):
        orig = P.lade_vorgaben
        P.lade_vorgaben = lambda: {'kdp': dict(orig()['kdp'], status='ungeprueft', geprueft=None)}
        try:
            r = self.run_one()
        finally:
            P.lade_vorgaben = orig
        self.assertTrue(any('nicht gegen die Quelle geprüft' in h for h in r['hinweise']))

    def test_alle_vorgaben_geprueft_mit_datum(self):
        for key, data in P.lade_vorgaben().items():
            self.assertEqual(data['status'], 'geprueft', key)
            self.assertEqual(str(data['geprueft']), '2026-12-29', key)

    def test_metadaten_grenzen(self):
        r = self.run_one(project={'description': 'x' * 4001},
                         daten={'plattformen': ['kdp'], 'stichworte': ['a'] * 8})
        text = ' '.join(r['fehler'])
        for part in ('Beschreibung hat 4001', '8 Stichworte'):
            self.assertIn(part, text)
        self.assertEqual(r['ergebnis'], 'anpassen')

    def test_isbn_fehler_und_pflicht(self):
        r = self.run_one(extra={'publication': {'isbn_print': '978-3-16-148410-1'}})
        self.assertTrue(any('ungültige Prüfziffer' in f for f in r['fehler']))

    def test_format_ausserhalb(self):
        r = self.run_one(extra={'typesetting': {'page_size': 'a4'}})
        self.assertFalse(any('Seitenformat' in f for f in r['fehler']))  # A4 ist 210 mm breit: erlaubt bis 215,9
        r = self.run_one('kdp', extra={'typesetting': {'page_size': '12x19'}})
        self.assertFalse(r['fehler'])

    def test_tolino_formate_und_epubli_seiten(self):
        r = self.run_one('tolino', extra={'typesetting': {'page_size': 'a4'}})
        self.assertFalse(any('gibt es bei' in f for f in r['fehler']))
        r = self.run_one('tolino', extra={'typesetting': {'page_size': '12x19'}})
        self.assertTrue(any('gibt es bei' in f for f in r['fehler']))

    def test_unbekannte_plattform(self):
        r = self.run_one('xyz')
        self.assertIn('Keine Vorgaben', r['fehler'][0])

    def test_epub_in_pruefung(self):
        with tempfile.TemporaryDirectory() as t:
            book(t, daten={'plattformen': ['tolino'], 'ausgaben': ['ebook']})
            mini_epub(Path(t) / 'a.epub')
            orig = P.epubpruef.pruefen
            P.epubpruef.pruefen = lambda f: ([], [], {'version': '3.0'})
            try:
                self.assertEqual(P.pruefe(t, None, {'epub': 'a.epub'})[0]['ergebnis'], 'passt')
                P.epubpruef.pruefen = lambda f: ([], [], {'version': '2.0'})
                r = P.pruefe(t, None, {'epub': 'a.epub'})[0]
                self.assertEqual(r['ergebnis'], 'anpassen')
                self.assertTrue(any('EPUB 3' in f for f in r['fehler']))
            finally:
                P.epubpruef.pruefen = orig
            mini_epub(Path(t) / 'a.epub', title='')
            self.assertEqual(P.pruefe(t, None, {'epub': 'a.epub'})[0]['ergebnis'], 'anpassen')

    def test_ohne_dateien_nicht_vollstaendig(self):
        r = self.run_one('epubli')
        self.assertEqual(r['ergebnis'], 'nicht_vollstaendig')
        self.assertIn('nicht vollständig geprüft', P.als_text([r]))

    def test_epubcheck_fehlt_ist_nicht_vollstaendig(self):
        with tempfile.TemporaryDirectory() as t:
            book(t, daten={'plattformen': ['tolino'], 'ausgaben': ['ebook']})
            mini_epub(Path(t) / 'a.epub')
            orig = P.epubpruef.shutil.which
            P.epubpruef.shutil.which = lambda n: None
            try:
                self.assertEqual(P.pruefe(t, None, {'epub': 'a.epub'})[0]['ergebnis'], 'nicht_vollstaendig')
            finally:
                P.epubpruef.shutil.which = orig

    @unittest.skipUnless(PDFINFO, 'pdfinfo fehlt')
    def test_beschnitt_je_plattform(self):
        with tempfile.TemporaryDirectory() as t:
            book(t)
            mini_pdf(Path(t) / 'a.pdf', 154, 216, pages=100)  # A5 + 3 mm an allen vier Seiten
            fehler = lambda key: [f for f in P.pruefe(t, [key], {'innen': 'a.pdf'})[0]['fehler'] if 'Seitenmaß' in f]
            self.assertEqual(fehler('epubli'), [])
            self.assertTrue(fehler('kdp'))  # KDP: 3,2 mm nur außen (151,2 × 216,4)
            mini_pdf(Path(t) / 'a.pdf', 148 + 3.2, 210 + 6.4, pages=100)
            self.assertEqual(fehler('kdp'), [])
            self.assertTrue(fehler('epubli'))

    def test_epub_href_dekodiert(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'a.epub'
            with zipfile.ZipFile(f, 'w') as z:
                z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
                z.writestr('META-INF/container.xml', '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                           '<rootfile full-path="OEBPS/content.opf" media-type="x"/></rootfiles></container>')
                z.writestr('OEBPS/content.opf', '<package xmlns="http://www.idpf.org/2007/opf" version="3.0"><metadata '
                           'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>T</dc:title><dc:language>de</dc:language>'
                           '<dc:identifier>x</dc:identifier></metadata><manifest>'
                           '<item id="n" href="Kapitel%201.xhtml" media-type="x" properties="nav"/>'
                           '<item id="c" href="../OEBPS/Bild%20%C3%A4.png#x" media-type="image/png"/></manifest></package>')
                z.writestr('OEBPS/Kapitel 1.xhtml', '<html/>')
                z.writestr('OEBPS/Bild ä.png', 'x')
            errs = epubpruef.pruefen(f)[0]
            self.assertFalse(any('fehlen Dateien' in e for e in errs), errs)

    @unittest.skipUnless(PDFINFO, 'pdfinfo fehlt')
    def test_pdf_und_umschlag(self):
        with tempfile.TemporaryDirectory() as t:
            book(t, extra={'print': {'profile': 'kdp', 'paper': 'white'}})
            mini_pdf(Path(t) / 'innen.pdf', 148, 210, pages=100)
            spine = 100 * 0.0572
            mini_pdf(Path(t) / 'um.pdf', 2 * 3.2 + 296 + spine, 210 + 6.4)
            r = P.pruefe(t, ['kdp'], {'innen': 'innen.pdf', 'umschlag': 'um.pdf'})[0]
            self.assertFalse(any('Seitenmaß' in f or 'Umschlag' in f for f in r['fehler']), r['fehler'])
            mini_pdf(Path(t) / 'um.pdf', 296, 210)
            r = P.pruefe(t, ['kdp'], {'innen': 'innen.pdf', 'umschlag': 'um.pdf'})[0]
            self.assertTrue(any('kleiner als nötig' in f for f in r['fehler']))
            mini_pdf(Path(t) / 'innen.pdf', 100, 100, pages=10)
            r = P.pruefe(t, ['kdp'], {'innen': 'innen.pdf'})[0]
            text = ' '.join(r['fehler'])
            self.assertIn('Seitenmaß', text)
            self.assertIn('mindestens 24', text)


class Check(unittest.TestCase):
    def test_scope_und_status(self):
        with tempfile.TemporaryDirectory() as t:
            book(t, project={'title': ''})
            orig = P.lade_vorgaben
            P.lade_vorgaben = lambda: {'kdp': dict(orig()['kdp'], status='ungeprueft', geprueft=None)}
            try:
                errors, hints = P.check({'book': t, 'scope': 'edition'})
                self.assertEqual(errors, [])  # Vorgaben ungeprüft: nur Hinweise
                self.assertTrue(any('Titel fehlt' in h for h in hints))
            finally:
                P.lade_vorgaben = orig
            errors, _ = P.check({'book': t, 'scope': 'edition'})
            self.assertTrue(any('Titel fehlt' in e for e in errors))
            errors, _ = P.check({'book': t, 'scope': 'project'})
            self.assertEqual(errors, [])

    def test_keine_plattform(self):
        with tempfile.TemporaryDirectory() as t:
            book(t, daten={'ausgaben': ['druck']})
            self.assertEqual(P.check({'book': t}), ([], []))


if __name__ == '__main__':
    unittest.main()
