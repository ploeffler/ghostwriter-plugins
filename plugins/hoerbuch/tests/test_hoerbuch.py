"""Plugin hoerbuch: Lesetext, Wortvergleich, Wiederaufnahme, Kapiteldateien, Metadaten (Q126, GhostWriter#1007).

Die Engine ist nachgebildet: ein kleiner HTTP-Server im Testprozess liefert WAV-Audio und
zählt die Aufträge. So läuft der ganze Ablauf ohne Modell, ohne Netz und ohne GPU.
"""
import base64
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import threading
import unittest
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / 'scripts'))

import hoerbuch as hb  # noqa: E402

ENGINE_REF = '32e683d6b06ed81b0fcbb225eb2f19659da8476b'


def wav_bytes(seconds=0.2, rate=24000, sampwidth=2):
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as handle:
        handle.setnchannels(1)
        handle.setsampwidth(sampwidth)
        handle.setframerate(rate)
        handle.writeframes(b'\x00\x01' * int(rate * seconds))
    return buffer.getvalue()


class Engine:
    """Nachgebildete Engine: /readyz, /predict, Auftragszähler, optional mit Fehler."""

    def __init__(self, fail_on=None, delay=0.0, sampwidth=2):
        self.requests = []
        self.fail_on = fail_on
        self.delay = delay
        self.sampwidth = sampwidth
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), self.handler())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def url(self):
        return f'http://127.0.0.1:{self.server.server_address[1]}'

    def handler(engine):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path == '/readyz':
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'ok')
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self):
                length = int(self.headers.get('Content-Length') or 0)
                payload = json.loads(self.rfile.read(length) or b'{}')
                engine.requests.append(payload)
                if engine.delay:
                    import time
                    time.sleep(engine.delay)
                text = payload.get('text', '')
                if engine.fail_on and engine.fail_on in text:
                    self.send_response(500)
                    self.end_headers()
                    return
                audio = wav_bytes(sampwidth=engine.sampwidth)
                body = json.dumps({'audio_b64': base64.b64encode(audio).decode()}).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        return Handler

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


def section_file(folder, name, title, body, number=None):
    folder.mkdir(parents=True, exist_ok=True)
    front = ['---', f'title: "{title}"']
    if number:
        front.append(f'number: "{number}"')
    front += ['---', '', f'# {title}', '', '## Ziel des Abschnitts', '', 'Offen.', '', '## Manuskript', '', body, '']
    path = folder / name
    path.write_text('\n'.join(front), encoding='utf-8')
    return path


def make_chapter(root, sections=3, extra=''):
    chapter = root / 'chapters' / '01-testkapitel'
    sentences = [
        'Der erste Satz steht hier. Er hat **fett** und *kursiv* und bleibt lesbar.',
        'Ein Satz mit [Verweis](https://example.org/seite) und `Code`.',
        '| Etikett | Bedeutung |\n| --- | --- |\n| Faul | Start fällt schwer |',
    ]
    for number in range(1, sections + 1):
        body = sentences[(number - 1) % len(sentences)] + (extra if number == 1 else '')
        section_file(chapter / 'sections', f'{number:02}-abschnitt-{number}.md',
                     f'Abschnitt {number}', body, f'1.{number}')
    (chapter / 'README.md').write_text('# Kapitel 1 – Testkapitel\n\n## Quellen\n\n- Bleibt unverändert.\n',
                                       encoding='utf-8')
    return chapter


def run_args(chapter, output, engine, **kw):
    values = {'deadline-seconds': '600', 'engine-ref': ENGINE_REF, 'tag': 'hoerbuch-01-testkapitel',
              'model': hb.MODEL['name'], 'voice': 'Juri', 'vollstaendig': 'true'}
    values.update({name.replace('_', '-'): value for name, value in kw.items()})
    args = ['run', '--chapter', str(chapter), '--output', str(output), '--engine', engine]
    for name, value in values.items():
        args += [f'--{name}', value]
    return args


