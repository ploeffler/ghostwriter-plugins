#!/usr/bin/env python3
"""Testleser-Runde mit Fragebogen und Auswertung (GhostWriter#649, Plugin leserunde).

  python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py <buch> start <checkout> [--question "…"] [--today JJJJ-MM-TT]
  python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py <buch> fragebogen <checkout>
  python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py <buch> antwort <checkout> <datei> [--today JJJJ-MM-TT]
  python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py <buch> auswertung [--json]
  python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py <buch> liste

Eine Runde gehört zu genau einem Checkout aus `checkouts.yml`. Der Checkout und seine Sperre bleiben im Kern; das Plugin
liest nur Kapitel, Leser und Kennung. Der Fragebogen wird als Markdown mit einem YAML-Antwortblock abgelegt. Beim
Einlesen der Antworten entstehen Befunde unter `editorial/testleser-<checkout>.yml` mit der Quelle „Testleser“; die
Hinweisdurchsicht des Kerns nimmt sie wie andere Befunde auf. Nichts wird automatisch übernommen oder freigegeben.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

import yaml

FOLDER = Path('plugins/leserunde')
ROUNDS = 'runden'
STATUS = ('offen', 'zurueck', 'ausgewertet')
CHECKOUT_RE = re.compile(r'^GW-[A-HJ-NP-Z2-9]{4}$')
DEFAULT_QUESTIONS = [
    {'id': 'stop', 'text': 'Wo hast du aufgehört?'},
    {'id': 'unclear', 'text': 'Welche Figur oder Stelle war unklar?'},
    {'id': 'surprise', 'text': 'Was hat überrascht?'},
    {'id': 'change', 'text': 'Was würdest du ändern?'},
]
ANSWER_KEYS = {'ratings', 'quotes'}
SCALE = 5


class LeserundeError(ValueError):
    """Ein Fehler, den der Befehl als verständliche Meldung ausgibt."""


def text(value):
    return str(value or '').strip()


def read_yaml(path):
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        return yaml.safe_load(path.read_text(encoding='utf-8')) or {}
    except yaml.YAMLError as exc:
        raise LeserundeError(f'{path}: kein gültiges YAML ({exc})') from exc


def write_yaml(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=100), encoding='utf-8')


def config(book):
    data = read_yaml(Path(book) / 'ghostwriter.yml')
    if not isinstance(data, dict):
        raise LeserundeError('ghostwriter.yml enthält kein Objekt.')
    return data


def chapter_list(book):
    """[(id, nummer, titel, [abschnitt-ids])] in Buchreihenfolge."""
    data = config(book)
    chapters = ((data.get('structure') or {}).get('chapters') or [])
    out = []
    for number, chapter in enumerate(chapters, 1):
        if not isinstance(chapter, dict) or not chapter.get('id'):
            continue
        sections = [s.get('id') for s in chapter.get('sections') or [] if isinstance(s, dict) and s.get('id')]
        out.append((chapter['id'], number, text(chapter.get('title')) or chapter['id'], sections))
    return out


def chapter_map(book):
    return {cid: (number, title, sections) for cid, number, title, sections in chapter_list(book)}


def all_sections(book):
    return {sid for _, _, _, sections in chapter_list(book) for sid in sections}


def section_map(book):
    """{abschnitt-id: (kapitelnummer, kapiteltitel, abschnittstitel)} aus ghostwriter.yml."""
    data = config(book)
    out = {}
    for number, chapter in enumerate((data.get('structure') or {}).get('chapters') or [], 1):
        if not isinstance(chapter, dict):
            continue
        for section in chapter.get('sections') or []:
            if isinstance(section, dict) and section.get('id'):
                out[section['id']] = (number, text(chapter.get('title')) or chapter.get('id', ''),
                                      text(section.get('title')) or section['id'])
    return out


def checkout_entry(book, checkout_id):
    path = Path(book) / 'checkouts.yml'
    data = read_yaml(path)
    entries = data.get('checkouts') if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise LeserundeError(f'{path}: keine Liste „checkouts“ gefunden.')
    for entry in entries:
        if isinstance(entry, dict) and entry.get('id') == checkout_id:
            if entry.get('status') == 'abgebrochen':
                raise LeserundeError(f'Checkout {checkout_id} ist abgebrochen; dafür keine Leserunde anlegen.')
            return entry
    raise LeserundeError(f'Checkout {checkout_id} fehlt in {path}.')


def scope_chapters(book, entry):
    known = chapter_map(book)
    area = entry.get('bereich') or {}
    if area.get('book'):
        return [cid for cid, _, _, _ in chapter_list(book)]
    chapters = [str(c) for c in area.get('chapters') or []]
    if not chapters:
        raise LeserundeError(f'Checkout {entry.get("id")} hat keinen Bereich.')
    unknown = [c for c in chapters if c not in known]
    if unknown:
        raise LeserundeError(f'Checkout {entry.get("id")}: unbekannte Kapitel {", ".join(unknown)}.')
    return chapters


def questions_for(custom):
    out = [dict(q) for q in DEFAULT_QUESTIONS]
    used = {q['id'] for q in out}
    for index, value in enumerate(custom or [], 1):
        question = text(value)
        if not question:
            continue
        qid = f'q{index}'
        while qid in used:
            qid += 'x'
        used.add(qid)
        out.append({'id': qid, 'text': question})
    return out


def round_path(book, checkout_id):
    return Path(book) / FOLDER / ROUNDS / f'{checkout_id}.yml'


def questionnaire_path(book, checkout_id):
    return Path(book) / FOLDER / ROUNDS / f'{checkout_id}-fragebogen.md'


def findings_path(book, checkout_id):
    return Path(book) / 'editorial' / f'testleser-{checkout_id}.yml'


def load_round(book, checkout_id):
    data = read_yaml(round_path(book, checkout_id))
    if not data:
        raise LeserundeError(f'Keine Leserunde zu {checkout_id}; zuerst „start“ ausführen.')
    return data


def start_round(book, checkout_id, custom=None, today=None, force=False):
    if not CHECKOUT_RE.fullmatch(str(checkout_id or '')):
        raise LeserundeError(f'Ungültige Checkout-Kennung: {checkout_id!r}.')
    entry = checkout_entry(book, checkout_id)
    path = round_path(book, checkout_id)
    if path.exists() and not force:
        raise LeserundeError(f'Leserunde {checkout_id} gibt es schon ({path}). Mit --force neu anlegen.')
    data = {
        'format': 1,
        'checkout': checkout_id,
        'reader': text(entry.get('gegenleser')) or 'Testleser',
        'chapters': scope_chapters(book, entry),
        'created': str(today or datetime.date.today().isoformat()),
        'status': 'offen',
        'questions': questions_for(custom),
        'answers': {},
    }
    write_yaml(path, data)
    write_questionnaire(book, data)
    return data


def questionnaire_text(data):
    lines = [
        f'# Testleser-Fragebogen {data["checkout"]}',
        '',
        f'**Leser:** {data["reader"]}',
        f'**Kapitel:** {", ".join(data["chapters"])}',
        '',
        'Bitte die Fragen beantworten und den YAML-Block unten ausfüllen. Nichts im Manuskript ändern;',
        'die Antworten werden erst beim Einlesen zu Befunden.',
        '',
        '## Fragen',
        '',
    ]
    for number, question in enumerate(data['questions'], 1):
        lines.append(f'{number}. **{question["text"]}**')
    lines += [
        '',
        '## Bewertung je Kapitel',
        '',
        'Schulnote von 1 (sehr gut) bis 5 (schlecht); leer lassen, wenn nicht gelesen.',
        '',
    ]
    for cid in data['chapters']:
        lines.append(f'- {cid}')
    lines += [
        '',
        '## Antworten',
        '',
        '```yaml',
    ]
    answers = {q['id']: '' for q in data['questions']}
    answers['ratings'] = {cid: None for cid in data['chapters']}
    answers['quotes'] = []
    lines.append(yaml.safe_dump(answers, allow_unicode=True, sort_keys=False).rstrip())
    lines += ['```', '']
    return '\n'.join(lines)


def write_questionnaire(book, data):
    path = questionnaire_path(book, data['checkout'])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(questionnaire_text(data), encoding='utf-8')
    return path


def _yaml_block(raw):
    blocks = re.findall(r'```ya?ml\s*\n(.*?)\n```', raw, re.S | re.I)
    for block in reversed(blocks):
        try:
            data = yaml.safe_load(block)
        except yaml.YAMLError:
            continue
        if isinstance(data, dict):
            return data
    return None


def parse_answers(path, round_data):
    path = Path(path)
    if not path.is_file():
        raise LeserundeError(f'Antwortdatei fehlt: {path}')
    raw = path.read_text(encoding='utf-8')
    if path.suffix.lower() == '.json':
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise LeserundeError(f'{path}: kein gültiges JSON ({exc})') from exc
    elif path.suffix.lower() in ('.yml', '.yaml'):
        try:
            data = yaml.safe_load(raw)
        except yaml.YAMLError as exc:
            raise LeserundeError(f'{path}: kein gültiges YAML ({exc})') from exc
    else:
        data = _yaml_block(raw)
        if data is None:
            raise LeserundeError(f'{path}: kein YAML-Antwortblock gefunden.')
    if not isinstance(data, dict):
        raise LeserundeError(f'{path}: Antworten müssen ein Objekt sein.')
    if isinstance(data.get('answers'), dict):
        data = data['answers']
    question_ids = {q['id'] for q in round_data.get('questions') or []}
    allowed = question_ids | ANSWER_KEYS
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise LeserundeError(f'{path}: unbekannte Antwortfelder: {", ".join(unknown)}')
    answers = {}
    for qid in question_ids:
        value = data.get(qid)
        if value is None:
            continue
        if not isinstance(value, str):
            raise LeserundeError(f'{path}: Antwort „{qid}“ muss Text sein.')
        value = value.strip()
        if value:
            answers[qid] = value
    ratings = data.get('ratings') or {}
    if not isinstance(ratings, dict):
        raise LeserundeError(f'{path}: „ratings“ muss ein Objekt sein.')
    for cid, value in ratings.items():
        if value in (None, ''):
            continue
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise LeserundeError(f'{path}: Bewertung für {cid} ist keine Zahl.') from exc
        if not 1 <= number <= SCALE:
            raise LeserundeError(f'{path}: Bewertung für {cid} liegt nicht zwischen 1 und {SCALE}.')
        answers.setdefault('ratings', {})[str(cid)] = int(number) if number.is_integer() else number
    quotes = data.get('quotes') or []
    if not isinstance(quotes, list):
        raise LeserundeError(f'{path}: „quotes“ muss eine Liste sein.')
    for number, quote in enumerate(quotes, 1):
        if isinstance(quote, str):
            quote = {'text': quote}
        if not isinstance(quote, dict):
            raise LeserundeError(f'{path}: Zitat {number} ist kein Objekt oder Text.')
        unknown_quote = sorted(set(quote) - {'chapter', 'section', 'text'})
        if unknown_quote:
            raise LeserundeError(f'{path}: Zitat {number} hat unbekannte Felder: {", ".join(unknown_quote)}')
        body = text(quote.get('text'))
        if not body:
            raise LeserundeError(f'{path}: Zitat {number} hat keinen Text.')
        item = {'text': body}
        if quote.get('chapter') is not None:
            item['chapter'] = str(quote['chapter'])
        if quote.get('section') is not None:
            item['section'] = str(quote['section'])
        answers.setdefault('quotes', []).append(item)
    if not answers:
        raise LeserundeError(f'{path}: keine Antworten gefunden.')
    return answers


def validate_answers(book, answers):
    chapters = chapter_map(book)
    sections = all_sections(book)
    for cid, value in (answers.get('ratings') or {}).items():
        if cid not in chapters:
            raise LeserundeError(f'Bewertung für unbekanntes Kapitel {cid}.')
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise LeserundeError(f'Bewertung für {cid} ist keine Zahl.') from exc
        if not 1 <= number <= SCALE:
            raise LeserundeError(f'Bewertung für {cid} liegt nicht zwischen 1 und {SCALE}.')
    for number, quote in enumerate(answers.get('quotes') or [], 1):
        cid = quote.get('chapter')
        sid = quote.get('section')
        if cid and cid not in chapters:
            raise LeserundeError(f'Zitat {number}: unbekanntes Kapitel {cid}.')
        if sid and sid not in sections:
            raise LeserundeError(f'Zitat {number}: unbekannter Abschnitt {sid}.')
        if sid and cid and sid not in chapters[cid][2]:
            raise LeserundeError(f'Zitat {number}: Abschnitt {sid} gehört nicht zu Kapitel {cid}.')


def validate_round(book, data, source=''):
    """Prüft eine Runde; wirft LeserundeError mit einer Meldung."""
    where = source or 'Leserunde'
    if not isinstance(data, dict):
        raise LeserundeError(f'{where}: Inhalt ist kein Objekt.')
    if data.get('format') != 1:
        raise LeserundeError(f'{where}: format muss 1 sein.')
    checkout_id = text(data.get('checkout'))
    if not CHECKOUT_RE.fullmatch(checkout_id):
        raise LeserundeError(f'{where}: ungültige Checkout-Kennung „{checkout_id}“.')
    entry = checkout_entry(book, checkout_id)
    if not text(data.get('reader')):
        raise LeserundeError(f'{where}: reader fehlt.')
    chapters = data.get('chapters')
    known = chapter_map(book)
    if not isinstance(chapters, list) or not chapters:
        raise LeserundeError(f'{where}: chapters muss eine nicht leere Liste sein.')
    unknown = [str(c) for c in chapters if str(c) not in known]
    if unknown:
        raise LeserundeError(f'{where}: unbekannte Kapitel {", ".join(unknown)}.')
    outside = [str(c) for c in chapters if str(c) not in scope_chapters(book, entry)]
    if outside:
        raise LeserundeError(f'{where}: Kapitel außerhalb des Checkouts: {", ".join(outside)}.')
    if data.get('status') not in STATUS:
        raise LeserundeError(f'{where}: status muss einer von {", ".join(STATUS)} sein.')
    questions = data.get('questions')
    if not isinstance(questions, list) or not questions:
        raise LeserundeError(f'{where}: questions muss eine nicht leere Liste sein.')
    qids = set()
    for number, question in enumerate(questions, 1):
        if not isinstance(question, dict) or not text(question.get('id')) or not text(question.get('text')):
            raise LeserundeError(f'{where}: Frage {number} braucht id und text.')
        if not re.fullmatch(r'[a-z][a-z0-9_-]*', question['id']):
            raise LeserundeError(f'{where}: Frage {number} hat eine ungültige id.')
        if question['id'] in qids:
            raise LeserundeError(f'{where}: Frage {question["id"]} ist doppelt.')
        qids.add(question['id'])
    answers = data.get('answers') or {}
    if not isinstance(answers, dict):
        raise LeserundeError(f'{where}: answers muss ein Objekt sein.')
    unknown_answers = sorted(set(answers) - qids - ANSWER_KEYS)
    if unknown_answers:
        raise LeserundeError(f'{where}: unbekannte Antwortfelder {", ".join(unknown_answers)}.')
    for qid in qids:
        if qid in answers and not isinstance(answers[qid], str):
            raise LeserundeError(f'{where}: Antwort {qid} muss Text sein.')
    validate_answers(book, answers)
    if data.get('status') in ('zurueck', 'ausgewertet') and not answers:
        raise LeserundeError(f'{where}: Status {data["status"]} ohne Antworten.')
    return True


def answer_round(book, checkout_id, path, today=None):
    data = load_round(book, checkout_id)
    answers = parse_answers(path, data)
    validate_answers(book, answers)
    data['answers'] = answers
    data['status'] = 'zurueck'
    data['returned'] = str(today or datetime.date.today().isoformat())
    write_yaml(round_path(book, checkout_id), data)
    findings = findings_for(book, data)
    out = findings_path(book, checkout_id)
    write_yaml(out, findings)
    return data, out


def _section_label(book, chapter_id, section_id):
    if not section_id or section_id == 'book':
        return 'ganzes Buch'
    if book:
        section = section_map(book).get(section_id)
        if section:
            number, chapter_title, section_title = section
            return f'Kapitel {number} „{chapter_title}“ · {section_title}'
        if chapter_id in chapter_map(book):
            number, title, _ = chapter_map(book)[chapter_id]
            return f'Kapitel {number} „{title}“'
    return section_id


def findings_for(book, data):
    chapters = chapter_map(book)
    reader = text(data.get('reader')) or 'Testleser'
    checkout_id = data['checkout']
    source = f'Testleser {reader} ({checkout_id})'
    answers = data.get('answers') or {}
    befunde = []

    def add(abschnitt, art, befund, frage='', schweregrad='gering'):
        item = {
            'id': f'b-{len(befunde) + 1:03d}',
            'abschnitt': abschnitt or 'book',
            'art': art,
            'befund': befund,
            'status': 'offen',
            'quelle': source,
            'gegenleser': reader,
        }
        if frage:
            item['frage'] = frage
        if schweregrad:
            item['schweregrad'] = schweregrad
        befunde.append(item)

    for question in data.get('questions') or []:
        qid = question.get('id')
        value = text(answers.get(qid))
        if not value:
            continue
        label = text(question.get('text')) or qid
        if qid == 'stop':
            add('book', 'buchweit', f'Testleser {reader} hat bei „{value}“ aufgehört.', 'Prüfen, ob die Stelle trägt oder gekürzt werden soll.', 'mittel')
        elif qid == 'unclear':
            add('book', 'buchweit', f'Testleser {reader} fand unklar: {value}', 'Prüfen, ob die Figur oder Stelle klarer eingeführt werden soll.')
        elif qid == 'surprise':
            add('book', 'buchweit', f'Testleser {reader} hat überrascht: {value}', 'Prüfen, ob die Überraschung beabsichtigt ist.')
        elif qid == 'change':
            add('book', 'buchweit', f'Testleser {reader} würde ändern: {value}', 'Prüfen, ob der Vorschlag zum Buch passt.')
        else:
            add('book', 'buchweit', f'Testleser {reader} zu „{label}“: {value}', 'Prüfen, ob die Antwort eine Änderung nahelegt.')

    for cid, rating in (answers.get('ratings') or {}).items():
        if cid not in chapters:
            continue
        number, title, sections = chapters[cid]
        target = sections[0] if sections else 'book'
        add(target, 'aufbau', f'Testleser-Bewertung Kapitel {number} „{title}“: {rating}/{SCALE}.',
            'Prüfen, ob das Kapitel die Bewertung bestätigt.', 'gering')

    for quote in answers.get('quotes') or []:
        cid = quote.get('chapter')
        sid = quote.get('section')
        if not sid and cid in chapters and chapters[cid][2]:
            sid = chapters[cid][2][0]
        target = sid or 'book'
        where = _section_label(book, cid, sid)
        add(target, 'ton', f'Testleser-Zitat ({reader}, {where}): „{text(quote.get("text"))}“',
            'Prüfen, ob die Stelle überarbeitet werden soll.')

    return {
        'bericht': f'{FOLDER.as_posix()}/{ROUNDS}/{checkout_id}-fragebogen.md',
        'befunde': befunde,
    }


def evaluate(book):
    rounds = []
    for path in sorted((Path(book) / FOLDER / ROUNDS).glob('*.yml')):
        data = read_yaml(path)
        if isinstance(data, dict) and data.get('answers'):
            rounds.append(data)
    chapters = chapter_map(book)
    readers = [text(r.get('reader')) or 'Testleser' for r in rounds]
    stops = {}
    ratings = {}
    quotes = []
    for round_data in rounds:
        reader = text(round_data.get('reader')) or 'Testleser'
        answers = round_data.get('answers') or {}
        stop = text(answers.get('stop'))
        if stop:
            stops.setdefault(stop, []).append(reader)
        for cid, value in (answers.get('ratings') or {}).items():
            if cid in chapters:
                ratings.setdefault(cid, []).append(float(value))
        for quote in answers.get('quotes') or []:
            cid = quote.get('chapter') or ''
            sid = quote.get('section') or ''
            if not sid and cid in chapters and chapters[cid][2]:
                sid = chapters[cid][2][0]
            quotes.append({'reader': reader, 'checkout': round_data.get('checkout', ''),
                           'chapter': cid, 'section': sid, 'label': _section_label(book, cid, sid),
                           'text': quote.get('text', '')})
    common = {}
    for quote in quotes:
        key = (quote['chapter'], quote['section'])
        common.setdefault(key, []).append(quote)
    rating_rows = []
    for cid, values in ratings.items():
        number, title, _ = chapters[cid]
        rating_rows.append({'chapter': cid, 'number': number, 'title': title,
                            'average': round(sum(values) / len(values), 2), 'count': len(values)})
    rating_rows.sort(key=lambda row: row['number'])
    common_rows = []
    for (cid, sid), items in common.items():
        if len(items) < 2:
            continue
        common_rows.append({'chapter': cid, 'section': sid,
                            'label': _section_label(book, cid, sid),
                            'count': len(items), 'quotes': items})
    common_rows.sort(key=lambda row: (-row['count'], row['label']))
    return {'readers': readers, 'stops': stops, 'ratings': rating_rows,
            'quotes': quotes, 'common': common_rows}


def evaluation_text(result):
    lines = [f'## Testleser-Runde: {len(result["readers"])} Rückmeldung(en)', '']
    if not result['readers']:
        lines.append('Noch keine Antworten eingelesen.')
        return '\n'.join(lines)
    if result['stops']:
        lines += ['### Abbruchstellen', '']
        for stop, readers in sorted(result['stops'].items(), key=lambda item: (-len(item[1]), item[0])):
            lines.append(f'- {len(readers)}× „{stop}“ ({", ".join(readers)})')
        lines.append('')
    if result['ratings']:
        lines += ['### Kapitelbewertungen', '']
        for row in result['ratings']:
            average = f'{row["average"]:.1f}'.replace('.', ',')
            lines.append(f'- Kapitel {row["number"]} „{row["title"]}“: {average} ({row["count"]})')
        lines.append('')
    if result['common']:
        lines += ['### Häufige Stellen', '']
        for row in result['common']:
            lines.append(f'- {row["label"]}: {row["count"]} Zitate')
        lines.append('')
    if result['quotes']:
        lines += ['### Zitate', '']
        for quote in result['quotes']:
            lines.append(f'- {quote["reader"]} ({quote["label"]}): „{quote["text"]}“')
        lines.append('')
    return '\n'.join(lines).rstrip() + '\n'


def list_rounds(book):
    folder = Path(book) / FOLDER / ROUNDS
    rows = []
    for path in sorted(folder.glob('*.yml')):
        data = read_yaml(path)
        if isinstance(data, dict):
            rows.append((data.get('checkout', path.stem), data.get('reader', ''),
                         data.get('status', ''), len(data.get('answers') or {})))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('book')
    sub = ap.add_subparsers(dest='cmd', required=True)
    start = sub.add_parser('start', help='Leserunde zu einem Checkout anlegen')
    start.add_argument('checkout')
    start.add_argument('--question', action='append', default=[], help='zusätzliche Frage (mehrfach möglich)')
    start.add_argument('--today')
    start.add_argument('--force', action='store_true')
    fragebogen = sub.add_parser('fragebogen', help='Fragebogen aus der Runde neu schreiben')
    fragebogen.add_argument('checkout')
    antwort = sub.add_parser('antwort', help='Antworten einlesen und Befunde schreiben')
    antwort.add_argument('checkout')
    antwort.add_argument('file')
    antwort.add_argument('--today')
    auswertung = sub.add_parser('auswertung', help='Antworten über alle Leser auswerten')
    auswertung.add_argument('--json', action='store_true')
    liste = sub.add_parser('liste', help='Leserunden anzeigen')
    args = ap.parse_args(argv)
    try:
        if args.cmd == 'start':
            data = start_round(args.book, args.checkout, args.question, args.today, args.force)
            print(f'Leserunde {data["checkout"]} für {data["reader"]}: {questionnaire_path(args.book, data["checkout"])}')
        elif args.cmd == 'fragebogen':
            data = load_round(args.book, args.checkout)
            print(write_questionnaire(args.book, data))
        elif args.cmd == 'antwort':
            data, out = answer_round(args.book, args.checkout, args.file, args.today)
            print(f'{len((data.get("answers") or {}).get("quotes") or [])} Zitate, Befunde: {out}')
        elif args.cmd == 'auswertung':
            result = evaluate(args.book)
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                print(evaluation_text(result))
        elif args.cmd == 'liste':
            for checkout, reader, status, count in list_rounds(args.book):
                print(f'{checkout}\t{reader}\t{status}\t{count}')
        return 0
    except LeserundeError as exc:
        print(f'Fehler: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
