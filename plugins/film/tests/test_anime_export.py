"""Plugin film: Exportadapter für claude-make-an-anime (ploeffler/GhostWriter#523)."""
import contextlib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / 'scripts'))

import anime_export as ax  # noqa: E402

SKRIPT = PLUGIN / 'scripts' / 'anime_export.py'


def schreibe(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path


def buch_bauen(root, sprache='de', git=True, remote=None):
    """Kleines Buchgerüst: ein Kapitel, ein Abschnitt, zwei Figuren, ein Ort, Stil, eine Referenz, ein Film."""
    buch = Path(root) / 'buch'
    (buch / 'chapters' / '01-ankunft' / 'sections').mkdir(parents=True)
    for unter in ('characters', 'story', 'images', 'reference-images', 'plugins/film/teaser'):
        (buch / unter).mkdir(parents=True, exist_ok=True)

    schreibe(buch / 'ghostwriter.yml', yaml.safe_dump({
        'project': {'title': 'Nebelprobe', 'language': sprache},
        'structure': {'chapters': [{'id': 'ch-01-ankunft', 'title': 'Ankunft', 'path': 'chapters/01-ankunft',
                                    'sections': [
                                        {'id': 'sec-01-01-nebel', 'title': 'Am Ufer',
                                         'path': 'chapters/01-ankunft/sections/01-nebel.md'},
                                        {'id': 'sec-01-02-licht', 'title': 'Licht',
                                         'path': 'chapters/01-ankunft/sections/02-licht.md'}]}]},
    }, allow_unicode=True, sort_keys=False))
    schreibe(buch / 'chapters/01-ankunft/sections/01-nebel.md',
             '---\nid: sec-01-01-nebel\nnumber: "1.1"\ntitle: Am Ufer\nstatus: writing\nfact_check: optional\n'
             'characters: [char-mira, char-hans]\napprovals:\n  writing: true\n  section: false\n---\n\n'
             '# 1.1 Am Ufer\n\n## Ziel des Abschnitts\n\nOffen.\n\n## Manuskript\n\n'
             'Der Nebel lag auf dem Wasser, als Mira den Steg betrat.\n')
    schreibe(buch / 'chapters/01-ankunft/sections/02-licht.md',
             '---\nid: sec-01-02-licht\nnumber: "1.2"\ntitle: Licht\nstatus: writing\nfact_check: optional\n'
             'approvals:\n  writing: true\n  section: true\n---\n\n## Manuskript\n\nDas Licht kam zurück.\n')
    schreibe(buch / 'characters/char-mira.md',
             '---\nid: char-mira\nname: Mira\nrole: main\nage: "34"\nshort: Eine Frau, die am Hafen arbeitet.\n'
             'appearance: Kurze dunkle Haare, Ölzeug, feste Stiefel.\ntraits: [wortkarg, aufmerksam]\n---\n\nText.\n')
    schreibe(buch / 'characters/char-hans.md', '---\nid: char-hans\nname: Hans\nrole: supporting\n---\n\nText.\n')
    schreibe(buch / 'story/places.yml', yaml.safe_dump({'places': [
        {'id': 'pl-steg', 'name': 'Steg', 'kind': 'Anleger', 'short': 'Ein alter Holzsteg im Morgennebel.',
         'sections': ['sec-01-01-nebel']},
        {'id': 'pl-hof', 'name': 'Hof', 'kind': 'Hof', 'short': 'Ein leerer Hof.', 'sections': ['sec-01-02-licht']},
    ]}, allow_unicode=True, sort_keys=False))
    schreibe(buch / 'images/stil.yml', yaml.safe_dump({
        'medium': 'illustration', 'realismus': 'naturalistisch', 'farbigkeit': 'gedämpft',
        'licht': 'weiches Morgenlicht', 'merkmale': ['weite Flächen'], 'ausschluesse': ['unscharfe Gesichter'],
        'freitext': 'Norddeutsche Küste, ruhige Kadragen.'}, allow_unicode=True, sort_keys=False))
    (buch / 'reference-images' / 'ref-img-mira-34.png').write_bytes(b'\x89PNG\r\n\x1a\nfake')
    schreibe(buch / 'reference-images/ref-img-mira-34.yml', yaml.safe_dump({
        'id': 'ref-img-mira-34', 'file': 'ref-img-mira-34.png', 'caption': 'Mira, 34',
        'description': 'Porträt von vorn', 'roles': ['visual_reference'], 'status': 'approved',
        'origin': 'provided', 'license': '', 'consent': '', 'created_at': '2027-01-01T10:00:00Z',
        'links': [{'kind': 'person', 'id': 'char-mira'}]}, allow_unicode=True, sort_keys=False))
    schreibe(buch / 'reference-images/ref-img-hof.yml', yaml.safe_dump({
        'id': 'ref-img-hof', 'file': 'ref-img-hof.png', 'caption': 'Hof', 'description': 'Hof von oben',
        'roles': ['visual_reference'], 'status': 'stored', 'origin': 'generated', 'license': 'eigene Aufnahme',
        'created_at': '2027-01-01T10:00:00Z', 'links': [{'kind': 'place', 'id': 'pl-hof'}]},
        allow_unicode=True, sort_keys=False))
    (buch / 'reference-images' / 'ref-img-hof.png').write_bytes(b'\x89PNG\r\n\x1a\nfake2')

    schreibe(buch / 'plugins/film/teaser/film.yml', yaml.safe_dump({
        'id': 'teaser-nebel', 'title': 'Nebelprobe',
        'format': {'ratio': '16:9', 'width': 1920, 'height': 1080}, 'fps': 24,
        'characters': [{'name': 'Mira', 'adult': True}, {'name': 'Hans', 'adult': True}],
        'music': {'file': '', 'bpm': 100, 'offset': 0, 'rights': 'ungeklärt'},
        'dialogue': [{'name': 'mira-1', 'character': 'Mira', 'at': 1.5, 'text': 'Der Nebel bleibt.'},
                     {'name': 'hans-1', 'character': 'Hans', 'at': 3.0, 'text': 'Immer.', 'vo': True}],
        'shots': [
            {'id': 's01', 'title': 'Steg', 'duration': 3.0, 'native_seconds': 5.0,
             'camera': 'halbtotale, ruhig', 'location': 'Steg', 'characters': ['Mira'],
             'action': 'Mira tritt auf den Steg', 'stays': 'Haltung und Nebel bleiben',
             'moves': 'nur der Kopf dreht sich', 'start_image': 'images/film/s01-anfang.png'},
            {'id': 's02', 'title': 'Blick', 'duration': 2.0, 'camera': 'nah', 'location': 'Steg',
             'characters': ['Mira', 'Hans'], 'action': 'Mira sieht Hans an',
             'stays': 'Positionen bleiben', 'moves': 'nur die Augen',
             'start_image': 'images/film/s02-anfang.png', 'end_image': 'images/film/s02-ende.png'},
            {'id': 's03', 'title': 'Titel', 'duration': 1.0, 'color': '#000000'},
        ]}, allow_unicode=True, sort_keys=False))
    schreibe(buch / 'plugins/film/teaser/budget.yml', yaml.safe_dump(
        {'limit_usd': 2.0, 'price_usd': 0.1, 'reserve_calls': 2, 'calls': []}, allow_unicode=True, sort_keys=False))

    if git:
        for befehl in (['init', '-q'], ['config', 'user.email', 'test@example.org'],
                       ['config', 'user.name', 'Test'], ['add', '.'], ['commit', '-qm', 'Buchstand']):
            subprocess.run(['git', '-C', str(buch), *befehl], check=True, capture_output=True)
        if remote:
            subprocess.run(['git', '-C', str(buch), 'remote', 'add', 'origin', remote], check=True,
                           capture_output=True)
    return buch


def export(buch, *args):
    return ax.main([str(buch), 'export', '--film', 'teaser', '--abschnitte', 'sec-01-01-nebel',
                    '--stand', '2027-01-02', *args])


def paket(buch, name='anime-teaser'):
    return Path(buch) / 'exports' / 'film' / name


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.buch = buch_bauen(self.tmp)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_paket_enthaelt_das_zielschema(self):
        self.assertEqual(export(self.buch, '--referenzen', 'ref-img-mira-34'), 3)
        p = paket(self.buch)
        for rel in ('story.md', 'config/style.md', 'config/cast.yml', 'config/generations.rb',
                    'prompts/mira-ref-v1/01_ref_base.txt', 'prompts/hans-ref-v1/01_ref_base.txt',
                    'prompts/steg-loc-v1/01_ref_base.txt', 'prompts/teaser-nebel-s01/02_keyframes.yml',
                    'prompts/teaser-nebel-s01/03_dialogue.yml', 'prompts/teaser-nebel-s01/04_shots.yml',
                    'docs/BRIEF.md', 'docs/PLAN.md', 'docs/FEHLT.md', 'herkunft.yml'):
            self.assertTrue((p / rel).is_file(), rel)
        self.assertIn('Der Nebel lag auf dem Wasser', (p / 'story.md').read_text(encoding='utf-8'))

    def test_manuskriptauszug_nur_gewaehlte_abschnitte(self):
        export(self.buch)
        story = (paket(self.buch) / 'story.md').read_text(encoding='utf-8')
        self.assertIn('Der Nebel lag auf dem Wasser', story)
        self.assertNotIn('Das Licht kam zurück', story)

    def test_keine_erfundenen_prompts_und_stimmen(self):
        export(self.buch)
        p = paket(self.buch)
        ausschnitte = (p / 'prompts/teaser-nebel-s01/04_shots.yml').read_text(encoding='utf-8')
        self.assertIn('prompt: "OFFEN', ausschnitte)
        schluessel = yaml.safe_load((p / 'prompts/teaser-nebel-s01/04_shots.yml').read_text(encoding='utf-8'))
        self.assertEqual([s['name'] for s in schluessel], ['s01', 's02', 's03'])
        self.assertTrue(schluessel[0]['prompt'].startswith('OFFEN'))
        self.assertEqual(schluessel[2]['color'], '#000000')
        cast = yaml.safe_load((p / 'config/cast.yml').read_text(encoding='utf-8'))
        self.assertTrue(cast['mira']['voice'].startswith('OFFEN'))
        self.assertEqual(cast['mira']['ref'], 'mira-ref-v1')

    def test_figurenblatt_nutzt_nur_belegte_felder(self):
        export(self.buch)
        p = paket(self.buch)
        mira = (p / 'prompts/mira-ref-v1/01_ref_base.txt').read_text(encoding='utf-8')
        self.assertIn('Age: 34', mira)
        self.assertIn('Kurze dunkle Haare', mira)
        self.assertIn('{{STYLE}}', mira)
        hans = (p / 'prompts/hans-ref-v1/01_ref_base.txt').read_text(encoding='utf-8')
        self.assertIn('Age: [OFFEN: age]', hans)
        self.assertIn('[OFFEN: appearance]', hans)

    def test_frames_und_retime_aus_dem_storyboard(self):
        export(self.buch)
        shots = yaml.safe_load((paket(self.buch) / 'prompts/teaser-nebel-s01/04_shots.yml').read_text(encoding='utf-8'))
        s01 = shots[0]
        self.assertEqual(s01['frames'], 72)
        self.assertEqual(s01['seconds'], 5)
        self.assertTrue(s01['retime'])
        self.assertEqual(s01['camera']['move'], 'halbtotale, ruhig')
        self.assertEqual(shots[1]['end_image'], 's02-ende')
        self.assertNotIn('retime', shots[1])

    def test_keyframes_und_dialog_verweisen_auf_die_besetzung(self):
        export(self.buch)
        p = paket(self.buch)
        keyframes = yaml.safe_load((p / 'prompts/teaser-nebel-s01/02_keyframes.yml').read_text(encoding='utf-8'))
        self.assertIn('mira-ref-v1', keyframes['s01']['refs'])
        self.assertIn('steg-loc-v1', keyframes['s01']['refs'])
        self.assertEqual(keyframes['s01']['base'], False)
        dialog = yaml.safe_load((p / 'prompts/teaser-nebel-s01/03_dialogue.yml').read_text(encoding='utf-8'))
        self.assertEqual([d['character'] for d in dialog], ['mira', 'hans'])
        self.assertTrue(dialog[1]['vo'])

    def test_plan_nennt_aufrufe_budget_und_grenze(self):
        export(self.buch, '--wiederholungen', '2', '--laufzeit', '12')
        plan = (paket(self.buch) / 'docs/PLAN.md').read_text(encoding='utf-8')
        self.assertIn('Produktionsplan', plan)
        self.assertIn('Keyframes (je Einstellung ein Lauf) | 2', plan)
        self.assertIn('Wiederholungen: 2', plan)
        self.assertIn('Obergrenze: 2 USD', plan)
        self.assertIn('Preis je Aufruf: 0.1 USD', plan)
        self.assertIn('Ziellaufzeit: 12 s', plan)
        self.assertIn('Preis unbekannt', plan.replace('Preis je Aufruf: 0.1 USD', ''))

    def test_plan_enthaelt_figurenprofile_aus_dem_buch(self):
        export(self.buch)
        plan = (paket(self.buch) / 'docs/PLAN.md').read_text(encoding='utf-8')
        self.assertIn('Figurenprofile', plan)
        self.assertIn('Aussehen: Kurze dunkle Haare, Ölzeug, feste Stiefel.', plan)
        self.assertIn('characters/char-mira.md', plan)

    def test_herkunft_mit_branch_commit_und_ids(self):
        export(self.buch, '--referenzen', 'ref-img-mira-34')
        herkunft = yaml.safe_load((paket(self.buch) / 'herkunft.yml').read_text(encoding='utf-8'))
        self.assertEqual(len(herkunft['buch']['commit']), 40)
        self.assertTrue(herkunft['buch']['branch'])
        self.assertEqual([s['id'] for s in herkunft['abschnitte']], ['sec-01-01-nebel'])
        self.assertEqual([c['id'] for c in herkunft['figuren']], ['char-mira', 'char-hans'])
        self.assertEqual(herkunft['zielsystem']['lizenz'], 'MIT')
        self.assertEqual(herkunft['referenzen'][0]['kopien'], ['references/mira/ref-img-mira-34.png'])
        self.assertTrue((paket(self.buch) / 'references/mira/ref-img-mira-34.png').is_file())
        self.assertTrue(all(len(v) == 64 for v in herkunft['dateien'].values()))

    def test_referenzen_nur_ausdruecklich_gewaehlt(self):
        export(self.buch)
        p = paket(self.buch)
        self.assertFalse((p / 'references').exists())
        fehlt = (p / 'docs/FEHLT.md').read_text(encoding='utf-8')
        self.assertIn('Referenzen', fehlt)

    def test_fehlende_angaben_werden_gemeldet(self):
        self.assertEqual(export(self.buch), 3)
        fehlt = (paket(self.buch) / 'docs/FEHLT.md').read_text(encoding='utf-8')
        for wort in ('Alter char-hans', 'Aussehen char-hans', 'Abschnittsfreigabe sec-01-01-nebel',
                     'Stimmen', 'Musiknutzungsrechte', 'Referenzen'):
            self.assertIn(wort, fehlt)

    def test_manuskript_bleibt_unveraendert(self):
        abschnitt = self.buch / 'chapters/01-ankunft/sections/01-nebel.md'
        vorher = hashlib.sha256(abschnitt.read_bytes()).hexdigest()
        export(self.buch, '--referenzen', 'ref-img-mira-34')
        self.assertEqual(hashlib.sha256(abschnitt.read_bytes()).hexdigest(), vorher)
        geschrieben = {p.relative_to(self.buch).parts[0] for p in self.buch.rglob('*') if p.is_file()}
        self.assertEqual(geschrieben - {'chapters', 'characters', 'story', 'images', 'reference-images',
                                        'plugins', 'ghostwriter.yml', '.git'}, {'exports'})

    def test_keine_netzaufrufe_im_skript(self):
        quelle = SKRIPT.read_text(encoding='utf-8')
        for modul in ('import urllib', 'import requests', 'import socket', 'import http.client',
                      'from urllib', 'from http'):
            self.assertNotIn(modul, quelle)

    def test_zweiter_lauf_ohne_force_wird_abgelehnt(self):
        self.assertEqual(export(self.buch), 3)
        self.assertEqual(export(self.buch), 2)
        self.assertEqual(export(self.buch, '--force'), 3)

    def test_gleiche_eingabe_gleiches_paket(self):
        export(self.buch, '--referenzen', 'ref-img-mira-34')
        p = paket(self.buch)
        erste = {rel: hashlib.sha256((p / rel).read_bytes()).hexdigest()
                 for rel in ('story.md', 'docs/PLAN.md', 'config/generations.rb',
                             'prompts/teaser-nebel-s01/04_shots.yml')}
        export(self.buch, '--referenzen', 'ref-img-mira-34', '--force')
        zweite = {rel: hashlib.sha256((p / rel).read_bytes()).hexdigest() for rel in erste}
        self.assertEqual(erste, zweite)

    def test_kapitel_auswahl_und_unbekannte_abschnitte(self):
        self.assertEqual(ax.main([str(self.buch), 'export', '--film', 'teaser', '--kapitel', 'ch-01-ankunft',
                                  '--stand', '2027-01-02', '--force']), 3)
        story = (paket(self.buch) / 'story.md').read_text(encoding='utf-8')
        self.assertIn('Das Licht kam zurück', story)
        self.assertEqual(ax.main([str(self.buch), 'export', '--film', 'teaser', '--abschnitte', 'sec-99-99',
                                  '--stand', '2027-01-02']), 2)

    def test_ohne_auswahl_kein_paket(self):
        self.assertEqual(ax.main([str(self.buch), 'export', '--film', 'teaser']), 2)
        self.assertFalse(paket(self.buch).exists())

    def test_unbekannte_referenz_wird_abgelehnt(self):
        self.assertEqual(export(self.buch, '--referenzen', 'ref-img-gibtsnicht'), 2)
        self.assertFalse(paket(self.buch).exists())


class VerifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.buch = buch_bauen(self.tmp)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        export(self.buch, '--referenzen', 'ref-img-mira-34')
        self.paket = paket(self.buch)

    def lauf(self):
        return ax.main([str(self.buch), 'verify', str(self.paket)])

    def test_aktuelles_paket(self):
        self.assertEqual(self.lauf(), 0)

    def test_geaenderter_abschnitt_macht_das_paket_veraltet(self):
        abschnitt = self.buch / 'chapters/01-ankunft/sections/01-nebel.md'
        abschnitt.write_text(abschnitt.read_text(encoding='utf-8') + '\nEin neuer Satz.\n', encoding='utf-8')
        self.assertEqual(self.lauf(), 1)
        herkunft = yaml.safe_load((self.paket / 'herkunft.yml').read_text(encoding='utf-8'))
        befunde, stand = ax.verify_package(ax.load_book(self.buch), self.paket)
        self.assertIn(('Abschnitt', 'sec-01-01-nebel', 'geändert seit dem Export'), befunde)
        self.assertFalse(stand['weiter'])  # Änderung noch nicht gespeichert: gleicher Commit
        self.assertEqual(herkunft['abschnitte'][0]['id'], 'sec-01-01-nebel')

    def test_neuer_commit_meldet_weiteren_buchstand(self):
        abschnitt = self.buch / 'chapters/01-ankunft/sections/01-nebel.md'
        abschnitt.write_text(abschnitt.read_text(encoding='utf-8') + '\nEin neuer Satz.\n', encoding='utf-8')
        for befehl in (['add', '.'], ['commit', '-qm', 'Nachtrag']):
            subprocess.run(['git', '-C', str(self.buch), *befehl], check=True, capture_output=True)
        befunde, stand = ax.verify_package(ax.load_book(self.buch), self.paket)
        self.assertTrue(stand['weiter'])
        self.assertTrue(any(k == 'Abschnitt' for k, _, _ in befunde))

    def test_geaenderte_paketdatei_faellt_auf(self):
        (self.paket / 'docs/PLAN.md').write_text('von Hand geändert', encoding='utf-8')
        self.assertEqual(self.lauf(), 1)

    def test_fehlende_paketdatei_faellt_auf(self):
        (self.paket / 'config/cast.yml').unlink()
        self.assertEqual(self.lauf(), 1)

    def test_ohne_manifest_kein_prueflauf(self):
        (self.paket / 'herkunft.yml').unlink()
        self.assertEqual(self.lauf(), 2)


class ScriptTest(unittest.TestCase):
    def test_list_zeigt_auswahl(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        buch = buch_bauen(tmp, git=False)
        out = subprocess.run([sys.executable, str(SKRIPT), str(buch), 'list', '--film', 'teaser'],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        for wort in ('sec-01-01-nebel', 'char-', 'pl-steg', 'ref-img-mira-34', 'Film teaser-nebel'):
            self.assertIn(wort, out.stdout)

    def test_ohne_buch_meldet_es_und_schreibt_nichts(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        out = subprocess.run([sys.executable, str(SKRIPT), str(tmp), 'export', '--film', 'teaser',
                              '--abschnitte', 'sec-01', '--stand', '2027-01-02'], capture_output=True, text=True)
        self.assertEqual(out.returncode, 2)
        self.assertIn('kein Buchordner', out.stderr)

    def test_englische_buchsprache_englische_huellen(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        buch = buch_bauen(tmp, sprache='en', git=False)
        self.assertEqual(export(buch), 3)
        fehlt = (paket(buch) / 'docs/FEHLT.md').read_text(encoding='utf-8')
        self.assertIn('Missing information', fehlt)
        self.assertIn('Why needed', fehlt)


class ZugangsdatenTest(unittest.TestCase):
    """Der Remote eines geklonten Buchordners trägt oft ein Token. Es gehört in keine Paketdatei."""

    GEHEIM = 'ghp_GEHEIM123abc'
    REMOTE = f'https://x-access-token:{GEHEIM}@github.com/ploeffler/beispielbuch.git?ref=main'

    def test_slug_ohne_zugangsdaten(self):
        for url, erwartet in (
            (self.REMOTE, 'ploeffler/beispielbuch'),
            ('https://github.com/ploeffler/beispielbuch', 'ploeffler/beispielbuch'),
            ('https://user:pass@github.com/ploeffler/beispielbuch.git', 'ploeffler/beispielbuch'),
            ('git@github.com:ploeffler/beispielbuch.git', 'ploeffler/beispielbuch'),
            ('ssh://git@github.com/ploeffler/beispielbuch.git', 'ploeffler/beispielbuch'),
            ('https://gitlab.example.org/gruppe/buch.git#main', 'gruppe/buch'),
            ('/srv/git/buch.git', None),
            ('../nachbar/buch', None),
            ('', None),
            (None, None),
        ):
            self.assertEqual(ax.repository_slug(url), erwartet, url)

    def test_kein_token_in_irgendeiner_paketdatei(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        buch = buch_bauen(tmp, remote=self.REMOTE)
        assert self.GEHEIM in subprocess.run(['git', '-C', str(buch), 'config', '--get', 'remote.origin.url'],
                                             capture_output=True, text=True).stdout
        puffer = io.StringIO()
        with contextlib.redirect_stdout(puffer):
            self.assertEqual(export(buch, '--referenzen', 'ref-img-mira-34'), 3)
        p = paket(buch)
        herkunft = yaml.safe_load((p / 'herkunft.yml').read_text(encoding='utf-8'))
        self.assertEqual(herkunft['buch']['repository'], 'ploeffler/beispielbuch')
        for datei in p.rglob('*'):
            if not datei.is_file():
                continue
            inhalt = datei.read_bytes().decode('utf-8', errors='ignore')
            for geheim in (self.GEHEIM, 'x-access-token', 'ref=main'):
                self.assertNotIn(geheim, inhalt, f'{datei.relative_to(p)} enthält {geheim}')
        self.assertNotIn(self.GEHEIM, puffer.getvalue())
        self.assertNotIn('x-access-token', puffer.getvalue())


class ForceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.buch = buch_bauen(self.tmp)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.p = paket(self.buch)

    def test_nicht_mehr_gewaehlte_referenz_wird_entfernt(self):
        self.assertEqual(export(self.buch, '--referenzen', 'ref-img-mira-34,ref-img-hof'), 3)
        hof = self.p / 'references/ref-img-hof.png'          # Ortsbezug: gemeinsamer Pfad
        self.assertTrue(hof.is_file())
        puffer = io.StringIO()
        with contextlib.redirect_stdout(puffer):
            self.assertEqual(export(self.buch, '--referenzen', 'ref-img-mira-34', '--force'), 3)
        self.assertFalse(hof.exists())
        self.assertTrue((self.p / 'references/mira/ref-img-mira-34.png').is_file())
        self.assertIn('references/ref-img-hof.png: entfernt', puffer.getvalue())
        herkunft = yaml.safe_load((self.p / 'herkunft.yml').read_text(encoding='utf-8'))
        self.assertEqual([r['id'] for r in herkunft['referenzen']], ['ref-img-mira-34'])
        self.assertNotIn('references/ref-img-hof.png', herkunft['dateien'])

    def test_von_hand_geaenderte_datei_bleibt_und_wird_gemeldet(self):
        export(self.buch, '--referenzen', 'ref-img-mira-34,ref-img-hof')
        hof = self.p / 'references/ref-img-hof.png'
        hof.write_bytes(b'von Hand ersetzt')
        puffer = io.StringIO()
        with contextlib.redirect_stdout(puffer):
            export(self.buch, '--referenzen', 'ref-img-mira-34', '--force')
        self.assertTrue(hof.is_file())
        self.assertIn('references/ref-img-hof.png: seit dem Export von Hand geändert, bleibt liegen', puffer.getvalue())

    def test_fremde_datei_bleibt_und_wird_gemeldet(self):
        export(self.buch, '--referenzen', 'ref-img-mira-34')
        fremd = self.p / 'notizen.md'
        fremd.write_text('eigene Notizen', encoding='utf-8')
        puffer = io.StringIO()
        with contextlib.redirect_stdout(puffer):
            export(self.buch, '--referenzen', 'ref-img-mira-34', '--force')
        self.assertTrue(fremd.is_file())
        self.assertIn('notizen.md: nicht im Manifest, bleibt liegen', puffer.getvalue())

    def test_alte_ortsblaetter_verschwinden_mit_der_auswahl(self):
        self.assertEqual(export(self.buch, '--abschnitte', 'sec-01-01-nebel'), 3)
        self.assertTrue((self.p / 'prompts/steg-loc-v1/01_ref_base.txt').is_file())
        puffer = io.StringIO()
        with contextlib.redirect_stdout(puffer):
            self.assertEqual(export(self.buch, '--abschnitte', 'sec-01-02-licht', '--force'), 3)
        self.assertFalse((self.p / 'prompts/steg-loc-v1/01_ref_base.txt').exists())
        self.assertTrue((self.p / 'prompts/hof-loc-v1/01_ref_base.txt').is_file())
        self.assertIn('prompts/steg-loc-v1/01_ref_base.txt: entfernt', puffer.getvalue())
        self.assertFalse((self.p / 'prompts/steg-loc-v1').exists())

    def test_kein_ausbruch_aus_dem_ausgabeordner(self):
        export(self.buch, '--referenzen', 'ref-img-mira-34')
        herkunft = yaml.safe_load((self.p / 'herkunft.yml').read_text(encoding='utf-8'))
        herkunft['dateien']['../ausserhalb.txt'] = '0' * 64
        herkunft['dateien']['/tmp/absolut.txt'] = '0' * 64
        (self.p / 'herkunft.yml').write_text(yaml.safe_dump(herkunft, allow_unicode=True, sort_keys=False),
                                             encoding='utf-8')
        ausserhalb = self.buch / 'ausserhalb.txt'
        ausserhalb.write_text('bleibt', encoding='utf-8')
        puffer = io.StringIO()
        with contextlib.redirect_stdout(puffer):
            export(self.buch, '--referenzen', 'ref-img-mira-34', '--force')
        self.assertTrue(ausserhalb.is_file())
        self.assertIn('../ausserhalb.txt: Pfad außerhalb des Ausgabeordners, nicht gelöscht', puffer.getvalue())
        self.assertIn('/tmp/absolut.txt: Pfad außerhalb des Ausgabeordners, nicht gelöscht', puffer.getvalue())


class ReferenzpfadeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.buch = buch_bauen(self.tmp)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def zwei_personen(self):
        yml = self.buch / 'reference-images/ref-img-mira-34.yml'
        daten = yaml.safe_load(yml.read_text(encoding='utf-8'))
        daten['links'] = [{'kind': 'person', 'id': 'char-mira'}, {'kind': 'person', 'id': 'char-hans'}]
        yml.write_text(yaml.safe_dump(daten, allow_unicode=True, sort_keys=False), encoding='utf-8')

    def test_jede_figur_hat_ihre_kopie(self):
        self.zwei_personen()
        export(self.buch, '--referenzen', 'ref-img-mira-34')
        p = paket(self.buch)
        for figur in ('mira', 'hans'):
            self.assertTrue((p / f'references/{figur}/ref-img-mira-34.png').is_file(), figur)
        cast = yaml.safe_load((p / 'config/cast.yml').read_text(encoding='utf-8'))
        self.assertEqual(cast['mira']['photos'], ['references/mira/ref-img-mira-34.png'])
        self.assertEqual(cast['hans']['photos'], ['references/hans/ref-img-mira-34.png'])
        herkunft = yaml.safe_load((p / 'herkunft.yml').read_text(encoding='utf-8'))
        self.assertEqual(herkunft['referenzen'][0]['kopien'],
                         ['references/mira/ref-img-mira-34.png', 'references/hans/ref-img-mira-34.png'])

    def test_jeder_genannte_pfad_existiert(self):
        self.zwei_personen()
        export(self.buch, '--referenzen', 'ref-img-mira-34,ref-img-hof')
        p = paket(self.buch)
        pfade = []
        for char in (yaml.safe_load((p / 'config/cast.yml').read_text(encoding='utf-8')) or {}).values():
            pfade += list(char.get('photos') or [])
        rb = (p / 'config/generations.rb').read_text(encoding='utf-8')
        pfade += re.findall(r'"(references/[^"]+)"', rb)
        self.assertTrue(pfade)
        for pfad in pfade:
            self.assertTrue((p / pfad).is_file(), f'{pfad} fehlt im Paket')

    def test_ohne_personenbezug_gemeinsamer_pfad(self):
        export(self.buch, '--referenzen', 'ref-img-hof')
        p = paket(self.buch)
        self.assertTrue((p / 'references/ref-img-hof.png').is_file())
        herkunft = yaml.safe_load((p / 'herkunft.yml').read_text(encoding='utf-8'))
        self.assertEqual(herkunft['referenzen'][0]['kopien'], ['references/ref-img-hof.png'])


class ZielsystemTest(unittest.TestCase):
    def test_zielsystem_ist_mit_stand_und_lizenz_vermerkt(self):
        self.assertEqual(ax.ZIEL['lizenz'], 'MIT')
        self.assertEqual(len(ax.ZIEL['commit']), 40)
        self.assertIn('claude-make-an-anime', ax.ZIEL['url'])

    def test_modul_kommt_ohne_netzwerk_aus(self):
        module = [m for m in ('urllib', 'requests', 'socket', 'http') if m in sys.modules and
                  SKRIPT.read_text(encoding='utf-8').find(f'import {m}') >= 0]
        self.assertEqual(module, [])

    def test_json_nutzbar_fuer_weiterverarbeitung(self):
        self.assertTrue(json.dumps(ax.ZIEL))
