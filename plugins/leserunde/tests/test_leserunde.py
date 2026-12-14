"""GhostWriter#649: Testleser-Runde mit Fragebogen und Auswertung."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN / 'scripts' / 'leserunde.py'
CHECK = PLUGIN / 'checks' / 'leserunde.py'


class LeserundeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = Path(self.tmp.name)
        (self.book / 'chapters/01/sections').mkdir(parents=True)
        (self.book / 'chapters/02/sections').mkdir(parents=True)
        (self.book / 'chapters/01/sections/01.md').write_text('Am Hafen.', encoding='utf-8')
        (self.book / 'chapters/02/sections/01.md').write_text('Die Nacht.', encoding='utf-8')
        (self.book / 'ghostwriter.yml').write_text(yaml.safe_dump({
            'project': {'title': 'Testbuch'},
            'structure': {'chapters': [
                {'id': 'ch-01', 'title': 'Ankunft', 'sections': [
                    {'id': 'sec-01', 'title': 'Am Hafen', 'path': 'chapters/01/sections/01.md'}]},
                {'id': 'ch-02', 'title': 'Sturm', 'sections': [
                    {'id': 'sec-02', 'title': 'Die Nacht', 'path': 'chapters/02/sections/01.md'}]},
            ]},
        }, allow_unicode=True), encoding='utf-8')
        self.write_checkouts()

    def write_checkouts(self, extra=None):
        entries = [{
            'id': 'GW-7F3A', 'status': 'ausgecheckt',
            'bereich': {'chapters': ['ch-01', 'ch-02']},
            'gegenleser': 'Anna', 'zeit': '2026-12-14T10:00:00Z',
        }]
        if extra:
            entries += extra
        (self.book / 'checkouts.yml').write_text(yaml.safe_dump({'checkouts': entries}, allow_unicode=True),
                                                  encoding='utf-8')

    def run_script(self, *args, check=False):
        run = subprocess.run([sys.executable, str(SCRIPT), str(self.book), *args],
                             capture_output=True, text=True, cwd=PLUGIN)
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout

    def start(self, checkout='GW-7F3A', *extra):
        return self.run_script('start', checkout, '--today', '2026-12-14', *extra)

    def answer(self, checkout, answers, suffix='.yml'):
        path = self.book / f'antworten{suffix}'
        if suffix == '.md':
            path.write_text('# Antworten\n\n```yaml\n' + yaml.safe_dump(answers, allow_unicode=True) + '```\n',
                            encoding='utf-8')
        else:
            path.write_text(yaml.safe_dump(answers, allow_unicode=True), encoding='utf-8')
        return self.run_script('antwort', checkout, str(path), '--today', '2026-12-14')

    def round_data(self, checkout='GW-7F3A'):
        return yaml.safe_load((self.book / 'plugins/leserunde/runden' / f'{checkout}.yml').read_text(encoding='utf-8'))

    def findings(self, checkout='GW-7F3A'):
        return yaml.safe_load((self.book / 'editorial' / f'testleser-{checkout}.yml').read_text(encoding='utf-8'))

    def test_start_creates_round_and_questionnaire(self):
        self.start()
        data = self.round_data()
        self.assertEqual(data['checkout'], 'GW-7F3A')
        self.assertEqual(data['reader'], 'Anna')
        self.assertEqual(data['chapters'], ['ch-01', 'ch-02'])
        self.assertEqual(data['status'], 'offen')
        self.assertEqual([q['id'] for q in data['questions']], ['stop', 'unclear', 'surprise', 'change'])
        form = (self.book / 'plugins/leserunde/runden/GW-7F3A-fragebogen.md').read_text(encoding='utf-8')
        self.assertIn('Wo hast du aufgehört?', form)
        self.assertIn('ch-01: null', form)
        self.assertIn('```yaml', form)

    def test_round_matches_plugin_schema(self):
        from jsonschema import Draft202012Validator
        self.start('GW-7F3A', '--question', 'Welche Szene würdest du streichen?')
        schema = json.loads((PLUGIN / 'schemas/leserunde.schema.json').read_text(encoding='utf-8'))
        errors = list(Draft202012Validator(schema).iter_errors(self.round_data()))
        self.assertEqual(errors, [])

    def test_start_adds_custom_question(self):
        self.start('GW-7F3A', '--question', 'Welche Szene würdest du streichen?')
        data = self.round_data()
        self.assertEqual(data['questions'][-1], {'id': 'q1', 'text': 'Welche Szene würdest du streichen?'})

    def test_answer_imports_yaml_and_writes_findings(self):
        self.start()
        self.answer('GW-7F3A', {
            'stop': 'Kapitel 2',
            'unclear': 'Die Schwester',
            'ratings': {'ch-01': 2, 'ch-02': 4},
            'quotes': [{'chapter': 'ch-02', 'section': 'sec-02', 'text': 'Hier habe ich den Faden verloren.'}],
        })
        data = self.round_data()
        self.assertEqual(data['status'], 'zurueck')
        self.assertEqual(data['returned'], '2026-12-14')
        self.assertEqual(data['answers']['ratings'], {'ch-01': 2, 'ch-02': 4})
        result = self.findings()
        self.assertEqual(result['bericht'], 'plugins/leserunde/runden/GW-7F3A-fragebogen.md')
        self.assertEqual(len(result['befunde']), 5)
        self.assertEqual([f['id'] for f in result['befunde']], ['b-001', 'b-002', 'b-003', 'b-004', 'b-005'])
        self.assertTrue(all(f['quelle'].startswith('Testleser Anna (GW-7F3A)') for f in result['befunde']))
        self.assertEqual(result['befunde'][0]['abschnitt'], 'book')
        self.assertEqual(result['befunde'][2]['abschnitt'], 'sec-01')
        self.assertEqual(result['befunde'][4]['abschnitt'], 'sec-02')
        self.assertEqual(result['befunde'][4]['art'], 'ton')

    def test_answer_imports_markdown_form(self):
        self.start()
        self.answer('GW-7F3A', {'stop': 'Kapitel 1', 'ratings': {'ch-01': 3}}, suffix='.md')
        data = self.round_data()
        self.assertEqual(data['answers']['stop'], 'Kapitel 1')
        self.assertEqual(data['answers']['ratings'], {'ch-01': 3})

    def test_answer_rejects_unknown_section(self):
        self.start()
        path = self.book / 'antworten.yml'
        path.write_text(yaml.safe_dump({'quotes': [{'chapter': 'ch-01', 'section': 'sec-99', 'text': 'X'}]}),
                        encoding='utf-8')
        run = subprocess.run([sys.executable, str(SCRIPT), str(self.book), 'antwort', 'GW-7F3A', str(path)],
                             capture_output=True, text=True, cwd=PLUGIN)
        self.assertEqual(run.returncode, 2)
        self.assertIn('unbekannter Abschnitt', run.stderr)

    def test_evaluation_across_readers(self):
        self.write_checkouts(extra=[{
            'id': 'GW-8B2C', 'status': 'ausgecheckt',
            'bereich': {'chapters': ['ch-01', 'ch-02']},
            'gegenleser': 'Ben', 'zeit': '2026-12-14T10:00:00Z',
        }])
        self.start()
        self.answer('GW-7F3A', {'stop': 'Kapitel 2', 'ratings': {'ch-01': 2},
                                'quotes': [{'chapter': 'ch-02', 'section': 'sec-02', 'text': 'Hier.'}]})
        self.start('GW-8B2C')
        self.answer('GW-8B2C', {'stop': 'Kapitel 2', 'ratings': {'ch-01': 4},
                                'quotes': [{'chapter': 'ch-02', 'section': 'sec-02', 'text': 'Auch hier.'}]})
        out = self.run_script('auswertung', '--json')
        result = json.loads(out)
        self.assertEqual(len(result['readers']), 2)
        self.assertEqual(result['stops'], {'Kapitel 2': ['Anna', 'Ben']})
        self.assertEqual(result['ratings'][0]['average'], 3.0)
        self.assertEqual(result['ratings'][0]['count'], 2)
        self.assertEqual(result['common'][0]['count'], 2)
        self.assertEqual(result['common'][0]['section'], 'sec-02')

    def test_check_script_accepts_round_and_reports_bad_rating(self):
        self.start()
        payload = json.dumps({'check': 'runden', 'scope': 'project', 'book': str(self.book)})
        run = subprocess.run([sys.executable, str(CHECK)], input=payload, capture_output=True, text=True, cwd=PLUGIN)
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result['errors'], [])
        data = self.round_data()
        data['answers'] = {'ratings': {'ch-01': 9}}
        data['status'] = 'zurueck'
        (self.book / 'plugins/leserunde/runden/GW-7F3A.yml').write_text(
            yaml.safe_dump(data, allow_unicode=True), encoding='utf-8')
        run = subprocess.run([sys.executable, str(CHECK)], input=payload, capture_output=True, text=True, cwd=PLUGIN)
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertTrue(any('zwischen 1 und 5' in e for e in result['errors']))


if __name__ == '__main__':
    unittest.main()