class TextTest(unittest.TestCase):
    def section(self, body, title='Titel'):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        return section_file(tmp, 'abschnitt.md', title, body)

    def test_marker_und_notizen_bleiben_draussen(self):
        path = self.section('Ein Satz. *[QUELLE PRÜFEN: Band 2]* Und [MEDIZIN PRÜFEN: vorsichtig] weiter.\n\n'
                            '*[PLATZHALTER-ANEKDOTE: eigenes Erlebnis]* Ende.')
        info = hb.section_text(path)
        self.assertEqual(info['markers'], 3)
        self.assertNotIn('PRÜFEN', info['text'])
        self.assertNotIn('PLATZHALTER', info['text'])
        self.assertNotIn('eigenes Erlebnis', info['text'])
        self.assertIn('Ein Satz. Und weiter.', info['text'])

    def test_tabelle_wird_zu_saetzen(self):
        info = hb.section_text(self.section('Vorher:\n\n| Etikett | Was dahinter steckt |\n| --- | --- |\n'
                                            '| Faul | Start fällt schwer |\n\nNachher.'))
        self.assertIn('Etikett: Was dahinter steckt.', info['text'])
        self.assertIn('Faul: Start fällt schwer.', info['text'])
        self.assertNotIn('|', info['text'])
        self.assertNotIn('---', info['text'])

    def test_ueberschrift_und_titel_bleiben(self):
        info = hb.section_text(self.section('### Zwischenschritt\n\nText danach.'))
        self.assertTrue(info['text'].startswith('Titel.'))
        self.assertIn('Zwischenschritt', info['text'])
        self.assertNotIn('###', info['text'])

    def test_verweis_und_bild_ohne_adresse(self):
        info = hb.section_text(self.section('Siehe [die Quelle](https://example.org/x) und '
                                            '![Das Bild](bild.png).'))
        self.assertIn('die Quelle', info['text'])
        self.assertIn('Das Bild', info['text'])
        self.assertNotIn('example.org', info['text'])
        self.assertNotIn('bild.png', info['text'])

    def test_nur_manuskript_wird_gelesen(self):
        path = self.section('Der Satz.')
        text = path.read_text(encoding='utf-8').replace('## Ziel des Abschnitts\n\nOffen.',
                                                        '## Ziel des Abschnitts\n\nNur eine Notiz.')
        path.write_text(text, encoding='utf-8')
        self.assertNotIn('Nur eine Notiz', hb.section_text(path)['text'])

    def test_kopfbereich_und_quellen_unveraendert(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        path = self.section('Text.')
        before = path.read_bytes()
        hb.section_text(path)
        self.assertEqual(before, path.read_bytes())

    def test_wortvergleich_erkennt_ausgelassenes_wort(self):
        path = self.section('Eins zwei drei vier fünf.')
        with mock.patch.object(hb, 'spoken', return_value='Eins zwei vier fünf.'):
            with self.assertRaises(hb.HoerbuchError) as error:
                hb.section_text(path)
        self.assertIn('weicht vom Manuskript ab', str(error.exception))

    def test_wortvergleich_erkennt_doppeltes_wort(self):
        path = self.section('Eins zwei drei.')
        with mock.patch.object(hb, 'spoken', return_value='Eins zwei zwei drei.'):
            with self.assertRaises(hb.HoerbuchError):
                hb.section_text(path)

    def test_wortvergleich_ignoriert_auszeichnung_und_marker(self):
        path = self.section('**Fett** und [QUELLE PRÜFEN: x] *kursiv* mit [Link](http://a.b/c).')
        result = hb.compare(path)
        self.assertTrue(result['gleich'], result['erste_abweichung'])
        self.assertEqual(result['markers'], 1)
        self.assertGreater(result['words'], 4)

    def test_abgleich_echter_abschnitte(self):
        fixture = Path('/workspace/project/GhostWriter/tests/fixtures')
        sections = sorted(fixture.glob('*/chapters/*/sections/*.md')) if fixture.is_dir() else []
        if not sections:
            self.skipTest('Testbuch des Kerns nicht vorhanden')
        for path in sections:
            with self.subTest(section=path.name):
                self.assertTrue(hb.compare(path)['gleich'])

    def test_zahlen_und_umlaute_bleiben(self):
        info = hb.section_text(self.section('Über 3,5 Stunden und 200.000 EUR – Größe zählt.'))
        self.assertIn('Über 3,5 Stunden und 200.000 EUR', info['text'])

    def test_ohne_manuskript_klare_meldung(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        path = tmp / 'x.md'
        path.write_text('---\ntitle: "X"\n---\n\n# X\n\nNur Notizen.\n', encoding='utf-8')
        with self.assertRaises(hb.HoerbuchError) as error:
            hb.section_text(path)
        self.assertIn('## Manuskript', str(error.exception))


class WavTest(unittest.TestCase):
    def test_schreiben_und_lesen_mit_pruefsumme(self):
        data = hb.build_wav((1, 2, 24000), b'\x00\x01' * 100, hb.text_tag('a' * 64))
        params, frames, comment = hb.wav_parts(data)
        self.assertEqual(params, (1, 2, 24000))
        self.assertEqual(len(frames), 200)
        self.assertEqual(hb.comment_sha(comment), 'a' * 64)
        with wave.open(io.BytesIO(data), 'rb') as handle:      # bleibt ein gültiges WAV
            self.assertEqual(handle.getnframes(), 100)

    def test_wiederverwendung_nur_bei_gleichem_text(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        target = tmp / 'abschnitt-01.wav'
        target.write_bytes(hb.build_wav((1, 2, 24000), b'\x00\x01' * 2400, hb.text_tag('b' * 64)))
        self.assertIsNotNone(hb.read_audio_section(target, 'b' * 64))
        self.assertIsNone(hb.read_audio_section(target, 'c' * 64))

    def test_kaputte_datei_wird_nicht_uebernommen(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        target = tmp / 'abschnitt-01.wav'
        target.write_bytes(b'kein wav')
        self.assertIsNone(hb.read_audio_section(target, 'd' * 64))


class RunTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.chapter = make_chapter(self.root)
        self.out = self.root / 'ergebnis'
        patcher = mock.patch.object(hb, 'make_mp3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_vollstaendiges_kapitel(self):
        with Engine() as engine:
            code = hb.main(run_args(self.chapter, self.out, engine.url))
        self.assertEqual(code, 0)
        for name in ('lesetext.txt', 'abschnitte.json', 'messwerte.json', 'hoerbuch.yml',
                     'abschnitt-01.wav', 'abschnitt-03.wav', 'kapitel.wav'):
            self.assertTrue((self.out / name).is_file(), name)
        self.assertEqual(len(engine.requests), 3)
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertEqual(meta['title'], 'Kapitel 1 – Testkapitel')
        self.assertTrue(meta['vollstaendig'])
        self.assertEqual(meta['model_revision'], hb.MODEL['revision'])
        self.assertEqual(meta['decoder']['revision'], hb.DECODER['revision'])
        self.assertEqual(meta['engine']['ref'], ENGINE_REF)
        self.assertEqual(meta['tag'], 'hoerbuch-01-testkapitel')
        self.assertEqual(len(meta['sections']), 3)
        self.assertEqual(meta['license']['attribution'], 'Powered by TontaubeV1')
        rows = json.loads((self.out / 'abschnitte.json').read_text(encoding='utf-8'))
        self.assertTrue(all(row['text_sha256'] and row['words'] > 0 for row in rows))
        with wave.open(str(self.out / 'kapitel.wav'), 'rb') as handle:
            self.assertGreater(handle.getnframes(), 3 * 0.2 * 24000)

    def test_engine_bekommt_text_ohne_marker(self):
        with Engine() as engine:
            hb.main(run_args(self.chapter, self.out, engine.url))
        text = engine.requests[0]['text']
        self.assertEqual(engine.requests[0]['language'], 'german')
        self.assertEqual(engine.requests[0]['voice_path'], 'samples/Juri.mp3')
        self.assertEqual(engine.requests[0]['verbalizer'], 'off')
        self.assertNotIn('**', text)

    def test_zweiter_lauf_nimmt_wieder_auf(self):
        with Engine() as engine:
            hb.main(run_args(self.chapter, self.out, engine.url))
            first = len(engine.requests)
            code = hb.main(run_args(self.chapter, self.out, engine.url))
            second = len(engine.requests)
        self.assertEqual(code, 0)
        self.assertEqual(first, 3)
        self.assertEqual(second, 3, 'unveränderte Abschnitte dürfen keinen neuen Auftrag auslösen')
        rows = json.loads((self.out / 'abschnitte.json').read_text(encoding='utf-8'))
        self.assertTrue(all(row['reused'] for row in rows))

    def test_geaenderter_abschnitt_wird_neu_vertont(self):
        with Engine() as engine:
            hb.main(run_args(self.chapter, self.out, engine.url))
            path = self.chapter / 'sections' / '02-abschnitt-2.md'
            path.write_text(path.read_text(encoding='utf-8').replace('Ein Satz mit', 'Ein neuer Satz mit'),
                            encoding='utf-8')
            before = len(engine.requests)
            code = hb.main(run_args(self.chapter, self.out, engine.url))
            after = len(engine.requests)
        self.assertEqual(code, 0)
        self.assertEqual(after - before, 1)
        rows = json.loads((self.out / 'abschnitte.json').read_text(encoding='utf-8'))
        self.assertFalse(rows[1]['reused'])
        self.assertTrue(rows[0]['reused'] and rows[2]['reused'])

    def test_teil_lauf_ohne_kapiteldateien(self):
        file = self.chapter / 'sections' / '02-abschnitt-2.md'
        with Engine() as engine:
            code = hb.main(run_args(self.chapter, self.out, engine.url, section=str(file),
                                    vollstaendig='false'))
        self.assertEqual(code, 0)
        self.assertEqual(len(engine.requests), 1)
        self.assertTrue((self.out / 'abschnitt-02.wav').is_file())
        self.assertFalse((self.out / 'kapitel.wav').exists())
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertFalse(meta['vollstaendig'])
        self.assertFalse(meta['audio'])

    def test_teil_lauf_nutzt_stabile_nummer(self):
        file = self.chapter / 'sections' / '03-abschnitt-3.md'
        with Engine() as engine:
            hb.main(run_args(self.chapter, self.out, engine.url, section=str(file), vollstaendig='false'))
        self.assertTrue((self.out / 'abschnitt-03.wav').is_file())
        self.assertFalse((self.out / 'abschnitt-01.wav').exists())

    def test_laufzeitgrenze_vor_dem_ersten_abschnitt(self):
        with Engine() as engine, mock.patch.object(hb, 'TIMEOUT_MIN_SECONDS', 1000):
            code = hb.main(run_args(self.chapter, self.out, engine.url, deadline_seconds='10'))
        self.assertEqual(code, 1)
        self.assertEqual(engine.requests, [])
        self.assertFalse((self.out / 'abschnitt-01.wav').exists())
        report = json.loads((self.out / 'messwerte.json').read_text(encoding='utf-8'))
        self.assertEqual(report['status'], 'Laufzeitgrenze erreicht')

    def test_laufzeitgrenze_haelt_mitten_im_kapitel_an(self):
        chapter = make_chapter(self.root / 'lang', sections=5)
        with Engine(delay=0.2) as engine, mock.patch.object(hb, 'TIMEOUT_MIN_SECONDS', 0.35):
            code = hb.main(run_args(chapter, self.out, engine.url, deadline_seconds='1'))
        self.assertEqual(code, 1)
        self.assertTrue(engine.requests)
        written = sorted(path.name for path in self.out.glob('abschnitt-*.wav'))
        self.assertTrue(written)
        self.assertLess(len(written), 5)
        self.assertFalse((self.out / 'kapitel.wav').exists())
        report = json.loads((self.out / 'messwerte.json').read_text(encoding='utf-8'))
        self.assertEqual(report['status'], 'Laufzeitgrenze erreicht')
        self.assertGreater(report['failed'], 0)

    def test_engine_fehler_bricht_ab(self):
        with Engine(fail_on='erste') as engine:
            code = hb.main(run_args(self.chapter, self.out, engine.url))
        self.assertEqual(code, 1)
        report = json.loads((self.out / 'messwerte.json').read_text(encoding='utf-8'))
        self.assertEqual(report['failed'], 1)

    def test_anderes_audioformat_wird_abgelehnt(self):
        """Die Engine liefert 32-Bit-PCM: Abbruch mit Meldung, bevor eine Datei entsteht."""
        with Engine(sampwidth=4) as engine:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = hb.main(run_args(self.chapter, self.out, engine.url))
        self.assertEqual(code, 1)
        self.assertIn('erwartet wird 16-Bit-PCM', stderr.getvalue())
        self.assertEqual(len(engine.requests), 1)
        self.assertFalse((self.out / 'abschnitt-01.wav').exists())
        self.assertFalse((self.out / 'kapitel.wav').exists())

    def test_engine_nicht_erreichbar(self):
        code = hb.main(run_args(self.chapter, self.out, 'http://127.0.0.1:9'))
        self.assertEqual(code, 1)
        self.assertFalse((self.out / 'abschnitt-01.wav').exists())

    def test_fremder_abschnitt_ist_ein_aufruffehler(self):
        other = make_chapter(self.root / 'anderes')
        with Engine() as engine:
            code = hb.main(run_args(self.chapter, self.out, engine.url,
                                    section=str(other / 'sections' / '01-abschnitt-1.md')))
        self.assertEqual(code, 2)
        self.assertEqual(engine.requests, [])

    def test_unbekanntes_kapitel(self):
        with Engine() as engine:
            code = hb.main(run_args(self.root / 'gibtsnicht', self.out, engine.url))
        self.assertEqual(code, 1)

    def test_lesetext_und_metadaten_enthalten_keinen_audioinhalt(self):
        with Engine() as engine:
            hb.main(run_args(self.chapter, self.out, engine.url))
        self.assertNotIn('audio_b64', (self.out / 'lesetext.txt').read_text(encoding='utf-8'))
        names = sorted(path.name for path in self.out.iterdir())
        self.assertEqual(names, ['abschnitt-01.wav', 'abschnitt-02.wav', 'abschnitt-03.wav',
                                 'abschnitte.json', 'hoerbuch.yml', 'kapitel.wav', 'lesetext.txt',
                                 'messwerte.json'])

    def test_prepare_ohne_engine(self):
        code = hb.main(['prepare', '--chapter', str(self.chapter), '--output', str(self.out)])
        self.assertEqual(code, 0)
        self.assertIn('Abschnitt 1', (self.out / 'lesetext.txt').read_text(encoding='utf-8'))

    def test_check_meldet_gleich(self):
        code = hb.main(['check', '--chapter', str(self.chapter)])
        self.assertEqual(code, 0)


def book_meta(root, figures=(), places=(), terms=()):
    """Buchangaben für die Aussprache anlegen: Figuren (ghostwriter.yml), Orte, Begriffsliste (#75)."""
    root.mkdir(parents=True, exist_ok=True)
    config = {'project': {'title': 'Testbuch'}}
    if figures:
        config['characters'] = [{'id': f'char-{name.lower()}', 'name': name,
                                 'path': f'characters/char-{name.lower()}.md'} for name in figures]
    (root / 'ghostwriter.yml').write_text(hb.yaml.safe_dump(config, allow_unicode=True), encoding='utf-8')
    if places:
        (root / 'story').mkdir(exist_ok=True)
        (root / 'story' / 'places.yml').write_text(hb.yaml.safe_dump(
            {'places': [{'id': f'pl-{name.lower()}', 'name': name} for name in places]}, allow_unicode=True),
            encoding='utf-8')
    if terms:
        (root / 'translation').mkdir(exist_ok=True)
        (root / 'translation' / 'terms.yml').write_text(hb.yaml.safe_dump(
            {'language': 'en', 'terms': [{'source': source, 'target': target, 'kind': kind}
                                         for source, target, kind in terms]}, allow_unicode=True),
            encoding='utf-8')
    return root


class AusspracheTest(unittest.TestCase):
    """Aussprache aus der Begriffsliste: vorab bestätigt, im Buch gespeichert, im Lesetext eingesetzt."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.chapter = make_chapter(self.root)
        self.out = self.root / 'ergebnis'
        patcher = mock.patch.object(hb, 'make_mp3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def pronunciation(self, *pairs, von='Peter'):
        for begriff, sprech in pairs:
            self.assertEqual(hb.main(['aussprache', '--buch', str(self.root), '--setzen', begriff,
                                      '--sprech', sprech, '--von', von]), 0)

    def test_begriffe_aus_begriffsliste_figuren_und_orten(self):
        book_meta(self.root, figures=('Moira',), places=('Tannbach',),
                  terms=(('Hirnforschung', 'brain research', 'term'), ('Du', 'you', 'address'),
                         ('Synapse', 'synapse', 'keep'), ('Moira', 'Moira', 'name')))
        terms = hb.book_terms(self.root)
        self.assertEqual([item['begriff'] for item in terms], ['Hirnforschung', 'Moira', 'Tannbach'])
        self.assertEqual([item['quelle'] for item in terms], ['Begriff', 'Figur', 'Ort'])

    def test_sprechweise_wird_eingesetzt_und_gezaehlt(self):
        entries = hb.load_pronunciation(self.root)
        self.assertEqual(entries, {})
        self.pronunciation(('Moira', 'Moi-ra'))
        entries = hb.load_pronunciation(self.root)
        text, applied = hb.apply_pronunciation('Moira und moira und Moira.', entries)
        self.assertEqual(text, 'Moi-ra und Moi-ra und Moi-ra.')
        self.assertEqual(applied, [{'begriff': 'Moira', 'sprech': 'Moi-ra', 'anzahl': 3}])

    def test_laengster_begriff_gewinnt_und_nichts_wird_doppelt_ersetzt(self):
        self.pronunciation(('Tannbach', 'Tannbach'), ('Tannbacher Höhe', 'Hö-he'), ('Mira', 'X'))
        entries = hb.load_pronunciation(self.root)
        entries['moira'] = {'begriff': 'Moira', 'sprech': 'Mira', 'von': '', 'am': '', 'notiz': ''}
        text, _ = hb.apply_pronunciation('Die Tannbacher Höhe und Moira.', entries)
        self.assertEqual(text, 'Die Hö-he und Mira.', 'kein Ersetzen im Ersetzten')

    def test_wortvergleich_prueft_das_manuskript_nicht_die_sprechweise(self):
        path = self.root / 'chapters' / '01-testkapitel' / 'sections' / '01-abschnitt-1.md'
        path.write_text(path.read_text(encoding='utf-8').replace('Der erste Satz steht hier.',
                                                                  'Moira geht nach Tannbach.'),
                        encoding='utf-8')
        ohne = hb.section_text(path)
        entries = {'moira': {'begriff': 'Moira', 'sprech': 'Moi ra', 'von': 'Peter', 'am': '', 'notiz': ''}}
        mit = hb.section_text(path, entries)      # Sprechweise zerlegt das Wort in zwei
        self.assertIn('Moi ra geht', mit['text'])
        self.assertNotEqual(ohne['sha256'], mit['sha256'])
        self.assertEqual(mit['aussprache'], [{'begriff': 'Moira', 'sprech': 'Moi ra', 'anzahl': 1}])
        self.assertTrue(hb.compare(path)['gleich'])

    def test_offene_begriffe_halten_den_lauf_an_der_freigabe(self):
        book_meta(self.root, figures=('Moira',))
        path = self.root / 'chapters' / '01-testkapitel' / 'sections' / '01-abschnitt-1.md'
        path.write_text(path.read_text(encoding='utf-8').replace('Der erste Satz steht hier.',
                                                                  'Moira geht los.'), encoding='utf-8')
        self.assertEqual(hb.main(['aussprache', '--buch', str(self.root), '--chapter',
                                  str(self.chapter), '--offen']), 1)
        self.pronunciation(('Moira', 'Moi-ra'))
        self.assertEqual(hb.main(['aussprache', '--buch', str(self.root), '--chapter',
                                  str(self.chapter), '--offen']), 0)

    def test_aussprache_steht_im_lesetext_und_in_den_metadaten(self):
        book_meta(self.root, figures=('Moira',))
        path = self.root / 'chapters' / '01-testkapitel' / 'sections' / '01-abschnitt-1.md'
        path.write_text(path.read_text(encoding='utf-8').replace('Der erste Satz steht hier.',
                                                                  'Moira geht los.'), encoding='utf-8')
        self.pronunciation(('Moira', 'Moi-ra'))
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root))), 0)
        self.assertIn('Moi-ra geht los', engine.requests[0]['text'])
        self.assertIn('Moi-ra geht los', (self.out / 'lesetext.txt').read_text(encoding='utf-8'))
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertEqual(meta['aussprache']['angewandt'],
                         [{'begriff': 'Moira', 'sprech': 'Moi-ra', 'anzahl': 1}])
        self.assertEqual(meta['aussprache']['offen'], [])
        self.assertEqual(meta['aussprache']['datei'], 'exports/hoerbuch/aussprache.yml')

    def test_unbestaetigte_begriffe_stehen_als_hinweis_in_den_metadaten(self):
        book_meta(self.root, figures=('Moira',))
        path = self.root / 'chapters' / '01-testkapitel' / 'sections' / '01-abschnitt-1.md'
        path.write_text(path.read_text(encoding='utf-8').replace('Der erste Satz steht hier.',
                                                                  'Moira geht los.'), encoding='utf-8')
        stdout = io.StringIO()
        with Engine() as engine, contextlib.redirect_stdout(stdout):
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root))), 0)
        self.assertIn('::warning::Aussprache noch nicht bestätigt: Moira', stdout.getvalue())
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertEqual(meta['aussprache']['offen'], ['Moira'])
        self.assertEqual(meta['aussprache']['angewandt'], [])

    def test_geaenderte_aussprache_wird_neu_vertont(self):
        book_meta(self.root, figures=('Moira',))
        path = self.root / 'chapters' / '01-testkapitel' / 'sections' / '01-abschnitt-1.md'
        path.write_text(path.read_text(encoding='utf-8').replace('Der erste Satz steht hier.',
                                                                  'Moira geht los.'), encoding='utf-8')
        self.pronunciation(('Moira', 'Moi-ra'))
        with Engine() as engine:
            hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root)))
            self.pronunciation(('Moira', 'Mo-ira'))
            before = len(engine.requests)
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root))), 0)
        self.assertEqual(len(engine.requests) - before, 1, 'neue Sprechweise ist neuer Text')
        self.assertIn('Mo-ira geht los', engine.requests[-1]['text'])

    def test_ohne_liste_bleibt_der_lesetext_wie_bisher(self):
        code = hb.main(['prepare', '--chapter', str(self.chapter), '--output', str(self.out),
                        '--buch', str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn('Der erste Satz steht hier.', (self.out / 'lesetext.txt').read_text(encoding='utf-8'))
        self.assertFalse((self.root / 'exports' / 'hoerbuch' / 'aussprache.yml').exists())

    def test_setzen_und_entfernen(self):
        self.pronunciation(('Moira', 'Moi-ra'))
        path = self.root / 'exports' / 'hoerbuch' / 'aussprache.yml'
        data = hb.yaml.safe_load(path.read_text(encoding='utf-8'))
        self.assertEqual(data['terms'][0]['begriff'], 'Moira')
        self.assertEqual(data['terms'][0]['sprech'], 'Moi-ra')
        self.assertEqual(data['terms'][0]['von'], 'Peter')
        self.assertRegex(data['terms'][0]['am'], r'^\d{4}-\d{2}-\d{2}$')
        self.assertEqual(hb.main(['aussprache', '--buch', str(self.root), '--entfernen', 'Moira']), 0)
        self.assertEqual(hb.load_pronunciation(self.root), {})
        self.assertEqual(hb.main(['aussprache', '--buch', str(self.root), '--entfernen', 'Moira']), 2)

    def test_setzen_braucht_eine_sprechweise(self):
        self.assertEqual(hb.main(['aussprache', '--buch', str(self.root), '--setzen', 'Moira']), 2)


class FreigabeTest(unittest.TestCase):
    """Freigabe je Kapitel: erst nach vollständiger Vertonung, nach Hörkontrolle, im Buch gespeichert."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.chapter = make_chapter(self.root)
        self.out = self.root / 'exports' / 'hoerbuch' / '01-testkapitel'
        patcher = mock.patch.object(hb, 'make_mp3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def freigabe(self, *extra):
        return hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root), *extra])

    def vertonen(self, **kw):
        with Engine() as engine:
            code = hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root), **kw))
        self.assertEqual(code, 0)
        return hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))

    def test_ohne_freigabe_ist_das_kapitel_offen(self):
        self.assertEqual(self.freigabe(), 1)
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(self.freigabe(), 1)
        self.assertIn('nicht freigegeben', stdout.getvalue())

    def test_freigabe_nach_der_hoerkontrolle(self):
        meta = self.vertonen()
        self.assertEqual(self.freigabe('--setzen', '--von', 'Peter'), 0)
        data = hb.yaml.safe_load((self.out / 'freigabe.yml').read_text(encoding='utf-8'))
        self.assertEqual(data['stand'], meta['stand'])
        self.assertEqual(data['von'], 'Peter')
        self.assertEqual(data['abschnitte'], 3)
        self.assertEqual(self.freigabe(), 0)
        self.assertEqual(self.vertonen()['freigabe']['status'], 'freigegeben')

    def test_freigabe_braucht_einen_namen(self):
        self.vertonen()
        self.assertEqual(self.freigabe('--setzen'), 2)

    def test_freigabe_erst_nach_der_vertonung(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(self.freigabe('--setzen', '--von', 'Peter'), 1)
        self.assertIn('ist nicht vertont', stderr.getvalue())

    def test_freigabe_erst_fuer_das_ganze_kapitel(self):
        file = self.chapter / 'sections' / '01-abschnitt-1.md'
        self.vertonen(section=str(file), vollstaendig='false')
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(self.freigabe('--setzen', '--von', 'Peter'), 1)
        self.assertIn('nur teilweise vertont', stderr.getvalue())

    def test_geaenderter_text_macht_die_freigabe_veraltet(self):
        self.vertonen()
        self.assertEqual(self.freigabe('--setzen', '--von', 'Peter'), 0)
        path = self.chapter / 'sections' / '02-abschnitt-2.md'
        path.write_text(path.read_text(encoding='utf-8').replace('Ein Satz mit', 'Ein neuer Satz mit'),
                        encoding='utf-8')
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(self.freigabe(), 1)
        self.assertIn('Freigabe veraltet', stdout.getvalue())
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(self.freigabe('--setzen', '--von', 'Peter'), 1)
        self.assertIn('Stand passt nicht', stderr.getvalue())
        self.assertEqual(self.vertonen()['freigabe']['status'], 'veraltet')

    def test_freigabe_zuruecknehmen(self):
        self.vertonen()
        self.assertEqual(self.freigabe('--setzen', '--von', 'Peter'), 0)
        self.assertEqual(self.freigabe('--zuruecknehmen'), 0)
        self.assertFalse((self.out / 'freigabe.yml').exists())
        self.assertEqual(self.freigabe(), 1)
        self.assertEqual(self.freigabe('--zuruecknehmen'), 0)

    def test_freigabe_erst_nach_bestaetigter_aussprache(self):
        book_meta(self.root, figures=('Moira',))
        path = self.chapter / 'sections' / '01-abschnitt-1.md'
        path.write_text(path.read_text(encoding='utf-8').replace('Der erste Satz steht hier.',
                                                                  'Moira geht los.'), encoding='utf-8')
        self.vertonen()
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(self.freigabe('--setzen', '--von', 'Peter'), 1)
        self.assertIn('Aussprache zuerst bestätigen', stderr.getvalue())
        self.assertEqual(hb.main(['aussprache', '--buch', str(self.root), '--setzen', 'Moira',
                                  '--sprech', 'Moi-ra', '--von', 'Peter']), 0)
        self.vertonen()      # neuer Lesetext, also neu vertonen
        self.assertEqual(self.freigabe('--setzen', '--von', 'Peter'), 0)


class PluginTest(unittest.TestCase):
    def test_pflichtdateien(self):
        for name in ('plugin.yml', 'README.md', 'README.en.md', 'ANLEITUNG.md', 'ANLEITUNG.en.md',
                     'scripts/hoerbuch.py', 'scripts/hoerbuch_sprecher.py'):
            self.assertTrue((PLUGIN / name).is_file(), name)

    def test_kennung_und_version(self):
        meta = hb.yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertEqual(meta['name'], 'hoerbuch')
        self.assertEqual(meta['version'], '0.3.0')
        self.assertEqual(meta['title']['de'], 'Hörbuch')
        self.assertEqual(meta['title']['en'], 'Audiobook')
        self.assertEqual(meta['commands'][0]['short'], 'HB')
        for token in ('run', 'prepare', 'check', 'assemble', 'aussprache', 'freigabe', 'stimmen', 'kosten'):
            self.assertIn(token, meta['capabilities']['scripts'])
        self.assertEqual(meta['secrets'], ['ELEVENLABS_API_KEY'])
        self.assertEqual(meta['ghostwriter'], '>=2.2')

    def test_feste_revisionen_sind_commits(self):
        for revision in (hb.MODEL['revision'], hb.DECODER['revision']):
            self.assertRegex(revision, r'^[0-9a-f]{40}$')

    def test_keine_gewichte_oder_stimmen_im_repo(self):
        forbidden = ('*.bin', '*.safetensors', '*.wav', '*.mp3', '*.voice.bin', '*.pt', '*.onnx')
        found = [path.name for pattern in forbidden for path in PLUGIN.rglob(pattern)]
        self.assertEqual(found, [])

    def test_doku_nennt_lizenzauflagen(self):
        text = (PLUGIN / 'README.md').read_text(encoding='utf-8')
        self.assertIn('Tontaube Community Model License 1.0', text)
        self.assertIn('200.000 EUR', text)
        self.assertIn('Powered by TontaubeV1', text)
        self.assertIn(hb.MODEL['revision'], text)
        self.assertIn(hb.DECODER['revision'], text)
        self.assertIn('KI-Stimme', text)
        self.assertIn('Trainingsmaterial', text)

    def test_englische_doku_nennt_lizenzauflagen(self):
        text = (PLUGIN / 'README.en.md').read_text(encoding='utf-8')
        self.assertIn('Tontaube Community Model License 1.0', text)
        self.assertIn('200,000 EUR', text)
        self.assertIn('Powered by TontaubeV1', text)
        self.assertIn('AI voice', text)

    def test_tontaube_nicht_im_namen(self):
        meta = hb.yaml.safe_load((PLUGIN / 'plugin.yml').read_text(encoding='utf-8'))
        self.assertNotIn('tontaube', meta['name'].lower())
        self.assertNotIn('Tontaube', meta['title']['de'] + meta['title']['en'])

    def test_anleitung_verweist_auf_gegenstueck(self):
        self.assertIn('README.en.md', (PLUGIN / 'README.md').read_text(encoding='utf-8'))
        self.assertIn('README.md', (PLUGIN / 'README.en.md').read_text(encoding='utf-8'))


class SchnittstelleTest(unittest.TestCase):
    """Der Kern-Ablauf (hoerbuch.yml) ruft genau diese Form auf."""

    def test_kernaufruf_wird_verstanden(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        chapter = make_chapter(root, sections=1)
        args = ['run', '--chapter', str(chapter), '--output', str(root / 'out'),
                '--engine', 'http://127.0.0.1:8080', '--deadline-seconds', '18000',
                '--model', 'TontaubeV1.1-Turbo', '--voice', 'Juri', '--engine-ref', ENGINE_REF,
                '--tag', 'hoerbuch-01-testkapitel', '--run-url', 'https://example.org/run/1',
                '--vollstaendig', 'true', '--section', str(chapter / 'sections' / '01-abschnitt-1.md')]
        with mock.patch('sys.argv', ['hoerbuch.py'] + args), \
                mock.patch.object(hb, 'run', wraps=hb.run) as called, \
                mock.patch.object(hb, 'engine_ready', return_value=True), \
                mock.patch.object(hb, 'synthesize', return_value=((1, 2, 24000), b'\x00\x01' * 100)), \
                mock.patch.object(hb, 'make_mp3', return_value=None):
            self.assertEqual(hb.main(), 0)
        self.assertTrue(called.called)
        meta = hb.yaml.safe_load((root / 'out' / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertEqual(meta['run'], 'https://example.org/run/1')
        self.assertEqual(meta['model'], 'TontaubeV1.1-Turbo')
        self.assertEqual(meta['voice'], 'Juri')

    def test_metadaten_haben_die_felder_des_kerns(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        chapter = make_chapter(root, sections=1)
        with Engine() as engine:
            hb.main(run_args(chapter, root / 'out', engine.url))
        meta = hb.yaml.safe_load((root / 'out' / 'hoerbuch.yml').read_text(encoding='utf-8'))
        for field in ('chapter', 'folder', 'title', 'tag', 'model', 'voice', 'engine', 'sections',
                      'vollstaendig', 'audio', 'generated_at', 'run'):
            self.assertIn(field, meta)
        self.assertEqual(meta['chapter'], chapter.as_posix())
        self.assertEqual(meta['folder'], '01-testkapitel')


def cast_file(root, dialoge=True, erzaehler=('Juri', 'el-erzaehler-01'),
              figuren=(('Moira', 'Mina', 'el-moira-01'),)):
    """Stimmen je Figur im Buch anlegen (exports/hoerbuch/stimmen.yml)."""
    folder = root / 'exports' / 'hoerbuch'
    folder.mkdir(parents=True, exist_ok=True)
    data = {'version': 1, 'dialoge': dialoge,
            'erzaehler': {'lokal': erzaehler[0], 'elevenlabs': erzaehler[1]},
            'figuren': [{'figur': name, 'lokal': lokal, 'elevenlabs': eleven}
                        for name, lokal, eleven in figuren]}
    path = folder / 'stimmen.yml'
    path.write_text(hb.yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding='utf-8')
    return path


def price_file(root, preis=0.15, waehrung='EUR', quelle='https://example.org/preise', am='2027-01-01'):
    """Preis je 1000 Zeichen im Buch hinterlegen; das Plugin erfindet keinen Preis."""
    folder = root / 'exports' / 'hoerbuch'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'preise.yml'
    path.write_text(hb.yaml.safe_dump({'version': 1, 'preise': [
        {'dienst': 'elevenlabs', 'modell': '', 'preis_je_1000_zeichen': preis, 'waehrung': waehrung,
         'quelle': quelle, 'geprueft_am': am}]}, allow_unicode=True, sort_keys=False), encoding='utf-8')
    return path


def dialogue_section(root, text='„Komm mit!“, sagte Moira. Dann ging sie los.'):
    chapter = root / 'chapters' / '01-testkapitel'
    section_file(chapter / 'sections', '01-abschnitt-1.md', 'Abschnitt 1', text, '1.1')
    return chapter


class ElevenLabs:
    """Nachgebildeter Dienst: nimmt Aufträge an, liefert rohes 16-Bit-PCM und zählt die Aufrufe."""

    def __init__(self, status=200, voices=None):
        self.calls = []
        self.status = status
        self.voices = voices if voices is not None else [
            {'name': 'Moira', 'voice_id': 'el-moira-01', 'category': 'premade'}]
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), self.handler())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def url(self):
        return f'http://127.0.0.1:{self.server.server_address[1]}'

    def handler(service):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                service.calls.append({'method': 'GET', 'path': self.path,
                                      'key': self.headers.get('xi-api-key'), 'payload': None})
                body = json.dumps({'voices': service.voices}).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                length = int(self.headers.get('Content-Length') or 0)
                payload = json.loads(self.rfile.read(length) or b'{}')
                service.calls.append({'method': 'POST', 'path': self.path,
                                      'key': self.headers.get('xi-api-key'), 'payload': payload})
                if service.status != 200:
                    self.send_response(service.status)
                    self.end_headers()
                    return
                audio = b'\x00\x01' * 2400            # 0,1 s bei 24 kHz, 16 Bit, mono
                self.send_response(200)
                self.send_header('Content-Type', 'audio/pcm')
                self.send_header('Content-Length', str(len(audio)))
                self.end_headers()
                self.wfile.write(audio)
        return Handler

    def posts(self):
        return [call for call in self.calls if call['method'] == 'POST']

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


class StimmenTest(unittest.TestCase):
    """Stimmen je Figur: Zuordnung im Buch, unklare Sprecher als Erzähler und sichtbar gemeldet."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.chapter = dialogue_section(self.root)
        self.out = self.root / 'ergebnis'
        patcher = mock.patch.object(hb, 'make_mp3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def figures(self, *names):
        return {name.casefold(): {'figur': name} for name in names}

    def test_zuordnung_nur_bei_ausdruecklicher_zuschreibung(self):
        parts, unclear = hb.sprecher.split_dialogue(
            'Moira ging los. „Komm mit!“, sagte Moira. Danach Stille.', self.figures('Moira'))
        self.assertEqual([part['sprecher'] for part in parts], ['Erzähler', 'Moira', 'Erzähler'])
        self.assertEqual(parts[1]['text'], 'Komm mit!')
        self.assertEqual(unclear, [])

    def test_unklarer_sprecher_wird_erzaehler_und_gemeldet(self):
        parts, unclear = hb.sprecher.split_dialogue('„Komm mit!“, sagte jemand.', self.figures('Moira'))
        self.assertEqual({part['sprecher'] for part in parts}, {'Erzähler'})
        self.assertTrue(parts[0]['unklar'])
        self.assertEqual(len(unclear), 1)
        self.assertIn('keine Sprechweise', unclear[0]['grund'])
        self.assertEqual(unclear[0]['absatz'], 1)

    def test_zwei_figuren_in_einem_satz_sind_unklar(self):
        parts, unclear = hb.sprecher.split_dialogue('„Komm!“, sagte Moira zu Peter.',
                                                    self.figures('Moira', 'Peter'))
        self.assertEqual({part['sprecher'] for part in parts}, {'Erzähler'})
        self.assertIn('mehrere Sprecher', unclear[0]['grund'])

    def test_ohne_anfuehrungszeichen_bleibt_alles_erzaehltext(self):
        parts, unclear = hb.sprecher.split_dialogue('Nur Erzähltext ohne Rede.', self.figures('Moira'))
        self.assertEqual([part['sprecher'] for part in parts], ['Erzähler'])
        self.assertEqual(unclear, [])

    def test_offenes_anfuehrungszeichen_wird_gemeldet(self):
        parts, unclear = hb.sprecher.split_dialogue('Sie sagte „Komm mit.', self.figures('Moira'))
        self.assertEqual(len(unclear), 1)
        self.assertIn('ohne Gegenstück', unclear[0]['grund'])
        self.assertEqual(''.join(part['text'] for part in parts).strip(), 'Sie sagte „Komm mit.')

    def test_stimmen_setzen_entfernen_und_anzeigen(self):
        self.assertEqual(hb.main(['stimmen', '--buch', str(self.root), '--setzen', 'Moira',
                                  '--stimme', 'Mina', '--dienst', 'lokal', '--von', 'Peter']), 0)
        data = hb.yaml.safe_load((self.root / 'exports' / 'hoerbuch' / 'stimmen.yml').read_text(encoding='utf-8'))
        self.assertEqual(data['figuren'][0]['figur'], 'Moira')
        self.assertEqual(data['figuren'][0]['lokal'], 'Mina')
        self.assertEqual(data['figuren'][0]['von'], 'Peter')
        self.assertEqual(hb.main(['stimmen', '--buch', str(self.root), '--setzen', 'Erzähler',
                                  '--stimme', 'Juri', '--dienst', 'lokal']), 0)
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(hb.main(['stimmen', '--buch', str(self.root), '--dienst', 'lokal']), 0)
        self.assertIn('Moira: Mina', stdout.getvalue())
        self.assertIn('Erzähler: Juri', stdout.getvalue())
        self.assertEqual(hb.main(['stimmen', '--buch', str(self.root), '--entfernen', 'Moira',
                                  '--dienst', 'lokal']), 0)
        self.assertEqual(hb.sprecher.load_cast(self.root)['figuren'], {})
        self.assertEqual(hb.main(['stimmen', '--buch', str(self.root), '--entfernen', 'Moira',
                                  '--dienst', 'lokal']), 1)

    def test_dialoge_mit_stimmen_je_figur(self):
        cast_file(self.root, dialoge=True)
        with Engine() as engine:
            code = hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root)))
        self.assertEqual(code, 0)
        voices = [request['voice_path'] for request in engine.requests]
        self.assertIn('samples/Juri.mp3', voices)
        self.assertIn('samples/Mina.mp3', voices)
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertTrue(meta['sprecher']['an'])
        self.assertEqual([row['sprecher'] for row in meta['sprecher']['sprecher']], ['Erzähler', 'Moira'])
        self.assertEqual(meta['sprecher']['unklar'], [])
        self.assertEqual(meta['sections'][0]['sprecher'][1], {'sprecher': 'Moira', 'stimme': 'Mina'})

    def test_unklare_stelle_steht_als_warnung_und_in_den_metadaten(self):
        cast_file(self.root, dialoge=True)
        dialogue_section(self.root, '„Komm mit!“, sagte jemand.')
        stdout = io.StringIO()
        with Engine() as engine, contextlib.redirect_stdout(stdout):
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root))), 0)
        self.assertIn('::warning::Unklarer Sprecher', stdout.getvalue())
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertEqual(len(meta['sprecher']['unklar']), 1)
        self.assertEqual(meta['sprecher']['unklar'][0]['abschnitt'], 1)
        self.assertEqual(meta['sections'][0]['unklar'], 1)
        self.assertEqual({request['voice_path'] for request in engine.requests},
                         {'samples/Juri.mp3'}, 'ohne klaren Sprecher spricht der Erzähler')

    def test_dialoge_bleiben_aus_ohne_einschalten(self):
        cast_file(self.root, dialoge=False)
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root))), 0)
        self.assertEqual(len(engine.requests), 1)
        self.assertEqual(engine.requests[0]['voice_path'], 'samples/Juri.mp3')
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertFalse(meta['sprecher']['an'])

    def test_dialoge_lassen_sich_mit_schalter_einschalten(self):
        cast_file(self.root, dialoge=False)
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root),
                                              dialog='true')), 0)
        self.assertIn('samples/Mina.mp3', [request['voice_path'] for request in engine.requests])

    def test_geaenderte_figurstimme_wird_neu_vertont(self):
        cast_file(self.root, dialoge=True)
        with Engine() as engine:
            hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root)))
            self.assertEqual(hb.main(['stimmen', '--buch', str(self.root), '--setzen', 'Moira',
                                      '--stimme', 'Mara', '--dienst', 'lokal']), 0)
            before = len(engine.requests)
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root))), 0)
        self.assertGreater(len(engine.requests), before, 'neue Stimme ist neuer Text')
        self.assertIn('samples/Mara.mp3', [request['voice_path'] for request in engine.requests])

    def test_freigabe_erkennt_geaenderte_stimme(self):
        cast_file(self.root, dialoge=True)
        out = self.root / 'exports' / 'hoerbuch' / '01-testkapitel'
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, out, engine.url, buch=str(self.root))), 0)
        self.assertEqual(hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root),
                                  '--setzen', '--von', 'Peter']), 0)
        self.assertEqual(hb.main(['stimmen', '--buch', str(self.root), '--setzen', 'Moira',
                                  '--stimme', 'Mara', '--dienst', 'lokal']), 0)
        self.assertEqual(hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root)]), 1)


class DienstTest(unittest.TestCase):
    """Weiterer Sprachdienst über den Schlüssel des Nutzers: Kosten vorab, Bestätigung, kein Schlüssel in Ausgaben."""

    KEY = 'geheim-testschluessel-123'

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.chapter = make_chapter(self.root, sections=2)
        self.out = self.root / 'exports' / 'hoerbuch' / self.chapter.name    # dort sucht `freigabe`
        patcher = mock.patch.object(hb, 'make_mp3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)
        cast_file(self.root, dialoge=False)
        self.environ = mock.patch.dict('os.environ', {'ELEVENLABS_API_KEY': self.KEY})
        self.environ.start()
        self.addCleanup(self.environ.stop)

    def args(self, **kw):
        values = dict(dienst='elevenlabs', voice='el-erzaehler-01', engine='http://127.0.0.1:9',
                      dienst_modell='elevenlabs-model')
        values.update(kw)
        return run_args(self.chapter, self.out, values.pop('engine'), buch=str(self.root), **values)

    def test_ohne_bestaetigung_startet_nichts(self):
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = hb.main(self.args())
            self.assertEqual(code, 3)
            self.assertEqual(service.posts(), [])
        self.assertIn('Bestätigung nötig', stdout.getvalue())
        self.assertIn('Zeichen', stdout.getvalue())
        self.assertIn('nichts wurde gesprochen', stderr.getvalue())
        self.assertFalse((self.out / 'abschnitt-01.wav').exists())

    def test_falsche_marke_startet_nichts(self):
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = hb.main(self.args(kosten_bestaetigt='0000000000000000'))
        self.assertEqual(code, 3)
        self.assertEqual(service.posts(), [])

    def test_mit_marke_wird_gesprochen(self):
        price_file(self.root)
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                preview = hb.main(self.args())
                self.assertEqual(preview, 3)
                mark = self.mark(stdout.getvalue())
                code = hb.main(self.args(kosten_bestaetigt=mark))
        self.assertEqual(code, 0)
        posts = service.posts()
        self.assertEqual(len(posts), 2)
        self.assertEqual(posts[0]['key'], self.KEY)
        self.assertIn('/v1/text-to-speech/el-erzaehler-01', posts[0]['path'])
        self.assertIn('output_format=pcm_24000', posts[0]['path'])
        self.assertEqual(posts[0]['payload']['model_id'], 'elevenlabs-model')
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertEqual(meta['dienst'], 'elevenlabs')
        self.assertEqual(meta['voice'], 'el-erzaehler-01')
        self.assertTrue(meta['kosten']['bestaetigt'])
        self.assertEqual(meta['kosten']['preis']['quelle'], 'https://example.org/preise')
        self.assertGreater(meta['kosten']['zeichen'], 0)
        with wave.open(str(self.out / 'abschnitt-01.wav'), 'rb') as handle:
            self.assertEqual(handle.getframerate(), 24000)
            self.assertGreater(handle.getnframes(), 0)

    def mark(self, output):
        match = re.search(r'--kosten-bestaetigt ([0-9a-f]+)', output)
        self.assertIsNotNone(match, output)
        return match.group(1)

    def test_schluessel_steht_in_keiner_datei_und_keiner_ausgabe(self):
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                hb.main(self.args())
                mark = self.mark(stdout.getvalue())
                self.assertEqual(hb.main(self.args(kosten_bestaetigt=mark)), 0)
        self.assertNotIn(self.KEY, stdout.getvalue())
        self.assertNotIn(self.KEY, stderr.getvalue())
        for path in self.out.iterdir():
            self.assertNotIn(self.KEY, path.read_bytes().decode('utf-8', 'replace'), path.name)
        for path in self.root.rglob('*.yml'):
            self.assertNotIn(self.KEY, path.read_text(encoding='utf-8'), path.name)

    def test_fehlender_schluessel_klare_meldung(self):
        with mock.patch.dict('os.environ', {}, clear=True):
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = hb.main(self.args())
        self.assertEqual(code, 1)
        self.assertIn('ELEVENLABS_API_KEY', stderr.getvalue())
        self.assertIn('lokale Engine bleibt die Vorgabe', stderr.getvalue())
        self.assertFalse((self.out / 'abschnitt-01.wav').exists())

    def test_ablehnung_des_dienstes_ohne_schluessel_in_der_meldung(self):
        with ElevenLabs(status=401) as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout):
                hb.main(self.args())
            with contextlib.redirect_stderr(stderr):
                code = hb.main(self.args(kosten_bestaetigt=self.mark(stdout.getvalue())))
        self.assertEqual(code, 1)
        self.assertIn('HTTP 401', stderr.getvalue())
        self.assertNotIn(self.KEY, stderr.getvalue())

    def test_kosten_ohne_preis_im_buch_erfinden_keine_zahl(self):
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(hb.main(['kosten', '--chapter', str(self.chapter), '--buch', str(self.root),
                                          '--dienst', 'elevenlabs', '--voice', 'el-erzaehler-01']), 0)
        text = stdout.getvalue()
        self.assertIn('kein Preis hinterlegt', text)
        self.assertIn('keine Schätzung', text)
        self.assertNotIn('EUR', text)

    def test_kosten_mit_preis_nennen_quelle_und_summe(self):
        price_file(self.root)
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(hb.main(['kosten', '--chapter', str(self.chapter), '--buch', str(self.root),
                                          '--dienst', 'elevenlabs', '--voice', 'el-erzaehler-01']), 0)
        text = stdout.getvalue()
        self.assertIn('0.15 EUR je 1000 Zeichen', text)
        self.assertIn('https://example.org/preise', text)
        self.assertIn('geprüft 2027-01-01', text)
        self.assertIn('geschätzt', text)
        self.assertFalse((self.root / 'exports' / 'hoerbuch' / '01-testkapitel' / 'lesetext.txt').exists(),
                         'kosten schreibt nichts')

    def test_stimmenliste_kommt_vom_dienst(self):
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(hb.main(['stimmen', '--buch', str(self.root), '--dienst', 'elevenlabs',
                                          '--liste']), 0)
        self.assertIn('Moira: el-moira-01', stdout.getvalue())
        self.assertEqual(service.calls[0]['key'], self.KEY)

    def test_lokale_engine_bleibt_die_vorgabe(self):
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root))), 0)
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertEqual(meta['dienst'], 'lokal')
        self.assertTrue(meta['kosten']['bestaetigt'])


class EinzelstelleTest(unittest.TestCase):
    """Einzelne Stellen neu erzeugen: derselbe Aufruf mit --neu, ohne das ganze Kapitel zu wiederholen."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.chapter = make_chapter(self.root)
        self.out = self.root / 'ergebnis'
        patcher = mock.patch.object(hb, 'make_mp3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_neu_erzeugt_nur_die_gewaehlte_stelle(self):
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url)), 0)
            before = len(engine.requests)
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, neu='2')), 0)
            self.assertEqual(len(engine.requests) - before, 1)
            self.assertIn('Ein Satz mit', engine.requests[-1]['text'])
        rows = json.loads((self.out / 'abschnitte.json').read_text(encoding='utf-8'))
        self.assertFalse(rows[1]['reused'])
        self.assertTrue(rows[0]['reused'] and rows[2]['reused'])

    def test_neu_ohne_angabe_nimmt_wieder_auf(self):
        with Engine() as engine:
            hb.main(run_args(self.chapter, self.out, engine.url))
            before = len(engine.requests)
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url)), 0)
        self.assertEqual(len(engine.requests), before)


