"""Plugin figuren: Figurenbild-Skript (portiert aus dem Kern, ohne Kernimport): Bildstil, Prompt, Varianten, Prüfung."""
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / 'scripts'))
import figurenbild  # noqa: E402

PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?'
       b'\x00\x05\xfe\x02\xfe\xa7\x9a\x9d\xd1\x00\x00\x00\x00IEND\xaeB`\x82')

PROFILE = '---\nid: {id}\nname: "{name}"\nrole: main\n{extra}---\n\n# {name}\n\n## Beschreibung\n{description}\n\n## Notizen\n<Platzhalter>\n'


def schema(name):
    return Draft202012Validator(json.loads((PLUGIN / 'schemas' / name).read_text(encoding='utf-8')))


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.base = self.tmp / 'buch'
        (self.base / 'characters').mkdir(parents=True)
        figures = [
            {'id': 'char-strolchi', 'name': 'Strolchi', 'path': 'characters/char-strolchi.md', 'extra': '', 'description': '<Beschreibung>'},
            {'id': 'char-opi', 'name': 'Opi', 'path': 'characters/char-opi.md', 'extra': 'age: "78"\nappearance: "groß, weißer Bart"\nvisual: "grüner Filzhut"\n',
             'description': 'Ein alter Herr.'}]
        for f in figures:
            (self.base / f['path']).write_text(PROFILE.format(**f), encoding='utf-8')
        (self.base / 'ghostwriter.yml').write_text(yaml.safe_dump({'project': {'title_short': 'T'}, 'characters': [
            {k: f[k] for k in ('id', 'name', 'path')} for f in figures]}, allow_unicode=True), encoding='utf-8')
        (self.tmp / 'bild.png').write_bytes(PNG)
        (self.tmp / 'prompt.txt').write_text('Porträt von Opi, grüner Filzhut. Keine Beschriftung.', encoding='utf-8')

    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = figurenbild.main([str(self.base), *args])
        return code, out.getvalue()

    def add_image(self, figure='opi', **kw):
        args = ['variante', figure, str(self.tmp / 'bild.png'), '--prompt-datei', str(self.tmp / 'prompt.txt')]
        for k, v in kw.items():
            args += [f'--{k.replace("_", "-")}', v] if not isinstance(v, list) else [x for i in v for x in (f'--{k}', i)]
        return self.run_cli(*args)


