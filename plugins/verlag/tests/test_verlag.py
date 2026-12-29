"""Plugin verlag (Q602, #651): Format, Stand, Freigabe, Leseprobe, Anschreiben, Liste. Ohne Netz, ohne Kern außer dem Formattest."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / 'scripts'))
import verlag  # noqa: E402

try:
    import check_plugins
except ImportError:  # pragma: no cover
    check_plugins = None


def section(base, ch, nr, text, status='approved'):
    path = base / f'chapters/{ch:02d}/sections/{nr:02d}.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'---\nstatus: {status}\n---\n# T\n\n## Manuskript\n\n{text}\n', encoding='utf-8')
    return {'id': f'sec-{ch:02d}-{nr:02d}', 'title': f'Abschnitt {ch}.{nr}', 'path': str(path.relative_to(base))}


def make_book(case, settings=None):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name)
    chapters = [
        {'id': 'ch-01', 'title': 'Eins', 'sections': [section(base, 1, 1, 'a' * 1800), section(base, 1, 2, 'b' * 1800)]},
        {'id': 'ch-02', 'title': 'Zwei', 'sections': [section(base, 2, 1, 'c' * 1800 + ' [QUELLE PRÜFEN]'),
                                                      section(base, 2, 2, 'offen', status='writing')]},
    ]
    cfg = {'project': {'title': 'Testbuch', 'author': 'Anna Beispiel', 'language': 'de', 'description_short': 'Kurz.',
                       'target_audience': 'Leser'},
           'structure': {'chapters': chapters},
           'plugins': {'verlag': settings if settings is not None else {'genre': 'Roman', 'leseprobe_seiten': 2,
                                                                         'kontakt': {'email': 'a@example.org'}}}}
    (base / 'ghostwriter.yml').write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding='utf-8')
    return base


class FormatTest(unittest.TestCase):
    @unittest.skipUnless(check_plugins and check_plugins.core_dir(), 'Kern nicht gefunden: GHOSTWRITER_CORE setzen')
    def test_format(self):
        self.assertEqual(check_plugins.check([PLUGIN]), {'verlag': []})


class StandTest(unittest.TestCase):
    def test_stand_zaehlt_nur_freigegebenes(self):
        s = verlag.stand(make_book(self))
        self.assertEqual((s['abschnitte'], s['freigegeben']), (4, 3))
        self.assertEqual(s['nicht_freigegeben'], ['sec-02-02'])
        self.assertEqual(s['normseiten'], round((1800 * 3 + len(' [QUELLE PRÜFEN]')) / 1800, 1))
        self.assertEqual(s['marker_im_freigegebenen_text'], {'[QUELLE PRÜFEN]': 1})
        self.assertEqual(s['autor'], 'Anna Beispiel')

    def test_kein_buch(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(SystemExit):
            verlag.stand(Path(t))


class FreigabeTest(unittest.TestCase):
    def entwurf(self, base, art='expose'):
        path = verlag.entwurf_pfad(base, art)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('---\nstatus: entwurf\n---\n# Exposé\n\nText.\n', encoding='utf-8')
        return path

    def test_status_ablauf(self):
        base = make_book(self)
        rows = {r['art']: r['status'] for r in verlag.dokumente(base)}
        self.assertEqual(rows, {'expose': 'fehlt', 'synopsis': 'fehlt', 'vita': 'fehlt'})
        path = self.entwurf(base)
        self.assertEqual(verlag.dokumente(base)[0]['status'], 'entwurf')
        verlag.freigabe(base, 'expose', 'Anna Beispiel', heute='2026-12-29')
        self.assertEqual(verlag.dokumente(base)[0]['status'], 'freigegeben')
        self.assertIn('Text.', path.read_text(encoding='utf-8'))
        # Manuskript ändert sich -> veraltet
        (base / 'chapters/01/sections/01.md').write_text('---\nstatus: approved\n---\n## Manuskript\n\nneu\n', encoding='utf-8')
        self.assertEqual(verlag.dokumente(base)[0]['status'], 'veraltet')
        verlag.freigabe(base, 'expose', 'Anna Beispiel', zurueck=True)
        self.assertEqual(verlag.dokumente(base)[0]['status'], 'entwurf')

    def test_fehler(self):
        base = make_book(self)
        with self.assertRaises(SystemExit):
            verlag.freigabe(base, 'unbekannt', 'x')
        with self.assertRaises(SystemExit):
            verlag.freigabe(base, 'expose', 'x')  # kein Entwurf
        self.entwurf(base)
        with self.assertRaises(SystemExit):
            verlag.freigabe(base, 'expose', '  ')


class LeseprobeTest(unittest.TestCase):
    def test_seitenlimit_und_nicht_freigegeben(self):
        r = verlag.leseprobe(make_book(self), seiten=2)
        self.assertEqual(r['auftrag']['excerpt']['sources'][0]['units'], ['sec-01-01', 'sec-01-02'])
        self.assertEqual(r['normseiten'], 2.0)
        self.assertFalse(r['ende_mitten_im_kapitel'])
        self.assertEqual(r['auftrag']['type'], 'excerpt')

    def test_kapitel_ueberspringt_offene(self):
        r = verlag.leseprobe(make_book(self), kapitel=[2])
        self.assertEqual(r['auftrag']['excerpt']['sources'][0]['units'], ['sec-02-01'])
        self.assertEqual(r['nicht_freigegeben_uebersprungen'], ['sec-02-02'])

    def test_endet_mitten_im_kapitel(self):
        r = verlag.leseprobe(make_book(self), seiten=1)
        self.assertEqual(r['abschnitte'], 1)
        self.assertTrue(r['ende_mitten_im_kapitel'])


class AnschreibenTest(unittest.TestCase):
    def test_fehlende_angaben_bleiben_sichtbar(self):
        text, fehlt = verlag.anschreiben(make_book(self), 'Beispiel Verlag')
        self.assertIn('An Beispiel Verlag', text)
        self.assertIn('Testbuch', text)
        self.assertIn('{{kontakt_adresse}}', text)
        self.assertIn('kontakt_adresse', fehlt)
        self.assertNotIn('empfaenger', fehlt)

    def test_agentur_und_unbekannte_art(self):
        base = make_book(self)
        self.assertIn('Vertretung', verlag.anschreiben(base, 'Agentur X', 'agentur')[0])
        with self.assertRaises(SystemExit):
            verlag.anschreiben(base, 'X', 'buchhandel')


class ListeTest(unittest.TestCase):
    def test_ablauf(self):
        base = make_book(self)
        verlag.liste_add(base, 'Beispiel Verlag', 'verlag', '2026-12-29', 'E-Mail')
        with self.assertRaises(SystemExit):
            verlag.liste_add(base, 'Beispiel Verlag', 'verlag', '2026-12-30')
        e = verlag.liste_antwort(base, 'Beispiel Verlag', 'absage', '2027-01-15', 'Passt nicht ins Programm')
        self.assertEqual((e['antwort'], e['antwort_am']), ('absage', '2027-01-15'))
        self.assertEqual(verlag.liste_lesen(base)[0]['notiz'], 'Passt nicht ins Programm')

    def test_ungueltig(self):
        base = make_book(self)
        with self.assertRaises(SystemExit):
            verlag.liste_add(base, 'X', 'verlag', '29.12.2026')
        with self.assertRaises(SystemExit):
            verlag.liste_add(base, 'X', 'verleger', '2026-12-29')
        with self.assertRaises(SystemExit):
            verlag.liste_antwort(base, 'Niemand', 'absage')
        verlag.liste_add(base, 'X', 'agentur', '2026-12-29')
        with self.assertRaises(SystemExit):
            verlag.liste_antwort(base, 'X', 'vielleicht')


class CliTest(unittest.TestCase):
    def test_cli_schreibt_nur_unter_exports(self):
        base = make_book(self)
        verlag.main(['leseprobe', '--seiten', '2', '--book', str(base)])
        verlag.main(['anschreiben', '--empfaenger', 'Ärger & Söhne', '--book', str(base)])
        self.assertTrue((base / 'exports/verlag/leseprobe-auftrag.yml').is_file())
        self.assertTrue((base / 'exports/verlag/anschreiben-aerger-soehne.md').is_file())


if __name__ == '__main__':
    unittest.main()
