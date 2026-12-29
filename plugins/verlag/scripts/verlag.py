#!/usr/bin/env python3
"""Plugin verlag (Q602, #651): Stand, Entwürfe, Freigabe, Leseprobe, Anschreiben und Liste.

Alles liest den Buchordner (Standard: GW_BOOK oder `.`) und schreibt nur unter `plugins/verlag/`
(Entwürfe, Liste) und `exports/verlag/` (Leseprobe-Auftrag, fertige Anschreiben). Kein Netz, nie ins Manuskript.

  python verlag.py stand [--book PFAD] [--json]
  python verlag.py dokumente [--book PFAD] [--json]
  python verlag.py freigabe <art> --von NAME [--zurueck] [--book PFAD]
  python verlag.py leseprobe [--seiten N] [--kapitel 1,2] [--ref PFAD] [--book PFAD]
  python verlag.py anschreiben --empfaenger NAME [--art verlag|agentur] [--book PFAD]
  python verlag.py liste (list | add --empfaenger N --art verlag|agentur --datum JJJJ-MM-TT [--kanal K] |
                          antwort --empfaenger N --antwort A [--datum D] [--notiz T])

Arten der Entwürfe: expose, synopsis, vita (Dateien `plugins/verlag/entwuerfe/<art>.md`). Eine Freigabe gilt für den
Manuskriptstand, bei dem sie erteilt wurde; ändert sich der freigegebene Text, meldet `dokumente` „veraltet“.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import yaml

ARTEN = ('expose', 'synopsis', 'vita')
EMPFAENGER_ARTEN = ('verlag', 'agentur')
ANTWORTEN = ('offen', 'absage', 'interesse', 'material-angefordert', 'zusage')
MARKER = ('[PLATZHALTER-ANEKDOTE]', '[QUELLE PRÜFEN]', '[MEDIZIN PRÜFEN]')
FRONT = re.compile(r'\A---\n(.*?)\n---\n', re.S)
PLATZHALTER = re.compile(r'\{\{\s*([a-z_]+)\s*\}\}')
TEMPLATES = Path(__file__).resolve().parent.parent / 'templates'
DEFAULT_SEITEN = 30
DEFAULT_ZEICHEN = 1800


def book_dir(arg=None):
    return Path(arg or os.environ.get('GW_BOOK') or '.').resolve()


def read_yaml(path, default=None):
    p = Path(path)
    if not p.is_file():
        return {} if default is None else default
    data = yaml.safe_load(p.read_text(encoding='utf-8'))
    return {} if data is None and default is None else (default if data is None else data)


def config(base):
    cfg = read_yaml(base / 'ghostwriter.yml')
    if not cfg:
        raise SystemExit(f'Kein Buch: {base / "ghostwriter.yml"} fehlt')
    return cfg


def settings(cfg):
    s = (cfg.get('plugins') or {}).get('verlag') or {}
    return s if isinstance(s, dict) else {}


def manuscript(base, section):
    """(Kopf, Manuskripttext) einer Abschnittsdatei; fehlt die Datei, ({}, '')."""
    path = base / section.get('path', '')
    if not section.get('path') or not path.is_file():
        return {}, ''
    text = path.read_text(encoding='utf-8')
    m = FRONT.match(text)
    head = (yaml.safe_load(m.group(1)) or {}) if m else {}
    body = text[m.end():] if m else text
    return head, (body.split('\n## Manuskript\n', 1)[1].strip() if '\n## Manuskript\n' in body else '')


def sections(base, cfg):
    """Alle Abschnitte in Buchreihenfolge: Kapitelnummer, Kopf, Text, freigegeben."""
    out = []
    for number, chapter in enumerate((cfg.get('structure') or {}).get('chapters') or [], 1):
        for section in chapter.get('sections') or []:
            head, text = manuscript(base, section)
            out.append({'kapitel': number, 'kapitel_id': chapter.get('id'), 'id': section.get('id'),
                        'titel': section.get('title'), 'text': text, 'freigegeben': head.get('status') == 'approved'})
    return out


def stand_hash(parts):
    h = hashlib.sha256()
    for p in parts:
        h.update(f"{p['id']}\n{p['text']}\n".encode('utf-8'))
    return h.hexdigest()


def stand(base):
    cfg = config(base)
    s = settings(cfg)
    zeichen = int(s.get('normseite_zeichen') or DEFAULT_ZEICHEN)
    parts = sections(base, cfg)
    frei = [p for p in parts if p['freigegeben']]
    chars = sum(len(p['text']) for p in frei)
    project = cfg.get('project') or {}
    marker = {m: sum(p['text'].count(m) for p in frei) for m in MARKER}
    return {
        'titel': project.get('title') or '', 'untertitel': project.get('subtitle') or '',
        'autor': s.get('autor') or project.get('author') or '', 'sprache': project.get('language') or 'de',
        'genre': s.get('genre') or '', 'zielgruppe': project.get('target_audience') or '',
        'kurzbeschreibung': project.get('description_short') or '', 'beschreibung': project.get('description') or '',
        'kapitel': len((cfg.get('structure') or {}).get('chapters') or []), 'abschnitte': len(parts),
        'freigegeben': len(frei), 'nicht_freigegeben': [p['id'] for p in parts if not p['freigegeben']],
        'zeichen': chars, 'woerter': sum(len(p['text'].split()) for p in frei),
        'normseiten': round(chars / zeichen, 1), 'marker_im_freigegebenen_text': {k: v for k, v in marker.items() if v},
        'manuskript_stand': stand_hash(frei), 'auflage': project.get('current_edition') or 0,
    }


def entwurf_pfad(base, art):
    return base / 'plugins' / 'verlag' / 'entwuerfe' / f'{art}.md'


def lies_entwurf(path):
    text = path.read_text(encoding='utf-8')
    m = FRONT.match(text)
    return ((yaml.safe_load(m.group(1)) or {}) if m else {}), (text[m.end():] if m else text)


def dokumente(base):
    aktuell = stand(base)['manuskript_stand']
    rows = []
    for art in ARTEN:
        path = entwurf_pfad(base, art)
        if not path.is_file():
            rows.append({'art': art, 'status': 'fehlt'})
            continue
        head, _ = lies_entwurf(path)
        if head.get('status') != 'freigegeben':
            rows.append({'art': art, 'status': 'entwurf'})
        elif head.get('manuskript_stand') != aktuell:
            rows.append({'art': art, 'status': 'veraltet', 'freigegeben_von': head.get('freigegeben_von'),
                         'datum': head.get('freigegeben_am')})
        else:
            rows.append({'art': art, 'status': 'freigegeben', 'freigegeben_von': head.get('freigegeben_von'),
                         'datum': head.get('freigegeben_am')})
    return rows


def freigabe(base, art, von, zurueck=False, heute=None):
    """Freigabe eines Entwurfs eintragen oder zurücknehmen. Ruft nur auf, wenn der Autor es ausdrücklich gesagt hat."""
    if art not in ARTEN:
        raise SystemExit(f'Unbekannte Art „{art}“; möglich: {", ".join(ARTEN)}')
    if not str(von).strip():
        raise SystemExit('--von (Name des Autors) ist nötig')
    path = entwurf_pfad(base, art)
    if not path.is_file():
        raise SystemExit(f'Kein Entwurf: {path}')
    head, body = lies_entwurf(path)
    for key in ('status', 'freigegeben_von', 'freigegeben_am', 'manuskript_stand'):
        head.pop(key, None)
    if zurueck:
        head['status'] = 'entwurf'
    else:
        head.update({'status': 'freigegeben', 'freigegeben_von': str(von).strip(),
                     'freigegeben_am': heute or datetime.date.today().isoformat(),
                     'manuskript_stand': stand(base)['manuskript_stand']})
    path.write_text('---\n' + yaml.safe_dump(head, allow_unicode=True, sort_keys=False) + '---\n' + body.lstrip('\n'),
                    encoding='utf-8')
    return head


def leseprobe(base, seiten=None, kapitel=None, ref='.'):
    """Auftrag für den Auszug des Kerns (`build_edition.py <bibliothek> --excerpt …`): nur freigegebene Abschnitte,
    entweder die ersten N Normseiten oder die genannten Kapitel."""
    cfg = config(base)
    s = settings(cfg)
    zeichen = int(s.get('normseite_zeichen') or DEFAULT_ZEICHEN)
    limit = int(seiten or s.get('leseprobe_seiten') or DEFAULT_SEITEN) * zeichen
    parts = sections(base, cfg)
    units, summe, uebersprungen = [], 0, []
    for p in parts:
        if kapitel and p['kapitel'] not in kapitel:
            continue
        if not p['freigegeben']:
            uebersprungen.append(p['id'])
            continue
        if not kapitel and summe >= limit:
            break
        units.append(p['id'])
        summe += len(p['text'])
    project = cfg.get('project') or {}
    request = {'type': 'excerpt', 'excerpt': {
        'title': (project.get('title') or '') + ' – Leseprobe', 'author': s.get('autor') or project.get('author') or '',
        'sources': [{'book': ref, 'units': units}], 'order': 'given', 'formats': ['pdf', 'docx']}}
    return {'auftrag': request, 'abschnitte': len(units), 'normseiten': round(summe / zeichen, 1),
            'nicht_freigegeben_uebersprungen': uebersprungen, 'ende_mitten_im_kapitel': _mitten(parts, units)}


def _mitten(parts, units):
    """Wahr, wenn das letzte Kapitel der Leseprobe nicht vollständig enthalten ist (der Autor soll das wissen)."""
    if not units:
        return False
    last = next(p for p in parts if p['id'] == units[-1])
    rest = [p['id'] for p in parts if p['kapitel'] == last['kapitel'] and p['id'] not in units]
    return bool(rest)


def liste_pfad(base):
    return base / 'plugins' / 'verlag' / 'liste.yml'


def liste_lesen(base):
    data = read_yaml(liste_pfad(base), default={'eintraege': []})
    return data.get('eintraege') or []


def liste_schreiben(base, eintraege):
    path = liste_pfad(base)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({'eintraege': eintraege}, allow_unicode=True, sort_keys=False), encoding='utf-8')


def datum(text):
    try:
        return datetime.date.fromisoformat(text).isoformat()
    except (TypeError, ValueError):
        raise SystemExit(f'Datum „{text}“ ist kein JJJJ-MM-TT')


def liste_add(base, empfaenger, art, tag, kanal=''):
    if art not in EMPFAENGER_ARTEN:
        raise SystemExit(f'Art „{art}“ unbekannt; möglich: {", ".join(EMPFAENGER_ARTEN)}')
    eintraege = liste_lesen(base)
    if any(e.get('empfaenger') == empfaenger for e in eintraege):
        raise SystemExit(f'„{empfaenger}“ steht schon in der Liste (Antwort eintragen mit `liste antwort`)')
    eintrag = {'empfaenger': empfaenger, 'art': art, 'angeschrieben_am': datum(tag), 'kanal': kanal,
               'antwort': 'offen', 'antwort_am': '', 'notiz': ''}
    liste_schreiben(base, eintraege + [eintrag])
    return eintrag


def liste_antwort(base, empfaenger, antwort, tag=None, notiz=''):
    if antwort not in ANTWORTEN:
        raise SystemExit(f'Antwort „{antwort}“ unbekannt; möglich: {", ".join(ANTWORTEN)}')
    eintraege = liste_lesen(base)
    for e in eintraege:
        if e.get('empfaenger') == empfaenger:
            e['antwort'] = antwort
            e['antwort_am'] = datum(tag) if tag else datetime.date.today().isoformat()
            if notiz:
                e['notiz'] = notiz
            liste_schreiben(base, eintraege)
            return e
    raise SystemExit(f'„{empfaenger}“ steht nicht in der Liste')


def anschreiben(base, empfaenger, art='verlag'):
    """Anschreiben aus der Vorlage; fehlende Angaben bleiben als {{platzhalter}} stehen und werden genannt."""
    if art not in EMPFAENGER_ARTEN:
        raise SystemExit(f'Art „{art}“ unbekannt; möglich: {", ".join(EMPFAENGER_ARTEN)}')
    cfg = config(base)
    st = stand(base)
    kontakt = settings(cfg).get('kontakt') or {}
    werte = {'empfaenger': empfaenger, 'titel': st['titel'], 'untertitel': st['untertitel'], 'autor': st['autor'],
             'genre': st['genre'], 'umfang': f"{st['normseiten']} Normseiten ({st['woerter']} Wörter)" if st['woerter'] else '',
             'kurzbeschreibung': st['kurzbeschreibung'], 'zielgruppe': st['zielgruppe'],
             'kontakt_name': kontakt.get('name') or st['autor'], 'kontakt_adresse': kontakt.get('adresse') or '',
             'kontakt_email': kontakt.get('email') or '', 'kontakt_telefon': kontakt.get('telefon') or '',
             'kontakt_web': kontakt.get('web') or '', 'datum': datetime.date.today().isoformat()}
    vorlage = (TEMPLATES / f'anschreiben-{art}.md').read_text(encoding='utf-8')
    fehlt = sorted({k for k in PLATZHALTER.findall(vorlage) if not werte.get(k)})
    text = PLATZHALTER.sub(lambda m: str(werte.get(m.group(1)) or m.group(0)), vorlage)
    return text, fehlt


def schreibe_export(base, name, text):
    path = base / 'exports' / 'verlag' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path


def slug(text):
    t = text.translate(str.maketrans({'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'Ä': 'ae', 'Ö': 'oe', 'Ü': 'ue', 'ß': 'ss'}))
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-') or 'empfaenger'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('stand', 'dokumente'):
        p = sub.add_parser(name)
        p.add_argument('--book')
        p.add_argument('--json', action='store_true')
    p = sub.add_parser('freigabe')
    p.add_argument('art')
    p.add_argument('--von', required=True)
    p.add_argument('--zurueck', action='store_true')
    p.add_argument('--book')
    p = sub.add_parser('leseprobe')
    p.add_argument('--seiten', type=int)
    p.add_argument('--kapitel')
    p.add_argument('--ref', default='.')
    p.add_argument('--book')
    p = sub.add_parser('anschreiben')
    p.add_argument('--empfaenger', required=True)
    p.add_argument('--art', default='verlag')
    p.add_argument('--book')
    p = sub.add_parser('liste')
    p.add_argument('aktion', choices=['list', 'add', 'antwort'])
    p.add_argument('--empfaenger')
    p.add_argument('--art', default='verlag')
    p.add_argument('--datum')
    p.add_argument('--kanal', default='')
    p.add_argument('--antwort')
    p.add_argument('--notiz', default='')
    p.add_argument('--book')
    a = ap.parse_args(argv)
    base = book_dir(a.book)
    if a.cmd == 'stand':
        r = stand(base)
        print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else '\n'.join(f'{k}: {v}' for k, v in r.items()))
    elif a.cmd == 'dokumente':
        r = dokumente(base)
        print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else '\n'.join(
            f"{x['art']}: {x['status']}" + (f" ({x['freigegeben_von']}, {x['datum']})" if x.get('freigegeben_von') else '') for x in r))
    elif a.cmd == 'freigabe':
        h = freigabe(base, a.art, a.von, a.zurueck)
        print(f"{a.art}: {h['status']}")
    elif a.cmd == 'leseprobe':
        kap = [int(x) for x in a.kapitel.split(',') if x.strip()] if a.kapitel else None
        r = leseprobe(base, a.seiten, kap, a.ref)
        if not r['auftrag']['excerpt']['sources'][0]['units']:
            raise SystemExit('Keine freigegebenen Abschnitte für die Leseprobe')
        path = schreibe_export(base, 'leseprobe-auftrag.yml', yaml.safe_dump(r['auftrag'], allow_unicode=True, sort_keys=False))
        print(f"{path}: {r['abschnitte']} Abschnitte, {r['normseiten']} Normseiten")
        if r['nicht_freigegeben_uebersprungen']:
            print('Nicht freigegeben, weggelassen: ' + ', '.join(r['nicht_freigegeben_uebersprungen']))
        if r['ende_mitten_im_kapitel']:
            print('Hinweis: Die Leseprobe endet mitten im Kapitel; Autor fragen, ob ein Kapitel mehr oder weniger besser ist.')
    elif a.cmd == 'anschreiben':
        text, fehlt = anschreiben(base, a.empfaenger, a.art)
        path = schreibe_export(base, f'anschreiben-{slug(a.empfaenger)}.md', text)
        print(path)
        if fehlt:
            print('Fehlende Angaben (Autor fragen, nichts erfinden): ' + ', '.join(fehlt))
    else:
        if a.aktion == 'list':
            for e in liste_lesen(base):
                print(f"{e['empfaenger']} ({e['art']}): {e['angeschrieben_am']}, {e['antwort']}")
        elif a.aktion == 'add':
            if not (a.empfaenger and a.datum):
                raise SystemExit('--empfaenger und --datum sind nötig')
            print(liste_add(base, a.empfaenger, a.art, a.datum, a.kanal)['empfaenger'])
        else:
            if not (a.empfaenger and a.antwort):
                raise SystemExit('--empfaenger und --antwort sind nötig')
            e = liste_antwort(base, a.empfaenger, a.antwort, a.datum, a.notiz)
            print(f"{e['empfaenger']}: {e['antwort']}")


if __name__ == '__main__':
    sys.exit(main())