class DialogSchalterTest(unittest.TestCase):
    """`--dialog true|false` überstimmt das Buch; ohne Angabe gilt stimmen.yml."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.chapter = dialogue_section(self.root)
        self.out = self.root / 'ergebnis'
        patcher = mock.patch.object(hb, 'make_mp3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def plan(self, *extra):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = hb.main(['kosten', '--chapter', str(self.chapter), '--buch', str(self.root),
                            '--json', *extra])
        self.assertEqual(code, 0, stdout.getvalue())
        return json.loads(stdout.getvalue())['sprecher']['an']

    def test_false_schaltet_dialoge_aus(self):
        cast_file(self.root, dialoge=True)
        self.assertFalse(self.plan('--dialog', 'false'))
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root),
                                              dialog='false')), 0)
        self.assertEqual({request['voice_path'] for request in engine.requests}, {'samples/Juri.mp3'})
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertFalse(meta['sprecher']['an'])

    def test_true_schaltet_dialoge_ein(self):
        cast_file(self.root, dialoge=False)
        self.assertTrue(self.plan('--dialog', 'true'))
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root),
                                              dialog='true')), 0)
        self.assertIn('samples/Mina.mp3', [request['voice_path'] for request in engine.requests])

    def test_ohne_angabe_gilt_das_buch(self):
        cast_file(self.root, dialoge=True)
        self.assertTrue(self.plan())
        cast_file(self.root, dialoge=False)
        self.assertFalse(self.plan())


class DienstWechselTest(unittest.TestCase):
    """Wiederverwendet wird nur, was mit demselben Dienst, derselben Stimme und demselben Dienstmodell entstand."""

    KEY = 'geheim-testschluessel-123'

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.chapter = make_chapter(self.root, sections=2)
        self.out = self.root / 'exports' / 'hoerbuch' / self.chapter.name    # dort sucht `freigabe`
        patcher = mock.patch.object(hb, 'make_mp3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)
        cast_file(self.root, dialoge=False)
        environ = mock.patch.dict('os.environ', {'ELEVENLABS_API_KEY': self.KEY})
        environ.start()
        self.addCleanup(environ.stop)

    def args(self, **kw):
        values = dict(dienst='elevenlabs', voice='el-erzaehler-01', engine='http://127.0.0.1:9',
                      dienst_modell=hb.sprecher.ELEVENLABS_MODELL)
        values.update(kw)
        return run_args(self.chapter, self.out, values.pop('engine'), buch=str(self.root), **values)

    def speak(self, service, **kw):
        """Einen Dienstlauf mit Bestätigungsmarke fahren; liefert den Aufruf zurück."""
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(hb.main(self.args(**kw)), 3)
        mark = re.search(r'--kosten-bestaetigt ([0-9a-f]+)', stdout.getvalue()).group(1)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(hb.main(self.args(kosten_bestaetigt=mark, **kw)), 0)
        return service

    def plan(self, *extra):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(hb.main(['kosten', '--chapter', str(self.chapter), '--buch', str(self.root),
                                      '--output', str(self.out), '--json', *extra]), 0)
        return json.loads(stdout.getvalue())['kosten']

    def test_lokal_nach_elevenlabs_ist_neu(self):
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root))), 0)
        self.assertEqual(self.plan('--dienst', 'lokal')['neu'], [], 'lokal bleibt wiederverwendbar')
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            kosten = self.plan('--dienst', 'elevenlabs', '--voice', 'el-erzaehler-01')
            self.assertEqual(kosten['neu'], [1, 2], 'anderer Dienst heißt neu')
            self.assertEqual(kosten['wiederverwendet'], [])
            self.speak(service)
            self.assertEqual(len(service.posts()), 2)

    def test_zurueck_auf_lokal_ist_neu(self):
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            self.speak(service)
        self.assertEqual(self.plan('--dienst', 'lokal')['neu'], [1, 2], 'Rückweg ist auch neu')
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            self.assertEqual(self.plan('--dienst', 'elevenlabs', '--voice', 'el-erzaehler-01')['neu'], [],
                             'derselbe Dienst nimmt wieder auf')

    def test_stimmenwechsel_beim_dienst_ist_neu(self):
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            self.speak(service)
            self.assertEqual(self.plan('--dienst', 'elevenlabs', '--voice', 'el-erzaehler-02')['neu'], [1, 2])
            self.assertEqual(self.plan('--dienst', 'elevenlabs', '--voice', 'el-erzaehler-01')['neu'], [])

    def test_modellwechsel_beim_dienst_ist_neu(self):
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            self.speak(service)
            self.assertEqual(self.plan('--dienst', 'elevenlabs', '--voice', 'el-erzaehler-01')['neu'], [],
                             'gleiches Modell nimmt wieder auf')
            self.assertEqual(self.plan('--dienst', 'elevenlabs', '--voice', 'el-erzaehler-01',
                                       '--dienst-modell', 'anderes-modell')['neu'], [1, 2])

    def test_freigabe_nach_dienstlauf_ohne_dialoge(self):
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            self.speak(service)
        self.assertEqual(hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root),
                                  '--setzen', '--von', 'Peter']), 0)
        self.assertEqual(hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root)]), 0)
        with ElevenLabs() as service, mock.patch.object(hb.sprecher, 'ELEVENLABS_BASE', service.url):
            self.speak(service, voice='el-erzaehler-02')
        self.assertEqual(hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root)]), 1,
                         'andere Stimme macht die Freigabe veraltet')

    def test_abschnitte_aus_020_bleiben_gueltig(self):
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root))), 0)
        self.assertEqual(self.plan('--dienst', 'lokal')['neu'], [])
        meta_path = self.out / 'hoerbuch.yml'
        meta = hb.yaml.safe_load(meta_path.read_text(encoding='utf-8'))
        for key in ('dienst', 'dienst_modell', 'sprecher'):      # Stand aus 0.2.0: diese Angaben fehlen
            meta.pop(key, None)
        meta_path.write_text(hb.yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding='utf-8')
        self.assertEqual(hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root),
                                  '--setzen', '--von', 'Peter']), 0)
        self.assertEqual(hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root)]), 0)


class ErzaehlerstimmeTest(unittest.TestCase):
    """Die Erzählerstimme aus dem Buch gilt auch ohne `--voice`; ohne Eintrag bleibt die Vorgabe."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.chapter = make_chapter(self.root, sections=2)
        self.out = self.root / 'exports' / 'hoerbuch' / self.chapter.name
        patcher = mock.patch.object(hb, 'make_mp3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_stimme_aus_dem_buch_wird_gesprochen(self):
        cast_file(self.root, dialoge=False, erzaehler=('Mina', 'el-erzaehler-01'))
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root),
                                              voice='')), 0)
        self.assertEqual({request['voice_path'] for request in engine.requests}, {'samples/Mina.mp3'})
        meta = hb.yaml.safe_load((self.out / 'hoerbuch.yml').read_text(encoding='utf-8'))
        self.assertEqual(meta['voice'], 'Mina')
        self.assertEqual(meta['sprecher']['stimme'], 'Mina')

    def test_ohne_eintrag_bleiben_abschnitte_aus_020_gueltig(self):
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root),
                                              voice='')), 0)
        self.assertEqual({request['voice_path'] for request in engine.requests}, {'samples/Juri.mp3'})
        meta_path = self.out / 'hoerbuch.yml'
        meta = hb.yaml.safe_load(meta_path.read_text(encoding='utf-8'))
        self.assertEqual(meta['voice'], hb.DEFAULT_VOICE)
        for key in ('dienst', 'dienst_modell', 'sprecher'):      # Stand aus 0.2.0
            meta.pop(key, None)
        meta_path.write_text(hb.yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding='utf-8')
        self.assertEqual(hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root),
                                  '--setzen', '--von', 'Peter']), 0)
        self.assertEqual(hb.main(['freigabe', '--chapter', str(self.chapter), '--buch', str(self.root)]), 0)
        with Engine() as engine:
            self.assertEqual(hb.main(run_args(self.chapter, self.out, engine.url, buch=str(self.root),
                                              voice='')), 0)
            self.assertEqual(len(engine.requests), 0, 'nichts neu vertonen')


if __name__ == '__main__':
    unittest.main()