class FigurenbildTest(Base):
    def test_style_set_show_and_series_inheritance(self):
        self.assertIn('Noch kein Bildstil', self.run_cli('stil')[1])
        code, _ = self.run_cli('stil', 'set', json.dumps({'medium': 'foto', 'licht': 'weiches Licht', 'ausschluesse': 'Glamour, Retusche'}))
        self.assertEqual(code, 0)
        stored = yaml.safe_load((self.base / 'images/stil.yml').read_text())
        self.assertEqual(stored['ausschluesse'], ['Glamour', 'Retusche'])
        self.assertEqual(list(schema('image-style.schema.json').iter_errors(stored)), [])
        series = self.tmp / 'stil.yml'
        series.write_text(yaml.safe_dump({'medium': 'comic', 'farbigkeit': 'gedämpft'}), encoding='utf-8')
        style, origin = figurenbild.merged_style(self.base, series)
        self.assertEqual((style['medium'], style['farbigkeit']), ('foto', 'gedämpft'))   # Band überschreibt, erbt den Rest
        self.assertEqual((origin['medium'], origin['farbigkeit']), ('buch', 'serie'))
        self.assertEqual(self.run_cli('stil', 'set', json.dumps({'medium': 'ölgemälde'}))[0], 2)        # unbekanntes Medium
        self.assertEqual(self.run_cli('stil', 'set', json.dumps({'erzaehlstimme': 'ich'}))[0], 2)        # kein Platz für Erzählstimme
        self.run_cli('stil', 'set', json.dumps({'farbigkeit': 'warm'}))
        self.assertEqual(yaml.safe_load((self.base / 'images/stil.yml').read_text())['medium'], 'foto')  # ergänzt, nicht ersetzt

    def test_prompt_separates_profile_author_and_design(self):
        self.run_cli('stil', 'set', json.dumps({'medium': 'foto', 'licht': 'weiches Licht'}))
        code, out = self.run_cli('prompt', 'opi', '--kleidung', 'Strickjacke, Rostrot', '--json')
        data = json.loads(out)
        self.assertEqual((data['herkunft']['aussehen'], data['herkunft']['merkmale'], data['herkunft']['kleidung'], data['herkunft']['stil']),
                         ('profil', 'profil', 'autor', 'bildgestaltung'))
        self.assertIn('weißer Bart', data['prompt'])
        self.assertIn('fotorealistisch', data['prompt'])
        self.assertIn('Keine Beschriftung', data['prompt'])
        self.assertEqual(data['offen'], ['ausdruck', 'ort'])                         # nicht im Profil: Vorschlag, kein Manuskriptfakt
        self.assertIn('Noch offen', self.run_cli('prompt', 'Opi')[1])
        self.assertEqual(self.run_cli('prompt', 'gibtsnicht')[0], 2)
        self.assertNotIn('Rostrot', (self.base / 'characters/char-opi.md').read_text())   # das Profil bleibt unberührt

    def test_variante_keeps_original_prompt_checksum_and_change_links_input(self):
        code, out = self.add_image(kleidung='Strickjacke', werkzeug='Chat-Bilddienst')
        self.assertEqual(code, 0, out)
        data = yaml.safe_load((self.base / 'characters/char-opi/bilder.yml').read_text())
        first = data['bilder'][0]
        self.assertEqual((first['id'], first['art'], first['status'], first['modell']), ('bild-001', 'erzeugung', 'idee', 'unbekannt'))
        self.assertEqual(first['werkzeug'], 'Chat-Bilddienst')
        self.assertIn('grüner Filzhut', first['prompt'])
        self.assertTrue((self.base / 'characters/char-opi' / first['datei']).is_file())
        self.assertEqual(self.add_image(art='aenderung')[0], 2)
        self.assertEqual(self.add_image(art='aenderung', eingabe=['bild-009'])[0], 2)
        self.assertEqual(self.add_image(art='aenderung', eingabe=['bild-001'])[0], 0)
        data = yaml.safe_load((self.base / 'characters/char-opi/bilder.yml').read_text())
        self.assertEqual(list(schema('figure-images.schema.json').iter_errors(data)), [])
        self.assertEqual([(i['id'], i['eingabe']) for i in data['bilder']], [('bild-001', []), ('bild-002', ['bild-001'])])
        self.assertEqual(data['bilder'][0]['sha256'], figurenbild.sha256(self.base / 'characters/char-opi' / data['bilder'][0]['datei']))
        self.assertEqual(self.run_cli('variante', 'opi', str(self.tmp / 'bild.png'))[0], 2)   # ohne Prompt kein Bild
        self.assertEqual(self.add_image(status='referenz')[0], 2)                             # neue Bilder sind nicht gleich „referenz“

    def test_reference_needs_approval_and_check_finds_changes_and_same_clothing(self):
        self.add_image('opi', kleidung='Strickjacke Rostrot')
        self.add_image('strolchi', kleidung='strickjacke rostrot')
        self.assertEqual(self.run_cli('waehlen', 'opi', 'bild-001', '--status', 'gewaehlt')[0], 0)
        self.assertEqual(self.run_cli('waehlen', 'strolchi', 'bild-001', '--status', 'gewaehlt')[0], 0)
        self.assertEqual(self.run_cli('waehlen', 'opi', 'bild-001', '--status', 'referenz')[0], 2)                   # keine Freigabe
        self.assertEqual(self.run_cli('waehlen', 'opi', 'bild-001', '--status', 'referenz', '--referenz', 'ref-img-001')[0], 2)
        folder = self.base / 'reference-images'
        folder.mkdir()
        (folder / 'ref-img-001.yml').write_text('id: ref-img-001\nstatus: stored\n', encoding='utf-8')
        self.assertEqual(self.run_cli('waehlen', 'opi', 'bild-001', '--status', 'referenz', '--referenz', 'ref-img-001')[0], 2)   # nur gespeichert
        (folder / 'ref-img-001.yml').write_text('id: ref-img-001\nstatus: approved\n', encoding='utf-8')
        self.assertEqual(self.run_cli('waehlen', 'opi', 'bild-001', '--status', 'referenz', '--referenz', '../x')[0], 2)
        self.assertEqual(self.run_cli('waehlen', 'opi', 'bild-001', '--status', 'referenz', '--referenz', 'ref-img-001')[0], 0)
        self.run_cli('waehlen', 'opi', 'bild-001', '--status', 'gewaehlt')
        code, out = self.run_cli('pruefen')
        self.assertEqual(code, 1)
        self.assertIn('gleiche Kleidung', out)
        (self.base / 'characters/char-opi/bilder/bild-001.png').write_bytes(PNG + b'x')
        self.assertIn('Prüfsumme weicht ab', self.run_cli('pruefen')[1])

    def test_liste_and_missing_data(self):
        self.assertIn('Keine Figurenbilder', self.run_cli('liste')[1])
        self.add_image()
        self.assertIn('bild-001', self.run_cli('liste', 'opi')[1])
        self.assertEqual(json.loads(self.run_cli('liste', '--json')[1])[0]['figur'], 'char-opi')
        (self.base / 'ghostwriter.yml').unlink()
        self.assertEqual(self.run_cli('liste')[0], 2)


if __name__ == '__main__':
    unittest.main()
