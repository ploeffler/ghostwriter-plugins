"""Plugin queue Stufe 1: Format, Issue-Brücke, erzeugte Tabelle und Übergabe (Q589, #835)."""
import sys
import tempfile
from datetime import date
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / 'scripts'))
sys.path.insert(0, str(PLUGIN.parent.parent / 'scripts'))

import check_plugins  # noqa: E402
import queue_tools as q  # noqa: E402

BODY = """### Buch

.

### Einheit

ch-03

### Art

review

### Aufgabe

Kapitel 3 gegen die Qualitätssicherung prüfen.

### Akzeptanzkriterien

- Befund nennt Stelle und Vorschlag
- Prüfungen aus docs/QUALITAETSSICHERUNG.md durchgeführt

### Startbedingung

budget_free

### Parallel

nein
"""


def issue(number=12, body=BODY, labels=('gw-auftrag', 'gw:bereit')):
    return {'number': number, 'title': 'Auftrag', 'body': body, 'url': f'https://github.com/o/r/issues/{number}',
            'labels': [{'name': n} for n in labels]}


class FakeGh:
    def __init__(self, stdout='https://github.com/o/r/issues/12#issuecomment-9'):
        self.stdout, self.calls = stdout, []

    def __call__(self, args, text=None):
        self.calls.append((list(args), text))

        class Result:
            returncode, stdout, stderr = 0, self.stdout, ''

        return Result()


def book(folder, network=True):
    Path(folder, 'ghostwriter.yml').write_text(
        'title: Prüfbuch\nplugins:\n  queue:\n    network: %s\n    queue_issue: 42\n' % str(network).lower(),
        encoding='utf-8')
    return Path(folder)


@unittest.skipUnless(check_plugins.core_dir(), 'Kern (ploeffler/GhostWriter) nicht gefunden: GHOSTWRITER_CORE setzen')
class FormatTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(check_plugins.check([PLUGIN]), {'queue': []})

    def test_skill_nennt_befehl_und_grenze(self):
        text = check_plugins.skill(PLUGIN)
        self.assertTrue(text.startswith('---\nname: plugin-queue\n'))
        self.assertIn('Auftrags-Queue (AQ)', text)
        self.assertIn('Plugins lockern keine Kernregeln', text)

    def test_anleitung_nennt_skript_und_befehle(self):
        anleitung = (PLUGIN / 'ANLEITUNG.md').read_text(encoding='utf-8')
        self.assertIn('queue_tools.py', anleitung)
        for cmd in ('einrichten', 'einreihen', 'tabelle', 'uebergabe', 'labels'):
            self.assertIn(cmd, (PLUGIN / 'scripts' / 'queue_tools.py').read_text(encoding='utf-8'))


