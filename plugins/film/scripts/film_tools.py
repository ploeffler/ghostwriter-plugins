#!/usr/bin/env python3
"""Plugin film: Storyboard prüfen, Budget und Restguthaben rechnen, Wiederaufnahme sichern, Schnittplan bauen.

Alles läuft ohne Netz. Bezahlt wird nie hier: Das Skript entscheidet nur, ob der Assistent einen Medien-Auftrag
einreihen darf (`gate`); eingereiht wird mit dem Kern (`python scripts/jobs.py <buch> enqueue --type media …`),
der die `request_id` sofort sichert und nur abholt, nie zweimal sendet (ploeffler/GhostWriter#701).

Daten im Buch: `plugins/film/<film-id>/` mit
  film.yml          Storyboard (Figuren, Einstellungen, Musik, Stände)
  budget.yml        Obergrenze, Preis, Aufrufe, Kontoguthaben
  anfragen.yml      je Einstellung: Auftrag in der Warteschlange und Zustand (Wiederaufnahme)
  vorpruefung.yml   bestätigte Checkliste vor dem ersten bezahlten Aufruf
  anschluesse.yml   Entscheidungen zu Anschlüssen zwischen Einstellungen
  schnittplan.json  maschinenlesbarer Schnittplan (erzeugt)

Aufrufe (`<buch>` = Buchordner, `<film>` = Film-ID):
  film_tools.py init <buch> <film>                       Vorlagen anlegen (nichts wird überschrieben)
  film_tools.py check <buch> <film>                      Storyboard prüfen
  film_tools.py status <buch> <film>                     Stände getrennt melden
  film_tools.py budget <buch> <film>                     Restguthaben-Zeile für jede Übergabe
  film_tools.py gate <buch> <film> <einstellung> [--confirmed]   darf ein bezahlter Aufruf gesendet werden?
  film_tools.py record <buch> <film> <einstellung> --usd X --outcome ok|rejected|failed
  film_tools.py enqueued <buch> <film> <einstellung> --job <pfad> [--retry]
  film_tools.py state <buch> <film> <einstellung> queued|submitted|done|rejected|failed
  film_tools.py preflight <buch> <film> [--confirm <punkt> ...]
  film_tools.py cutplan <buch> <film>                    Schnittplan schreiben und anzeigen
  film_tools.py connection <buch> <film> <von> <nach> --decision angeglichen|harter_schnitt [--note T]

Rückgabewerte von `gate`: 0 = ok, 3 = vor dem Senden nachfragen, 2 = nicht senden.
"""
import argparse
import datetime
import json
import os
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
DATA = Path('plugins') / 'film'

STAGES = ('bilder', 'clips', 'schnitt', 'ton', 'export', 'speicherung', 'uebernahme', 'veroeffentlichung')
STAGE_STATES = ('offen', 'laeuft', 'fertig')
REQUEST_STATES = ('queued', 'submitted', 'done', 'rejected', 'failed')
OUTCOMES = ('ok', 'rejected', 'failed')
DECISIONS = ('angeglichen', 'harter_schnitt')

# Vorprüfung als Gate (ghostwriter-plugins#3, Regeln aus ploeffler/GhostWriter#532)
PREFLIGHT = {
    'auftrag_gelesen': 'Auftrag, Kommentare und Übergaben des Films gelesen',
    'vorgaengeranalyse_gelesen': 'Analyse und Lernprotokoll der vorigen Einstellung bzw. des vorigen Films gelesen und angewendet',
    'kriterien_festgehalten': 'Prüfkriterien für diese Einstellung vorab festgehalten (nicht erst nach dem Ergebnis)',
    'anschluss_geprueft': 'Anfangsbild gegen das tatsächliche Schlussbild der vorigen Einstellung verglichen',
    'budget_bestaetigt': 'Obergrenze, Preis je Aufruf und Reserve vom Benutzer im Chat bestätigt',
    'anleitung_aktuell': 'Wiederaufnahme-Anleitung ist aktuell (Stand, Budget, offene Einstellungen)',
}


# ---------- Dateien ----------

def read(path, default=None):
    path = Path(path)
    if not path.is_file():
        return default
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    return default if data is None else data


