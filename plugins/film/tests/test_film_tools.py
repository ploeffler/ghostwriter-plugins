"""Plugin film: Budget, Wiederaufnahme, Vorprüfung, Storyboard, Schnittplan (ghostwriter-plugins#3)."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / 'scripts'))

import film_tools as ft  # noqa: E402


def storyboard():
    return {
        'id': 'teaser', 'title': 'Teaser', 'fps': 24,
        'characters': [{'name': 'Anna', 'adult': True}],
        'music': {'bpm': 120, 'offset': 0},
        'shots': [
            {'id': 's01', 'duration': 4.0, 'native_seconds': 5.0, 'event_at': 2.0, 'action': 'Anna bleibt stehen', 'stays': 'Haltung',
             'moves': 'Kopf dreht sich', 'start_image': 'a.png', 'characters': ['Anna']},
            {'id': 's02', 'duration': 3.0, 'transition': 0.5, 'action': 'Anna geht', 'stays': 'Kleidung', 'moves': 'Beine',
             'start_image': 'b.png', 'characters': ['Anna']},
        ],
    }


def budget(**kw):
    b = {'limit_usd': 1.0, 'price_usd': 0.1, 'reserve_calls': 1, 'account_balance_usd': None, 'calls': []}
    b.update(kw)
    return b


ALL_PREFLIGHT = {'items': {k: {'confirmed': True} for k in ft.PREFLIGHT}}


class BudgetTest(unittest.TestCase):
    def test_summary_rechenweg(self):
        b = budget(calls=[{'usd': 0.1, 'outcome': 'ok'}, {'usd': 0.1, 'outcome': 'rejected'}, {'usd': 0.1, 'outcome': 'ok'}])
        s = ft.summary(b, 4)
        self.assertEqual((s['used_usd'], s['rest_usd'], s['reserve_usd'], s['rejected']), (0.3, 0.7, 0.3, 1))
        self.assertIn('3 Aufrufe / 0.30 USD', ft.budget_line(s))
        self.assertIn('Kontoguthaben beim Anbieter unbekannt', ft.budget_line(s))

    def test_ohne_bestaetigung_kein_senden(self):
        r = ft.gate_budget(budget(), 2, confirmed=False)
        self.assertEqual(r['verdict'], 'stop')

    def test_knappes_budget_stoppt(self):
        r = ft.gate_budget(budget(calls=[{'usd': 0.95, 'outcome': 'ok'}]), 1, confirmed=True)
        self.assertEqual(r['verdict'], 'stop')
        self.assertIn('reicht nicht', r['reasons'][0])

    def test_negative_reserve_fragt_nach(self):
        r = ft.gate_budget(budget(calls=[{'usd': 0.7, 'outcome': 'ok'}]), 4, confirmed=True)   # Rest 0.3, 4 offen zu 0.1
        self.assertEqual(r['verdict'], 'ask')
        self.assertTrue(any('Reserve ist negativ' in x for x in r['reasons']))

    def test_konto_unter_budget_gilt_das_niedrigere(self):
        r = ft.gate_budget(budget(account_balance_usd=0.05), 1, confirmed=True)
        self.assertEqual(r['verdict'], 'stop')
        r = ft.gate_budget(budget(account_balance_usd=0.25), 3, confirmed=True)
        self.assertEqual(r['verdict'], 'ask')
        self.assertTrue(r['warnings'])

    def test_fehlende_angaben_fragen_nach(self):
        self.assertEqual(ft.gate_budget({'calls': []}, 1, confirmed=True)['verdict'], 'ask')

    def test_ok_mit_warnung_bei_knapper_korrekturreserve(self):
        r = ft.gate_budget(budget(limit_usd=0.3), 3, confirmed=True)   # Reserve 0.0 < 1 Korrekturaufruf
        self.assertEqual(r['verdict'], 'ok')
        self.assertTrue(any('Korrekturreserve' in w for w in r['warnings']))

    def test_record_zaehlt_abgelehnte(self):
        b = ft.record_call(budget(), 's01', 0.1, 'rejected', at='2026-11-28')
        self.assertEqual(ft.summary(b, 1)['used_usd'], 0.1)
        with self.assertRaises(ValueError):
            ft.record_call(b, 's01', 0.1, 'kaputt')


class ResumeTest(unittest.TestCase):
    def test_gesendeter_auftrag_wird_abgeholt_nicht_neu_gesendet(self):
        reqs = ft.mark_enqueued({}, 's01', 'jobs/request-001.yml')
        self.assertEqual(ft.next_action(reqs, 's01'), 'wait')
        with self.assertRaises(ValueError):
            ft.mark_enqueued(reqs, 's01', 'jobs/request-002.yml')
        ft.set_state(reqs, 's01', 'submitted')
        self.assertEqual(ft.next_action(reqs, 's01'), 'wait')
        ft.set_state(reqs, 's01', 'done')
        self.assertEqual(ft.next_action(reqs, 's01'), 'done')
        self.assertEqual(ft.next_action(reqs, 's02'), 'send')

    def test_ablehnung_nur_mit_retry(self):
        reqs = ft.mark_enqueued({}, 's01', 'jobs/request-001.yml')
        ft.set_state(reqs, 's01', 'rejected')
        self.assertEqual(ft.next_action(reqs, 's01'), 'ask')
        with self.assertRaises(ValueError):
            ft.mark_enqueued(reqs, 's01', 'jobs/request-002.yml')
        ft.mark_enqueued(reqs, 's01', 'jobs/request-002.yml', retry=True)
        self.assertEqual(reqs['shots']['s01']['earlier'][0]['job'], 'jobs/request-001.yml')

    def test_job_state_aus_auftragsdatei(self):
        self.assertEqual(ft.job_state({'data': {'media': {}}}), 'queued')
        self.assertEqual(ft.job_state({'data': {'submitted': {'request_id': 'x'}}}), 'submitted')
        self.assertEqual(ft.job_state({'submitted': {'request_id': 'x'}}), 'submitted')
        self.assertEqual(ft.job_state({'data': {'previous_request': {'request_id': 'x'}}}), 'failed')
        self.assertEqual(ft.job_state({'data': {'error': 'boom'}}), 'failed')

    def test_unbekannter_zustand(self):
        reqs = ft.mark_enqueued({}, 's01', 'j')
        with self.assertRaises(ValueError):
            ft.set_state(reqs, 's01', 'komisch')
        with self.assertRaises(ValueError):
            ft.set_state(reqs, 's99', 'done')


class StoryboardTest(unittest.TestCase):
    def test_gueltig(self):
        errors, notes = ft.check_storyboard(storyboard())
        self.assertEqual(errors, [])
        self.assertTrue(any('s01' in n or 'Schlussbild' in n for n in notes))

    def test_pflichtfelder_und_erwachsene_figuren(self):
        f = storyboard()
        del f['shots'][0]['stays']
        f['characters'][0]['adult'] = False
        f['shots'][1]['characters'] = ['Unbekannt']
        errors = ft.check_storyboard(f)[0]
        self.assertTrue(any('stays' in e for e in errors))
        self.assertTrue(any('adult' in e for e in errors))
        self.assertTrue(any('Unbekannt' in e for e in errors))

    def test_schnittlaenge_ueber_clip_und_ereigniszeit(self):
        f = storyboard()
        f['shots'][0]['source_in'] = 2.0   # 2 + 4 > 5
        f['shots'][0]['event_at'] = 1.0    # vor dem verwendeten Teil
        errors, notes = ft.check_storyboard(f)
        self.assertTrue(any('Clip-Länge' in e for e in errors))
        self.assertTrue(any('Ereigniszeit' in n for n in notes))

    def test_doppelte_id_und_leer(self):
        f = storyboard()
        f['shots'][1]['id'] = 's01'
        self.assertTrue(any('doppelt' in e for e in ft.check_storyboard(f)[0]))
        self.assertTrue(ft.check_storyboard(None)[0])
        self.assertTrue(ft.check_storyboard({'id': 'x', 'title': 'y', 'shots': []})[0])


class CutplanTest(unittest.TestCase):
    def test_schnittplan_aus_storyboard(self):
        plan = ft.cutplan(storyboard())
        self.assertEqual(plan['total_seconds'], 6.5)   # 4.0 + 3.0 − 0.5 Überblendung
        self.assertEqual(plan['frames'], 156)
        a, b = plan['clips']
        self.assertEqual((a['start'], a['end']), (0.0, 4.0))
        self.assertEqual((b['start'], b['end']), (3.5, 6.5))
        self.assertEqual(a['beat_deviation'], 0.0)
        self.assertEqual(b['beat_deviation'], 0.0)   # 3.5 s = 7 Schläge bei 120 bpm

    def test_takt_abweichung(self):
        f = storyboard()
        f['music']['bpm'] = 100   # Schlag alle 0,6 s
        plan = ft.cutplan(f)
        self.assertAlmostEqual(plan['clips'][1]['beat_deviation'], 3.5 - 6 * 0.6, places=3)

    def test_fehlerhaftes_storyboard_wird_nicht_geplant(self):
        f = storyboard()
        f['shots'][0]['duration'] = 0
        with self.assertRaises(ValueError):
            ft.cutplan(f)


class GateTest(unittest.TestCase):
    def test_alles_in_ordnung(self):
        r = ft.gate(storyboard(), budget(), {}, ALL_PREFLIGHT, 's01', True)
        self.assertEqual(r['verdict'], 'ok', r['reasons'])

    def test_ohne_vorpruefung_stopp(self):
        r = ft.gate(storyboard(), budget(), {}, {}, 's01', True)
        self.assertEqual(r['verdict'], 'stop')
        self.assertTrue(any('Vorprüfung' in x for x in r['reasons']))

    def test_ohne_bestaetigung_stopp(self):
        self.assertEqual(ft.gate(storyboard(), budget(), {}, ALL_PREFLIGHT, 's01', False)['verdict'], 'stop')

    def test_schon_eingereiht_stopp(self):
        reqs = ft.mark_enqueued({}, 's01', 'jobs/request-001.yml')
        r = ft.gate(storyboard(), budget(), reqs, ALL_PREFLIGHT, 's01', True)
        self.assertEqual(r['verdict'], 'stop')
        self.assertTrue(any('abholen statt neu senden' in x for x in r['reasons']))

    def test_abgelehnt_fragt_nach(self):
        reqs = ft.set_state(ft.mark_enqueued({}, 's01', 'j'), 's01', 'rejected')
        self.assertEqual(ft.gate(storyboard(), budget(), reqs, ALL_PREFLIGHT, 's01', True)['verdict'], 'ask')

    def test_unbekannte_einstellung_und_kaputtes_storyboard(self):
        self.assertEqual(ft.gate(storyboard(), budget(), {}, ALL_PREFLIGHT, 's99', True)['verdict'], 'stop')
        f = storyboard()
        del f['shots'][0]['moves']
        self.assertEqual(ft.gate(f, budget(), {}, ALL_PREFLIGHT, 's01', True)['verdict'], 'stop')

    def test_offene_einstellungen_zaehlen_fuer_die_reserve(self):
        # Rest 0.15 reicht für einen Aufruf, aber nicht für beide offenen Einstellungen: nachfragen
        r = ft.gate(storyboard(), budget(limit_usd=0.15), {}, ALL_PREFLIGHT, 's01', True)
        self.assertEqual(r['verdict'], 'ask')

    def test_preflight(self):
        pf = ft.preflight_confirm({}, ['budget_bestaetigt'])
        self.assertIn('budget_bestaetigt', pf['items'])
        self.assertNotIn('budget_bestaetigt', ft.preflight_missing(pf))
        self.assertEqual(len(ft.preflight_missing(pf)), len(ft.PREFLIGHT) - 1)
        with self.assertRaises(ValueError):
            ft.preflight_confirm(pf, ['gibt_es_nicht'])


class StatusTest(unittest.TestCase):
    def test_kein_fertiges_video_ohne_clips(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = storyboard()
            f['stand'] = {'schnitt': 'fertig', 'export': 'fertig'}
            r = ft.status(f, tmp)
            self.assertFalse(r['video_fertig'])
            self.assertEqual(r['clips_fehlen'], ['s01', 's02'])
            self.assertIn('Kein fertiges Video', r['meldung'])
            for s in f['shots']:
                s['clip'] = f"media/{s['id']}.mp4"
                (Path(tmp) / 'media').mkdir(exist_ok=True)
                (Path(tmp) / s['clip']).write_bytes(b'x')
            r = ft.status(f, tmp)
            self.assertTrue(r['video_fertig'])
            self.assertEqual(r['stand']['clips'], 'fertig')
            f['stand']['export'] = 'offen'
            self.assertFalse(ft.status(f, tmp)['video_fertig'])


class CliTest(unittest.TestCase):
    def run_cli(self, tmp, *args):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ft.main([*map(str, args)])
        return code, out.getvalue()

    def test_ablauf_im_buchordner(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.run_cli(tmp, 'init', tmp, 'demo')[0], 0)
            self.assertEqual(self.run_cli(tmp, 'check', tmp, 'demo')[0], 0)           # Vorlage ist ein gültiges Storyboard
            code, out = self.run_cli(tmp, 'gate', tmp, 'demo', 's01', '--confirmed')
            self.assertEqual(code, 2)                                                # Vorprüfung fehlt
            self.assertIn('STOPP', out)
            keys = []
            for k in ft.PREFLIGHT:
                keys += ['--confirm', k]
            self.assertEqual(self.run_cli(tmp, 'preflight', tmp, 'demo', *keys)[0], 0)
            code, out = self.run_cli(tmp, 'gate', tmp, 'demo', 's01', '--confirmed')
            self.assertEqual((code, out.splitlines()[0]), (0, 'OK: senden erlaubt'), out)
            self.assertEqual(self.run_cli(tmp, 'gate', tmp, 'demo', 's01')[0], 2)    # ohne --confirmed nie
            self.assertEqual(self.run_cli(tmp, 'enqueued', tmp, 'demo', 's01', '--job', 'jobs/request-001.yml')[0], 0)
            self.assertEqual(self.run_cli(tmp, 'gate', tmp, 'demo', 's01', '--confirmed')[0], 2)   # abholen, nicht neu senden
            self.assertEqual(self.run_cli(tmp, 'enqueued', tmp, 'demo', 's01', '--job', 'x')[0], 1)
            self.assertEqual(self.run_cli(tmp, 'record', tmp, 'demo', 's01', '--usd', '0.1', '--outcome', 'ok')[0], 0)
            code, out = self.run_cli(tmp, 'budget', tmp, 'demo')
            self.assertIn('verbraucht 1 Aufrufe / 0.10 USD', out)
            code, out = self.run_cli(tmp, 'cutplan', tmp, 'demo')
            self.assertEqual(code, 0)
            self.assertTrue((Path(tmp) / 'plugins' / 'film' / 'demo' / 'schnittplan.json').is_file())
            self.assertEqual(self.run_cli(tmp, 'connection', tmp, 'demo', 's01', 's02', '--decision', 'harter_schnitt')[0], 0)
            self.assertIn('Kein fertiges Video', self.run_cli(tmp, 'status', tmp, 'demo')[1])

    def test_ungueltige_film_id(self):
        with self.assertRaises(ValueError):
            ft.film_dir('.', '../x')
        self.assertEqual(ft.main(['check', '.', '../x']), 1)


if __name__ == '__main__':
    unittest.main()