class ParseTest(unittest.TestCase):
    def test_felder(self):
        fields = q.parse_issue(BODY)
        self.assertEqual(fields['book'], '.')
        self.assertEqual(fields['entity'], 'ch-03')
        self.assertEqual(fields['kind'], 'review')
        self.assertEqual(fields['parallel'], 'nein')
        self.assertEqual(q.parse_criteria(fields['criteria']),
                         ['Befund nennt Stelle und Vorschlag', 'Prüfungen aus docs/QUALITAETSSICHERUNG.md durchgeführt'])

    def test_leere_antwort_und_kopf_mit_kennung(self):
        fields = q.parse_issue('### Buch\n\n.\n\n### Einheit (entity_id)\n\n_No response_\n\n### Art\n\ndraft\n')
        self.assertEqual(fields['entity'], '')
        self.assertEqual(fields['kind'], 'draft')

    def test_startbedingungen(self):
        self.assertEqual(q.start_conditions('sofort'), {})
        self.assertEqual(q.start_conditions('2027-01-15'), {'not_before': '2027-01-15'})
        self.assertEqual(q.start_conditions('budget_free'), {'when': 'budget_free'})
        self.assertEqual(q.start_conditions('chapter_approved:ch-03'), {'after_event': 'chapter_approved:ch-03'})
        self.assertEqual(q.start_conditions('nach request-004.yml'), {'after': 'request-004.yml'})
        with self.assertRaises(ValueError):
            q.start_conditions('irgendwann')


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = book(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_einreihen_und_idempotenz(self):
        first = q.enqueue_issue(self.base, issue())
        self.assertTrue(first['created'])
        data = yaml.safe_load(Path(first['path']).read_text(encoding='utf-8'))
        self.assertEqual(data['type'], 'agent')
        self.assertEqual(data['requested_by'], 'github-issue#12')
        self.assertEqual(data['agent'], {'kind': 'review', 'task': 'Kapitel 3 gegen die Qualitätssicherung prüfen.',
                                         'criteria': ['Befund nennt Stelle und Vorschlag',
                                                      'Prüfungen aus docs/QUALITAETSSICHERUNG.md durchgeführt'],
                                         'scope': 'ch-03'})
        self.assertEqual(data['when'], 'budget_free')
        self.assertEqual(data['issue']['url'], 'https://github.com/o/r/issues/12')
        second = q.enqueue_issue(self.base, issue())
        self.assertFalse(second['created'])
        self.assertEqual(sorted(p.name for p in (self.base / 'jobs').glob('request-*.yml')), ['request-001.yml'])

    def test_ohne_bereit_kein_auftrag(self):
        with self.assertRaises(ValueError):
            q.enqueue_issue(self.base, issue(labels=('gw-auftrag',)))
        self.assertFalse((self.base / 'jobs').exists())

    def test_parallel_nein_haengt_an_vorherigem_auftrag(self):
        q.enqueue_issue(self.base, issue(number=12))
        second = q.enqueue_issue(self.base, issue(number=13))
        data = yaml.safe_load(Path(second['path']).read_text(encoding='utf-8'))
        self.assertEqual(data['after'], 'jobs/request-001.yml')

    def test_parallel_nein_behaelt_ausdrueckliche_startbedingung(self):
        body = BODY.replace('### Startbedingung\n\nbudget_free', '### Startbedingung\n\nnach request-004.yml')
        q.enqueue_issue(self.base, issue(number=12))
        second = q.enqueue_issue(self.base, issue(number=13, body=body))
        data = yaml.safe_load(Path(second['path']).read_text(encoding='utf-8'))
        self.assertEqual(data['after'], 'request-004.yml')

    def test_parallel_ja_ohne_abhaengigkeit(self):
        body = BODY.replace('### Parallel\n\nnein', '### Parallel\n\nja')
        q.enqueue_issue(self.base, issue(number=12))
        second = q.enqueue_issue(self.base, issue(number=13, body=body))
        data = yaml.safe_load(Path(second['path']).read_text(encoding='utf-8'))
        self.assertNotIn('after', data)

    def test_tabelle(self):
        q.enqueue_issue(self.base, issue(number=12))
        q.enqueue_issue(self.base, issue(number=13))
        text = q.render_table(self.base, today=date(2026, 12, 29))
        self.assertIn('gw-queue:tabelle Prüfbuch', text)
        self.assertIn('[A1](https://github.com/o/r/issues/12)', text)
        self.assertIn('| Nr | Auftrag | Hängt ab von | Parallel | Stand | Übergabe |', text)
        self.assertIn('review · ch-03', text)
        self.assertIn('| [A2](https://github.com/o/r/issues/13) |', text)
        self.assertIn('nein', text)
        self.assertIn('| wartet |', text)
        self.assertIn('29.12.2026 · 2 Aufträge', text)
        rows = q.queue_rows(self.base)
        self.assertEqual([r['id'] for r in rows], ['A1', 'A2'])
        self.assertEqual(rows[1]['depends'], 'A1')

    def test_leere_tabelle(self):
        text = q.render_table(self.base)
        self.assertIn('Keine Aufträge.', text)

    def test_uebergabe_deutsch_und_englisch(self):
        path = q.enqueue_issue(self.base, issue())['path']
        de = q.render_handover(self.base, path, {'branch': 'feature/x', 'pr': 'https://example.test/pr/1',
                                                 'pruefung': 'grün', 'minuten': '12', 'kosten': '0.42',
                                                 'naechster': 'Gegenlesen'})
        self.assertIn('### Übergabe A1', de)
        self.assertIn('**Branch:** feature/x', de)
        self.assertIn('**Verbrauch:** 12 Minuten · 0.42 USD KI-Kosten', de)
        en = q.render_handover(self.base, path, {'branch': 'feature/x'}, language='en')
        self.assertIn('### Handover A1', en)
        self.assertIn('**Checks:** not available', en)

    def test_uebergabe_veroeffentlichen_und_vermerken(self):
        path = q.enqueue_issue(self.base, issue())['path']
        body = q.render_handover(self.base, path, {'branch': 'feature/x'})
        fake = FakeGh('https://github.com/o/r/issues/12#issuecomment-9')
        url = q.post_handover(self.base, 12, path, body, repo='o/r', runner=fake)
        self.assertEqual(url, 'https://github.com/o/r/issues/12#issuecomment-9')
        self.assertEqual(fake.calls[0][0][:4], ['issue', 'comment', '12', '--repo'])
        self.assertEqual(fake.calls[0][1], body)
        data = yaml.safe_load(Path(path).read_text(encoding='utf-8'))
        self.assertEqual(data['uebergabe']['url'], url)
        self.assertIn('[Kommentar](https://github.com/o/r/issues/12#issuecomment-9)', q.render_table(self.base))

    def test_tabelle_schreiben(self):
        q.enqueue_issue(self.base, issue())
        fake = FakeGh('https://github.com/o/r/issues/42')
        url = q.write_table(self.base, 42, repo='o/r', runner=fake)
        self.assertEqual(url, 'https://github.com/o/r/issues/42')
        self.assertEqual(fake.calls[0][0], ['issue', 'edit', '42', '--repo', 'o/r', '--body-file', '-'])
        self.assertIn('gw-queue:tabelle', fake.calls[0][1])

    def test_netzfreigabe(self):
        book(self.tmp.name, network=False)
        with self.assertRaises(SystemExit):
            q.install(self.base, apply=True, runner=FakeGh())


class InstallTest(unittest.TestCase):
    def test_vorlage_schreiben_und_schuetzen(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = book(tmp)
            result = q.install(base)
            target = base / '.github' / 'ISSUE_TEMPLATE' / 'gw-auftrag.yml'
            self.assertTrue(result['changed'])
            self.assertIn('Auftrags-Queue', target.read_text(encoding='utf-8'))
            self.assertFalse(q.install(base)['changed'])
            target.write_text('anders', encoding='utf-8')
            with self.assertRaises(FileExistsError):
                q.install(base)
            self.assertTrue(q.install(base, force=True)['changed'])

    def test_labels(self):
        names = [r['name'] for r in q.label_definitions()]
        self.assertEqual(names, ['gw-queue', 'gw-auftrag', 'gw:bereit', 'gw:in-arbeit', 'gw:uebergabe',
                                 'gw:wartet-budget'])
        fake = FakeGh()
        with tempfile.TemporaryDirectory() as tmp:
            q.install(book(tmp), apply=True, repo='o/r', runner=fake)
        self.assertEqual(len(fake.calls), len(names))
        self.assertEqual(fake.calls[0][0][:2], ['label', 'create'])


if __name__ == '__main__':
    unittest.main()