def write(path, data):
    """Atomar schreiben, damit ein Abbruch nie eine halbe Datei hinterlässt."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + '\n' if path.suffix == '.json' else \
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.' + path.name, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def film_dir(book, film):
    if not film or '/' in film or '\\' in film or film.startswith('.'):
        raise ValueError(f'Ungültige Film-ID: {film!r}')
    return Path(book) / DATA / film


def today():
    return datetime.date.today().isoformat()


# ---------- Storyboard ----------

def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def check_storyboard(film):
    """(Fehler, Hinweise) zum Storyboard. Fehler verhindern jeden bezahlten Aufruf."""
    errors, notes = [], []
    if not isinstance(film, dict):
        return ['film.yml ist leer oder kein Verzeichnis'], notes
    for key in ('id', 'title'):
        if not film.get(key):
            errors.append(f'Feld „{key}“ fehlt')
    cast = {}
    for c in film.get('characters') or []:
        name = (c or {}).get('name')
        if name:
            cast[name] = c
        if name and (c or {}).get('adult') is not True:
            errors.append(f'Figur „{name}“: adult: true fehlt (Figuren sind in jeder Szene eindeutig erwachsen)')
    shots = film.get('shots') or []
    if not shots:
        errors.append('Keine Einstellungen (shots) im Storyboard')
    seen = set()
    for n, s in enumerate(shots, 1):
        sid = (s or {}).get('id')
        label = f'Einstellung {sid or n}'
        if not sid:
            errors.append(f'Einstellung {n}: id fehlt')
            continue
        if sid in seen:
            errors.append(f'{label}: id doppelt')
        seen.add(sid)
        dur = _num(s.get('duration'))
        if not dur or dur <= 0:
            errors.append(f'{label}: duration (Schnittlänge in Sekunden) fehlt oder ist nicht positiv')
        for key, what in (('action', 'Hauptaktion'), ('stays', 'bleibt unverändert'), ('moves', 'bewegt sich'), ('start_image', 'Anfangsbild')):
            if not s.get(key):
                errors.append(f'{label}: {key} ({what}) fehlt')
        for name in s.get('characters') or []:
            if name not in cast:
                errors.append(f'{label}: Figur „{name}“ steht nicht unter characters')
        native = _num(s.get('native_seconds'))
        src_in = _num(s.get('source_in')) or 0.0
        if native is not None and dur and src_in + dur > native + 1e-9:
            errors.append(f'{label}: Schnittlänge {dur:g} s ab {src_in:g} s reicht über die Clip-Länge {native:g} s hinaus')
        event = _num(s.get('event_at'))
        if event is not None and dur and not (src_in <= event <= src_in + dur):
            notes.append(f'{label}: Ereigniszeit {event:g} s liegt außerhalb des verwendeten Teils ({src_in:g}–{src_in + dur:g} s); '
                         'die Handlung passiert im Schnitt nicht oder zu spät')
        if not s.get('end_image') and n < len(shots):
            notes.append(f'{label}: kein Schlussbild vorgesehen; der Anschluss wird am tatsächlichen Schlussbild des Clips geprüft')
    music = film.get('music') or {}
    if music and not _num(music.get('bpm')):
        notes.append('music: bpm fehlt, Schnitte werden nicht gegen den Takt gerechnet')
    return errors, notes


def cutplan(film):
    """Schnittplan: Zeitleiste aus Schnittlängen und Überblendungen, optional gegen den Takt gerechnet."""
    errors, _ = check_storyboard(film)
    if errors:
        raise ValueError('Storyboard hat Fehler: ' + '; '.join(errors[:3]))
    fps = _num(film.get('fps')) or 24.0
    music = film.get('music') or {}
    bpm, offset = _num(music.get('bpm')), _num(music.get('offset')) or 0.0
    clips, end = [], 0.0
    for s in film['shots']:
        start = max(0.0, end - (_num(s.get('transition')) or 0.0))
        dur = float(s['duration'])
        clip = {'shot': s['id'], 'file': s.get('clip'), 'source_in': _num(s.get('source_in')) or 0.0,
                'start': round(start, 3), 'duration': round(dur, 3), 'end': round(start + dur, 3)}
        if bpm:
            beat = 60.0 / bpm
            k = round((start - offset) / beat)
            clip['beat_deviation'] = round(start - (offset + k * beat), 3)
        clips.append(clip)
        end = start + dur
    plan = {'film': film['id'], 'fps': fps, 'total_seconds': round(end, 3), 'frames': round(end * fps), 'clips': clips}
    if music:
        plan['music'] = {k: music[k] for k in ('file', 'bpm', 'offset', 'rights') if k in music}
    return plan


# ---------- Budget und Restguthaben ----------

def _d(value):
    return Decimal(str(value)) if value not in (None, '') else None


def _f(value):
    return None if value is None else float(round(value, 4))


def summary(budget, open_shots):
    """Rechenweg: Rest = Obergrenze − verbraucht; Reserve = Rest − Preis × offene Einstellungen.
    Abgelehnte und fehlgeschlagene Aufrufe zählen mit (sie kosten oder können kosten)."""
    limit, price, balance = _d(budget.get('limit_usd')), _d(budget.get('price_usd')), _d(budget.get('account_balance_usd'))
    calls = budget.get('calls') or []
    used = sum((_d(c.get('usd')) or Decimal(0) for c in calls), Decimal(0))
    rest = limit - used if limit is not None else None
    reserve = rest - price * open_shots if rest is not None and price is not None else None
    return {'limit_usd': _f(limit), 'price_usd': _f(price), 'calls': len(calls),
            'rejected': sum(1 for c in calls if c.get('outcome') == 'rejected'),
            'used_usd': _f(used), 'rest_usd': _f(rest), 'open_shots': open_shots, 'reserve_usd': _f(reserve),
            'account_balance_usd': _f(balance), 'as_of': budget.get('as_of')}


def budget_line(s):
    """Pflichtzeile jeder Übergabe (Regel aus #532)."""
    def usd(v):
        return 'unbekannt' if v is None else f'{v:.2f} USD'
    return (f"Restguthaben: Obergrenze {usd(s['limit_usd'])}, verbraucht {s['calls']} Aufrufe / {usd(s['used_usd'])} "
            f"(geschätzt, {s['rejected']} abgelehnte mitgezählt), Rest {usd(s['rest_usd'])}, offene Einstellungen {s['open_shots']}, "
            f"Reserve für Korrekturen {usd(s['reserve_usd'])}, Kontoguthaben beim Anbieter {usd(s['account_balance_usd'])}, "
            f"Stand {s['as_of'] or 'unbekannt'}")


def gate_budget(budget, open_shots, confirmed):
    """Darf jetzt ein bezahlter Aufruf gesendet werden? verdict: ok, ask (nachfragen) oder stop (nicht senden).

    Die Obergrenze ist kein Auftrag: ohne ausdrückliche Bestätigung im Chat gibt es nie „ok“.
    `open_shots` zählt die Einstellung mit, die jetzt gesendet werden soll."""
    s = summary(budget, open_shots)
    reasons, warnings = [], []
    verdict = 'ok'

    def worse(new):
        nonlocal verdict
        order = {'ok': 0, 'ask': 1, 'stop': 2}
        if order[new] > order[verdict]:
            verdict = new

    if not confirmed:
        reasons.append('Ausdrückliche Bestätigung für diesen Aufruf im Chat fehlt')
        worse('stop')
    if s['limit_usd'] is None or s['price_usd'] is None:
        reasons.append('Obergrenze (limit_usd) oder Preis je Aufruf (price_usd) fehlt: nachfragen')
        worse('ask')
        return {'verdict': verdict, 'reasons': reasons, 'warnings': warnings, 'summary': s}
    price, rest, balance = s['price_usd'], s['rest_usd'], s['account_balance_usd']
    effective = rest if balance is None else min(rest, balance)
    if effective < price:
        reasons.append(f'Rest {rest:.2f} USD' + ('' if balance is None else f', Konto {balance:.2f} USD') + f' reicht nicht für einen Aufruf zu {price:.2f} USD')
        worse('stop')
    if balance is not None and balance < rest:
        warnings.append(f'Kontoguthaben {balance:.2f} USD liegt unter dem vereinbarten Rest {rest:.2f} USD: es gilt das niedrigere')
    if s['reserve_usd'] is not None and s['reserve_usd'] < 0:
        reasons.append(f'Reserve ist negativ ({s["reserve_usd"]:.2f} USD): die Obergrenze reicht nicht für alle offenen Einstellungen, vorher nachfragen')
        worse('ask')
    elif balance is not None and balance - price * open_shots < 0:
        reasons.append('Kontoguthaben reicht nicht für alle offenen Einstellungen, vorher nachfragen')
        worse('ask')
    else:
        corrections = _d(budget.get('reserve_calls')) or Decimal(0)
        if s['reserve_usd'] is not None and Decimal(str(s['reserve_usd'])) < price_d(price) * corrections:
            warnings.append(f'Reserve {s["reserve_usd"]:.2f} USD liegt unter der gewünschten Korrekturreserve von {corrections} Aufrufen')
    return {'verdict': verdict, 'reasons': reasons, 'warnings': warnings, 'summary': s}


def price_d(value):
    return Decimal(str(value))


def record_call(budget, shot, usd, outcome, at=None):
    if outcome not in OUTCOMES:
        raise ValueError(f'outcome: {", ".join(OUTCOMES)}')
    budget.setdefault('calls', []).append({'shot': shot, 'usd': float(usd), 'outcome': outcome, 'at': at or today()})
    budget['as_of'] = at or today()
    return budget


# ---------- Wiederaufnahme ----------

def next_action(reqs, shot):
    """send = neu einreihen (nach dem Gate), wait = Auftrag liegt schon in der Warteschlange (nur abholen),
    done = Ergebnis liegt vor, ask = abgelehnt oder fehlgeschlagen (nie automatisch wiederholen)."""
    entry = ((reqs or {}).get('shots') or {}).get(shot)
    if not entry:
        return 'send'
    return {'queued': 'wait', 'submitted': 'wait', 'done': 'done'}.get(entry.get('state'), 'ask')


def mark_enqueued(reqs, shot, job, retry=False):
    """Auftrag vermerken. Ein zweites Einreihen derselben Einstellung ist nur nach Ablehnung oder Fehler
    und nur mit `retry` (neue ausdrückliche Bestätigung) erlaubt."""
    action = next_action(reqs, shot)
    if action in ('wait', 'done'):
        raise ValueError(f'Einstellung {shot} ist schon eingereiht ({action}): abholen statt neu senden')
    if action == 'ask' and not retry:
        raise ValueError(f'Einstellung {shot} wurde abgelehnt oder ist fehlgeschlagen: neuer Versuch nur mit ausdrücklicher Bestätigung (--retry)')
    entry = {'job': str(job), 'state': 'queued', 'at': today()}
    old = ((reqs or {}).get('shots') or {}).get(shot)
    if old:
        entry['earlier'] = (old.get('earlier') or []) + [{k: old.get(k) for k in ('job', 'state', 'at')}]
    reqs.setdefault('shots', {})[shot] = entry
    return reqs


def set_state(reqs, shot, state):
    if state not in REQUEST_STATES:
        raise ValueError(f'Zustand: {", ".join(REQUEST_STATES)}')
    entry = (reqs.get('shots') or {}).get(shot)
    if not entry:
        raise ValueError(f'Einstellung {shot} ist nicht eingereiht')
    entry['state'] = state
    entry['at'] = today()
    return reqs


def job_state(job):
    """Zustand aus einer Auftragsdatei des Kerns: `submitted` = gesendet (request_id gesichert),
    `previous_request` oder `error` = endgültig fehlgeschlagen, sonst eingereiht."""
    job = job or {}
    data = job.get('data', job)
    if data.get('error') or data.get('failed_at') or data.get('previous_request'):
        return 'failed'
    return 'submitted' if data.get('submitted') else 'queued'


# ---------- Vorprüfung ----------

def preflight_missing(pf):
    items = (pf or {}).get('items') or {}
    return [k for k in PREFLIGHT if not (items.get(k) or {}).get('confirmed')]


def preflight_confirm(pf, keys):
    unknown = [k for k in keys if k not in PREFLIGHT]
    if unknown:
        raise ValueError('Unbekannter Punkt: ' + ', '.join(unknown))
    pf = pf or {}
    items = pf.setdefault('items', {})
    for k in keys:
        items[k] = {'confirmed': True, 'at': today()}
    return pf


def gate(film, budget, reqs, pf, shot, confirmed):
    """Gesamtentscheidung vor einem bezahlten Aufruf: Storyboard, Vorprüfung, Wiederaufnahme, Budget."""
    reasons, warnings, verdict = [], [], 'ok'
    errors, _ = check_storyboard(film)
    ids = [s.get('id') for s in (film or {}).get('shots') or [] if isinstance(s, dict)]
    if errors:
        reasons += ['Storyboard: ' + e for e in errors[:5]]
        verdict = 'stop'
    if shot not in ids:
        reasons.append(f'Einstellung {shot} steht nicht im Storyboard')
        verdict = 'stop'
    missing = preflight_missing(pf)
    if missing:
        reasons.append('Vorprüfung nicht bestätigt: ' + ', '.join(missing))
        verdict = 'stop'
    action = next_action(reqs, shot)
    if action in ('wait', 'done'):
        reasons.append(f'Einstellung {shot} ist schon eingereiht ({action}): abholen statt neu senden')
        verdict = 'stop'
    elif action == 'ask':
        reasons.append(f'Einstellung {shot} wurde abgelehnt oder ist fehlgeschlagen: kein automatischer neuer Versuch')
        verdict = 'ask' if verdict == 'ok' else verdict
    open_shots = sum(1 for i in ids if next_action(reqs, i) in ('send', 'ask'))
    b = gate_budget(budget or {}, max(open_shots, 1), confirmed)
    reasons += b['reasons']
    warnings += b['warnings']
    order = {'ok': 0, 'ask': 1, 'stop': 2}
    if order[b['verdict']] > order[verdict]:
        verdict = b['verdict']
    return {'verdict': verdict, 'reasons': reasons, 'warnings': warnings, 'summary': b['summary']}


# ---------- Stände ----------

def status(film, base):
    """Stände getrennt melden. „Fertiges Video“ nur, wenn jeder Clip als Datei vorliegt und Schnitt und Export fertig sind."""
    stand = {k: (film.get('stand') or {}).get(k, 'offen') for k in STAGES}
    missing = [s['id'] for s in film.get('shots') or [] if not (s.get('clip') and (Path(base) / s['clip']).is_file())]
    total = len(film.get('shots') or [])
    stand['clips'] = 'fertig' if total and not missing else ('laeuft' if total > len(missing) else 'offen')
    video_done = not missing and total > 0 and stand['schnitt'] == 'fertig' and stand['export'] == 'fertig'
    return {'stand': stand, 'clips_fehlen': missing, 'clips_gesamt': total, 'video_fertig': video_done,
            'meldung': 'Video fertig (alle Clips vorhanden, Schnitt und Export fertig)' if video_done else
            f'Kein fertiges Video: {len(missing)} von {total} Clips fehlen bzw. Schnitt oder Export sind nicht fertig'}


# ---------- Anschlüsse ----------

def record_connection(data, a, b, decision, note=''):
    if decision not in DECISIONS:
        raise ValueError(f'Entscheidung: {", ".join(DECISIONS)}')
    data = data or {}
    data.setdefault('connections', []).append({'von': a, 'nach': b, 'decision': decision, 'note': note, 'at': today()})
    return data


# ---------- Befehlszeile ----------

def _load(book, film_id):
    d = film_dir(book, film_id)
    return d, read(d / 'film.yml', {}), read(d / 'budget.yml', {}), read(d / 'anfragen.yml', {}), read(d / 'vorpruefung.yml', {})


def _open_shots(film, reqs):
    return sum(1 for s in film.get('shots') or [] if next_action(reqs, s.get('id')) in ('send', 'ask'))


def cmd_init(a):
    d = film_dir(a.book, a.film)
    d.mkdir(parents=True, exist_ok=True)
    made = []
    for src in ('film.yml', 'budget.yml', 'vorpruefung.yml', 'prompt-vorlagen.md', 'uebergabe.md', 'lernprotokoll.md'):
        target = d / src
        if target.exists():
            continue
        text = (PLUGIN / 'templates' / src).read_text(encoding='utf-8').replace('<film-id>', a.film)
        target.write_text(text, encoding='utf-8')
        made.append(target.as_posix())
    print('Angelegt: ' + (', '.join(made) if made else 'nichts (alles vorhanden)'))
    return 0


def cmd_check(a):
    _, film, *_ = _load(a.book, a.film)
    errors, notes = check_storyboard(film)
    for e in errors:
        print('FEHLER:', e)
    for n in notes:
        print('Hinweis:', n)
    print('Storyboard in Ordnung' if not errors else f'{len(errors)} Fehler')
    return 1 if errors else 0


def cmd_status(a):
    d, film, *_ = _load(a.book, a.film)
    r = status(film, a.book)
    print(r['meldung'])
    for k, v in r['stand'].items():
        print(f'  {k}: {v}')
    return 0


def cmd_budget(a):
    d, film, budget, reqs, _ = _load(a.book, a.film)
    print(budget_line(summary(budget, _open_shots(film, reqs))))
    return 0


def cmd_gate(a):
    d, film, budget, reqs, pf = _load(a.book, a.film)
    r = gate(film, budget, reqs, pf, a.shot, a.confirmed)
    print({'ok': 'OK: senden erlaubt', 'ask': 'NACHFRAGEN: nicht ohne neue Bestätigung senden', 'stop': 'STOPP: nicht senden'}[r['verdict']])
    for x in r['reasons']:
        print(' -', x)
    for x in r['warnings']:
        print(' Warnung:', x)
    print(budget_line(r['summary']))
    return {'ok': 0, 'ask': 3, 'stop': 2}[r['verdict']]


def cmd_record(a):
    d = film_dir(a.book, a.film)
    budget = record_call(read(d / 'budget.yml', {}), a.shot, a.usd, a.outcome)
    write(d / 'budget.yml', budget)
    print(budget_line(summary(budget, _open_shots(read(d / 'film.yml', {}), read(d / 'anfragen.yml', {})))))
    return 0


def cmd_enqueued(a):
    d = film_dir(a.book, a.film)
    reqs = mark_enqueued(read(d / 'anfragen.yml', {}), a.shot, a.job, retry=a.retry)
    write(d / 'anfragen.yml', reqs)
    print(f'Vermerkt: {a.shot} → {a.job} (queued)')
    return 0


def cmd_state(a):
    d = film_dir(a.book, a.film)
    write(d / 'anfragen.yml', set_state(read(d / 'anfragen.yml', {}), a.shot, a.state))
    print(f'{a.shot}: {a.state}')
    return 0


def cmd_preflight(a):
    d = film_dir(a.book, a.film)
    pf = read(d / 'vorpruefung.yml', {})
    if a.confirm:
        pf = preflight_confirm(pf, a.confirm)
        write(d / 'vorpruefung.yml', pf)
    missing = preflight_missing(pf)
    for k, text in PREFLIGHT.items():
        print(f"[{'x' if k not in missing else ' '}] {k}: {text}")
    return 0 if not missing else 1


def cmd_cutplan(a):
    d, film, *_ = _load(a.book, a.film)
    plan = cutplan(film)
    write(d / 'schnittplan.json', plan)
    for c in plan['clips']:
        extra = f"  Takt {c['beat_deviation']:+.3f} s" if 'beat_deviation' in c else ''
        print(f"{c['start']:7.2f}–{c['end']:7.2f}  {c['shot']}{extra}")
    print(f"Gesamt {plan['total_seconds']} s, {plan['frames']} Bilder bei {plan['fps']:g} fps → {d / 'schnittplan.json'}")
    return 0


def cmd_connection(a):
    d = film_dir(a.book, a.film)
    write(d / 'anschluesse.yml', record_connection(read(d / 'anschluesse.yml', {}), a.von, a.nach, a.decision, a.note or ''))
    print(f'Anschluss {a.von} → {a.nach}: {a.decision}')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def add(name, fn, *extra, shot=False):
        p = sub.add_parser(name)
        p.add_argument('book')
        p.add_argument('film')
        if shot:
            p.add_argument('shot')
        for args, kw in extra:
            p.add_argument(*args, **kw)
        p.set_defaults(fn=fn)
        return p

    add('init', cmd_init)
    add('check', cmd_check)
    add('status', cmd_status)
    add('budget', cmd_budget)
    add('gate', cmd_gate, (['--confirmed'], {'action': 'store_true'}), shot=True)
    add('record', cmd_record, (['--usd'], {'type': float, 'required': True}), (['--outcome'], {'choices': OUTCOMES, 'required': True}), shot=True)
    add('enqueued', cmd_enqueued, (['--job'], {'required': True}), (['--retry'], {'action': 'store_true'}), shot=True)
    add('state', cmd_state, shot=True).add_argument('state', choices=REQUEST_STATES)
    add('preflight', cmd_preflight, (['--confirm'], {'action': 'append', 'choices': list(PREFLIGHT)}))
    add('cutplan', cmd_cutplan)
    p = add('connection', cmd_connection, (['--decision'], {'choices': DECISIONS, 'required': True}), (['--note'], {}))
    p.add_argument('von')
    p.add_argument('nach')
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except (ValueError, OSError, yaml.YAMLError) as e:
        print('Fehler:', e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
