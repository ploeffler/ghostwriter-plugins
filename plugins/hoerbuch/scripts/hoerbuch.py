#!/usr/bin/env python3
"""Plugin Hörbuch: Lesetext aus dem Manuskript, Vertonung, Zusammenfügen, Metadaten.

Der Ablauf `.github/workflows/hoerbuch.yml` im Buch-Repository ruft `run` auf; alles andere
ist für Prüfung und Handbetrieb gedacht. Das Plugin lädt keine Gewichte und bündelt keine
Stimme: Es spricht die lokal laufende Engine über HTTP an (Vorgabe `http://127.0.0.1:8080`).

Aufrufe:
  hoerbuch.py prepare  --chapter <kapitelordner> --output <ordner> [--section <datei> ...] [--buch <wurzel>]
  hoerbuch.py check    --chapter <kapitelordner> [--section <datei> ...]
  hoerbuch.py run      --chapter <kapitelordner> --output <ordner> --engine <url> --deadline-seconds <n>
                       --model <name> --voice <name> --engine-ref <commit> --tag <tag>
                       [--run-url <url>] [--vollstaendig true|false] [--section <datei> ...] [--buch <wurzel>]
  hoerbuch.py assemble --output <ordner>
  hoerbuch.py aussprache --buch <wurzel> [--chapter <kapitelordner>] [--offen] [--json]
  hoerbuch.py aussprache --buch <wurzel> --setzen "<Begriff>" --sprech "<Sprechweise>" [--von <Name>] [--notiz "…"]
  hoerbuch.py aussprache --buch <wurzel> --entfernen "<Begriff>"
  hoerbuch.py freigabe --chapter <kapitelordner> --buch <wurzel> --setzen --von <Name> [--notiz "…"]
  hoerbuch.py freigabe --chapter <kapitelordner> --buch <wurzel> [--zuruecknehmen] [--json]

Aussprache und Freigabe liegen im Buch, nicht im Plugin:
  exports/hoerbuch/aussprache.yml      bestätigte Aussprache je Begriff (Begriffsliste, Figuren, Orte)
  exports/hoerbuch/<kapitel>/freigabe.yml   Freigabe des Kapitels nach der Hörkontrolle

Ergebnis im Ausgabeordner (Schnittstelle zu hoerbuch.yml):
  lesetext.txt     vorgelesener Text, Abschnitte durch Leerzeile getrennt
  abschnitte.json  je Abschnitt Nummer, Titel, Quelle, Wörter, text_sha256, Audio, Dauer
  messwerte.json   Modell, Stimme, Revisionen, je Abschnitt Erzeugungsdauer und Faktor, Summen
  hoerbuch.yml     Kapitel, Titel, Tag, Modell, Stimme, Engine, Abschnitte, vollstaendig, Audio
  abschnitt-NN.wav je Abschnitt, mit Textprüfsumme im WAV-Kommentar (Wiederaufnahme)
  kapitel.wav      alle Abschnitte des Kapitels aneinander, nur bei vollständigem Kapitel
  kapitel.mp3      dasselbe als MP3 (nur wenn ffmpeg vorhanden)

Rückgabe: 0 = alle gewählten Abschnitte vertont und Text vollständig, 1 = Fehler oder Grenze
erreicht (Teilergebnis bleibt liegen), 2 = Aufruf nicht verwendbar.
"""
import argparse
import base64
import hashlib
import io
import json
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

import yaml

# Feste Fassungen (A25, #1007): Modell und Decoder über Commit, nicht über Tag oder main.
MODEL = {
    'name': 'TontaubeV1.1-Turbo',
    'repo': 'TontaubeAI/TontaubeV1.1-Turbo',
    'revision': '991eeb789f666d2ccb58e3a0f8175fc52f255874',
    'license': 'Tontaube Community Model License 1.0',
}
DECODER = {
    'name': 'TontaubeV1.1-Flash',
    'repo': 'TontaubeAI/TontaubeV1.1-Flash',
    'revision': '7f320ee371f27742afff24ad5216e28287ea5b50',
    'license': 'Apache-2.0',
}
VOICES = {'Juri': {'license': 'MIT', 'language': 'german', 'style': 'audiobook'}}
DEFAULT_VOICE = 'Juri'
ATTRIBUTION = 'Powered by TontaubeV1'
LICENSE_URL = f'https://huggingface.co/{MODEL["repo"]}/blob/{MODEL["revision"]}/LICENSE'
COMMERCIAL_FREE_EUR = 200000
TIMEOUT_MIN_SECONDS = 30
PAUSE_SECONDS = 0.45

PRONUNCIATION_FILE = Path('exports') / 'hoerbuch' / 'aussprache.yml'
APPROVAL_ROOT = Path('exports') / 'hoerbuch'
TERM_KINDS = {'name': 'Figur', 'place': 'Ort', 'term': 'Begriff'}

MARKER = re.compile(r'\[(?:PLATZHALTER-[A-ZÄÖÜ][A-ZÄÖÜ -]*|(?:QUELLE|MEDIZIN|RECHT|KONTINUITÄT|ÜBERSETZUNG) PRÜFEN)(?::[^\]]*)?\]')
WORD = re.compile(r"[0-9A-Za-zÄÖÜäöüß]+(?:['’][0-9A-Za-zÄÖÜäöüß]+)*")
FRONT_MATTER = re.compile(r'\A---\r?\n(.*?)\r?\n---[ \t]*\r?\n', re.S)
MANUSCRIPT = re.compile(r'^## Manuskript[ \t]*$', re.M)


class HoerbuchError(Exception):
    """Fehler, den der Lauf als Meldung ausgibt (Rückgabe 1)."""


class UsageError(HoerbuchError):
    """Aufruf nicht verwendbar (Rückgabe 2)."""


# ---------------------------------------------------------------- Text

def split_front_matter(text):
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as error:
        raise HoerbuchError(f'Kopfbereich ist kein gültiges YAML: {error.__class__.__name__}')
    return (meta if isinstance(meta, dict) else {}), text[match.end():]


def manuscript_body(text):
    """Alles nach der Überschrift „## Manuskript“ – der einzige Bereich, der vorgelesen wird."""
    match = MANUSCRIPT.search(text)
    if not match:
        raise HoerbuchError('Abschnitt hat keinen Bereich „## Manuskript“')
    return text[match.end():]


def strip_markers(text):
    """Prüfmarker entfernen; Anzahl zurückgeben, damit sie nicht unbemerkt verschwinden."""
    return MARKER.subn('', text)


def _table_cells(line):
    return [cell for cell in (part.strip() for part in line.strip().strip('|').split('|')) if cell]


def _clean_line(line):
    line = re.sub(r'!\[([^\]]*)\]\([^)]*\)', r'\1', line)      # Bild: Alternativtext
    line = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', line)       # Verweis: Beschriftung
    line = re.sub(r'\[\^\d+\]', '', line)                       # Fußnotenzeichen
    line = re.sub(r'<[^>]+>', '', line)                        # HTML-Reste
    return line


def spoken(text):
    """Manuskript in vorlesbaren Text übersetzen: keine Auszeichnung, keine Marker, Tabellen als Sätze."""
    clean, _ = strip_markers(text)
    paragraphs, buffer = [], []

    def flush():
        if buffer:
            joined = re.sub(r'[ \t]+', ' ', ' '.join(part for part in buffer if part)).strip()
            if joined:
                paragraphs.append(joined)
            buffer.clear()

    for raw in clean.splitlines():
        line = raw.rstrip()
        if re.fullmatch(r'\s*\|?[\s:|\-]+\|?\s*', line):
            continue                                     # Trennzeile einer Tabelle
        if line.strip().startswith('|'):
            cells = _table_cells(line)
            if cells:
                flush()
                paragraphs.append(f'{cells[0]}: ' + ', '.join(cells[1:]) + '.' if len(cells) > 1 else cells[0] + '.')
            continue
        if not line.strip():
            flush()
            continue
        if re.match(r'^\s*(?:\[[^\]]+\]:|\[\^\d+\]:)', line):
            continue                                     # Fußnoten- und Verweisdefinitionen
        line = _clean_line(line)
        line = re.sub(r'^\s*(?:#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)', '', line)
        line = line.replace('**', '').replace('*', '').replace('`', '').replace('~~', '')
        line = re.sub(r'[ \t]+', ' ', line).strip()
        line = re.sub(r'\s+([.,;:!?)])', r'\1', line)
        if line:
            buffer.append(line)
    flush()
    return '\n\n'.join(paragraphs)


def words(text):
    """Wörter in Reihenfolge: Buchstaben und Ziffern, Apostroph im Wort, alles andere trennt."""
    return [match.group(0).lower() for match in WORD.finditer(text)]


def manuscript_words(text):
    """Wörter des Manuskripts auf einem zweiten Weg gewinnen – Grundlage des Wortvergleichs."""
    clean, _ = strip_markers(text)
    lines = []
    for raw in clean.splitlines():
        line = raw.rstrip()
        if re.fullmatch(r'\s*\|?[\s:|\-]+\|?\s*', line):
            continue
        if re.match(r'^\s*(?:\[[^\]]+\]:|\[\^\d+\]:)', line):
            continue
        lines.append(_clean_line(line).replace('|', ' '))
    merged = '\n'.join(lines)
    merged = re.sub(r'^\s*(?:#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)', '', merged, flags=re.M)
    return words(merged)


def section_text(path, terms=None):
    """Titel und Lesetext eines Abschnitts; die Datei wird nur gelesen, nie geändert.

    Der Wortvergleich läuft vor der Aussprache: Er prüft das Manuskript gegen den Lesetext,
    nicht gegen die Sprechschreibweise. Erst danach kommen die bestätigten Begriffe hinein,
    und die Prüfsumme gilt für den Text, der wirklich gesprochen wird.
    """
    path = Path(path)
    text = path.read_text(encoding='utf-8')
    meta, body = split_front_matter(text)
    body = manuscript_body(body)
    title = str(meta.get('title') or '').strip()
    if not title:
        heading = re.search(r'^#\s+(.+)$', body, re.M)
        title = heading.group(1).strip() if heading else path.stem
    expected, actual = manuscript_words(body), words(spoken(body))
    first = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b), None)
    if expected != actual:
        where = 'Länge' if first is None else f'Wort {first + 1} ({expected[first]!r} gegen {actual[first]!r})'
        raise HoerbuchError(f'{path.name}: Lesetext weicht vom Manuskript ab ({where})')
    read = f'{title}.\n\n{spoken(body)}' if title else spoken(body)
    spoken_text, applied = apply_pronunciation(read, terms or {})
    return {
        'path': path,
        'title': title,
        'text': spoken_text,
        'words': len(expected),
        'markers': len(MARKER.findall(body)),
        'sha256': hashlib.sha256(spoken_text.encode('utf-8')).hexdigest(),
        'aussprache': applied,
    }


def compare(path):
    """Wortvergleich für die Prüfung: erwartete und gelesene Wörter, erste Abweichung."""
    path = Path(path)
    meta, body = split_front_matter(path.read_text(encoding='utf-8'))
    body = manuscript_body(body)
    expected, actual = manuscript_words(body), words(spoken(body))
    first = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b), None)
    return {
        'section': path.as_posix(),
        'title': str(meta.get('title') or ''),
        'words': len(expected),
        'markers': len(MARKER.findall(body)),
        'leer': not expected,
        'gleich': expected == actual,
        'erste_abweichung': None if first is None else {
            'stelle': first + 1,
            'manuskript': expected[first] if first < len(expected) else None,
            'lesetext': actual[first] if first < len(actual) else None,
        },
    }


def chapter_sections(chapter):
    folder = Path(chapter)
    if not folder.is_dir():
        raise HoerbuchError(f'Kapitelordner fehlt: {folder}')
    sections = sorted((folder / 'sections').glob('*.md'))
    if not sections:
        raise HoerbuchError(f'Kapitel ohne Abschnitte: {folder / "sections"}')
    return sections


def select(folder, chapters, wanted):
    """Gewählte Abschnitte als (Nummer im Kapitel, Pfad); Nummern bleiben auch im Teil-Lauf stabil."""
    if not wanted:
        return [(number, path) for number, path in enumerate(chapters, 1)]
    folder = Path(folder)
    index = {path.resolve(): number for number, path in enumerate(chapters, 1)}
    chosen, unknown = [], []
    for item in wanted:
        candidate = Path(item)
        for guess in (candidate, folder / candidate, folder / 'sections' / candidate):
            if guess.is_file() and guess.resolve() in index:
                candidate = guess
                break
        found = candidate.resolve()
        if found not in index:
            unknown.append(str(item))
        elif (index[found], found) not in chosen:
            chosen.append((index[found], found))
    if unknown:
        raise UsageError('Abschnitte gehören nicht zu diesem Kapitel: ' + ', '.join(unknown))
    return sorted(chosen)


# ---------------------------------------------------------------- Aussprache

def read_yaml(path):
    """YAML-Datei lesen; fehlt sie, kommt {} zurück. Kaputtes YAML ist ein Fehler, kein stiller Rückfall."""
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
    except yaml.YAMLError as error:
        raise HoerbuchError(f'{path.name} ist kein gültiges YAML: {error.__class__.__name__}') from error
    return data if isinstance(data, dict) else {}


def load_pronunciation(base='.'):
    """Bestätigte Aussprache aus exports/hoerbuch/aussprache.yml, Schlüssel = Begriff in Kleinschreibung."""
    entries = {}
    for item in read_yaml(Path(base) / PRONUNCIATION_FILE).get('terms') or []:
        if not isinstance(item, dict):
            continue
        begriff = ' '.join(str(item.get('begriff') or '').split())
        sprech = ' '.join(str(item.get('sprech') or '').split())
        if begriff and sprech:
            entries[begriff.casefold()] = {'begriff': begriff, 'sprech': sprech,
                                           'von': str(item.get('von') or ''), 'am': str(item.get('am') or ''),
                                           'notiz': str(item.get('notiz') or '')}
    return entries


def save_pronunciation(base, entries):
    path = Path(base) / PRONUNCIATION_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [entries[key] for key in sorted(entries)]
    path.write_text(yaml.safe_dump({'version': 1, 'terms': rows}, allow_unicode=True, sort_keys=False),
                    encoding='utf-8')
    return path


def book_terms(base='.'):
    """Begriffe, deren Aussprache vor dem ersten Abschnitt feststehen muss: Begriffsliste (#75), Figuren, Orte."""
    base = Path(base)
    found = []
    for entry in read_yaml(base / 'translation' / 'terms.yml').get('terms') or []:
        if isinstance(entry, dict):
            kind = str(entry.get('kind') or 'term')
            if kind in TERM_KINDS:      # Anrede und „bleibt unübersetzt“ brauchen keine Sprechweise
                found.append((str(entry.get('source') or ''), TERM_KINDS[kind]))
    for figure in read_yaml(base / 'ghostwriter.yml').get('characters') or []:
        if isinstance(figure, dict):
            found.append((str(figure.get('name') or ''), 'Figur'))
    for place in read_yaml(base / 'story' / 'places.yml').get('places') or []:
        if isinstance(place, dict):
            found.append((str(place.get('name') or ''), 'Ort'))
            found += [(str(alias), 'Ort') for alias in place.get('aliases') or []]
    terms, seen = [], set()
    for begriff, quelle in found:
        begriff = ' '.join(begriff.split())
        if begriff and begriff.casefold() not in seen:
            seen.add(begriff.casefold())
            terms.append({'begriff': begriff, 'quelle': quelle})
    return terms


def _term_pattern(names):
    """Ein Muster für alle Begriffe, längster zuerst, nur ganze Wörter, Groß- und Kleinschreibung egal."""
    names = [name for name in names if name]
    if not names:
        return None
    ordered = sorted(names, key=len, reverse=True)
    return re.compile(r'(?<!\w)(?:' + '|'.join(re.escape(name) for name in ordered) + r')(?!\w)', re.IGNORECASE)


def apply_pronunciation(text, entries):
    """Bestätigte Aussprache einsetzen: ein Durchgang, längster Begriff zuerst, kein Ersetzen im Ersetzten."""
    pattern = _term_pattern([entry['begriff'] for entry in entries.values()])
    if pattern is None or not text:
        return text, []
    index = {entry['begriff'].casefold(): entry for entry in entries.values()}
    counts = {}

    def substitute(match):
        key = match.group(0).casefold()
        counts[key] = counts.get(key, 0) + 1
        return index[key]['sprech']

    replaced = pattern.sub(substitute, text)
    applied = [{'begriff': index[key]['begriff'], 'sprech': index[key]['sprech'], 'anzahl': counts[key]}
               for key in sorted(counts)]
    return replaced, applied


def open_terms(text, entries, candidates):
    """Begriffe des Buchs, die im Text vorkommen und noch keine bestätigte Aussprache haben."""
    missing = [item['begriff'] for item in candidates if item['begriff'].casefold() not in entries]
    pattern = _term_pattern(missing)
    if pattern is None or not text:
        return []
    seen = {}
    for match in pattern.finditer(text):
        seen.setdefault(match.group(0).casefold(), match.group(0))
    return sorted(seen.values(), key=str.casefold)


def chapter_text(chapter, wanted, terms):
    """Lesetext aller gewählten Abschnitte, mit Aussprache – Grundlage der Begriffsprüfung."""
    chapters = chapter_sections(chapter)
    return '\n\n'.join(section_text(path, terms)['text'] for _, path in select(Path(chapter), chapters, wanted))


def chapter_fingerprint(chapter, wanted, terms):
    """Stand des Kapitels: Prüfsumme über die Lesetexte aller Abschnitte, Zahl der Abschnitte."""
    chapters = chapter_sections(chapter)
    chosen = select(Path(chapter), chapters, wanted)
    shas = [section_text(path, terms)['sha256'] for _, path in chosen]
    return hashlib.sha256(''.join(shas).encode('utf-8')).hexdigest(), len(chosen)


# ---------------------------------------------------------------- Freigabe

def approval_path(chapter, base='.'):
    return Path(base) / APPROVAL_ROOT / Path(chapter).name / 'freigabe.yml'


def approval_state(chapter, base='.', fingerprint=''):
    """Freigabe eines Kapitels: offen (keine), freigegeben (Stand passt) oder veraltet (Text geändert)."""
    data = read_yaml(approval_path(chapter, base))
    if not data:
        return {'status': 'offen'}
    count = data.get('abschnitte')
    state = {'status': 'freigegeben', 'stand': str(data.get('stand') or ''),
             'von': str(data.get('von') or ''), 'am': str(data.get('am') or ''),
             'abschnitte': count if isinstance(count, int) else 0, 'notiz': str(data.get('notiz') or '')}
    if fingerprint and state['stand'] != fingerprint:
        state['status'] = 'veraltet'
    return state


# ---------------------------------------------------------------- WAV

def _chunk(kind, payload):
    pad = b'\x00' if len(payload) % 2 else b''
    return kind + struct.pack('<I', len(payload)) + payload + pad


def build_wav(params, frames, comment=''):
    channels, width, rate = params
    block = channels * width
    fmt = struct.pack('<HHIIHH', 1, channels, rate, rate * block, block, width * 8)
    body = b'WAVE' + _chunk(b'fmt ', fmt) + _chunk(b'data', frames)
    if comment:
        body += _chunk(b'LIST', b'INFO' + _chunk(b'ICMT', comment.encode('utf-8') + b'\x00'))
    return b'RIFF' + struct.pack('<I', len(body)) + body


def wav_parts(data):
    """Parameter, Rahmen und Kommentar aus WAV-Bytes lesen; der Kommentar trägt unsere Textprüfsumme."""
    with wave.open(io.BytesIO(data), 'rb') as handle:
        params = (handle.getnchannels(), handle.getsampwidth(), handle.getframerate())
        frames = handle.readframes(handle.getnframes())
    comment = ''
    offset = 12
    while data[:4] == b'RIFF' and offset + 8 <= len(data):
        kind = data[offset:offset + 4]
        size = struct.unpack('<I', data[offset + 4:offset + 8])[0]
        payload = data[offset + 8:offset + 8 + size]
        if kind == b'LIST' and payload[:4] == b'INFO':
            pos = 4
            while pos + 8 <= len(payload):
                name = payload[pos:pos + 4]
                length = struct.unpack('<I', payload[pos + 4:pos + 8])[0]
                if name == b'ICMT':
                    comment = payload[pos + 8:pos + 8 + length].split(b'\x00')[0].decode('utf-8', 'replace')
                pos += 8 + length + (length % 2)
        offset += 8 + size + (size % 2)
    return params, frames, comment


def text_tag(sha):
    return f'ghostwriter-hoerbuch text-sha256={sha}'


def comment_sha(comment):
    match = re.search(r'text-sha256=([0-9a-f]{64})', comment or '')
    return match.group(1) if match else ''


def read_audio_section(path, sha):
    """Vorhandene Abschnittsdatei wiederverwenden, wenn die Textprüfsumme im WAV passt."""
    try:
        params, frames, comment = wav_parts(Path(path).read_bytes())
    except (OSError, wave.Error, struct.error, EOFError):
        return None
    if not frames or comment_sha(comment) != sha:
        return None
    return {'params': params, 'frames': frames,
            'seconds': round(len(frames) / (params[0] * params[1] * params[2]), 2)}


def silence(params, seconds):
    channels, width, rate = params
    return b'\x00' * int(round(channels * width * rate * seconds))


# ---------------------------------------------------------------- Engine

def engine_request(engine, payload, timeout):
    request = urllib.request.Request(
        f'{engine.rstrip("/")}/predict',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def engine_ready(engine, timeout=10):
    try:
        with urllib.request.urlopen(f'{engine.rstrip("/")}/readyz', timeout=timeout) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def synthesize(engine, text, voice, timeout):
    payload = {'text': text, 'language': VOICES.get(voice, {}).get('language', 'german'),
               'tag': VOICES.get(voice, {}).get('style', 'audiobook'),
               'voice_path': f'samples/{voice}.mp3', 'format': 'wav', 'verbalizer': 'off'}
    try:
        result = engine_request(engine, payload, timeout)
    except urllib.error.HTTPError as error:
        raise HoerbuchError(f'Die Engine hat den Auftrag abgelehnt (HTTP {error.code})') from error
    except (urllib.error.URLError, OSError) as error:
        raise HoerbuchError(f'Die Engine ist nicht erreichbar oder hat zu lange gebraucht: {error}') from error
    except ValueError as error:
        raise HoerbuchError('Die Engine hat keine lesbare Antwort geschickt') from error
    try:
        audio = base64.b64decode(result['audio_b64'], validate=True)
    except (KeyError, TypeError, ValueError) as error:
        raise HoerbuchError('Die Antwort der Engine enthält kein Audio') from error
    try:
        params, frames, _ = wav_parts(audio)
    except (wave.Error, struct.error, EOFError) as error:
        raise HoerbuchError('Das gelieferte Audio ist kein lesbares WAV') from error
    if not frames:
        raise HoerbuchError('Die Engine hat leeres Audio geliefert')
    if params[1] != 2:
        raise HoerbuchError(f'Die Engine liefert {params[1] * 8}-Bit-Audio; erwartet wird 16-Bit-PCM '
                            '(sonst ließe sich das Audio nicht prüfbar zusammenfügen)')
    return params, frames


# ---------------------------------------------------------------- Ablauf

def prepare(chapter, out, wanted, terms=None, base='.'):
    chapters = chapter_sections(chapter)
    chosen = select(Path(chapter), chapters, wanted)
    entries = [{'number': number, **section_text(path, terms)} for number, path in chosen]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    text = '\n\n'.join(entry['text'] for entry in entries)
    (out / 'lesetext.txt').write_text(text + '\n', encoding='utf-8')
    readme = Path(chapter) / 'README.md'
    title = ''
    if readme.is_file():
        title = next((line[2:].strip() for line in readme.read_text(encoding='utf-8').splitlines()
                      if line.startswith('# ')), '')
    applied = {}
    for entry in entries:
        for item in entry['aussprache']:
            row = applied.setdefault(item['begriff'].casefold(),
                                     {'begriff': item['begriff'], 'sprech': item['sprech'], 'anzahl': 0})
            row['anzahl'] += item['anzahl']
    pronunciation = {'datei': PRONUNCIATION_FILE.as_posix(),
                     'angewandt': [applied[key] for key in sorted(applied)],
                     'offen': open_terms(text, terms or {}, book_terms(base))}
    return {'chapter': Path(chapter).as_posix(), 'folder': Path(chapter).name,
            'title': title or Path(chapter).name, 'entries': entries, 'chosen': chosen,
            'vollstaendig': len(chosen) == len(chapters), 'lesetext': text,
            'aussprache': pronunciation,
            'fingerprint': hashlib.sha256(''.join(entry['sha256'] for entry in entries).encode('utf-8')).hexdigest()}


def _write(out, name, rows, report):
    (Path(out) / name).write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (Path(out) / 'messwerte.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n',
                                              encoding='utf-8')


def run(args):
    started = time.monotonic()
    deadline = float(args.deadline_seconds)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    if not engine_ready(args.engine):
        raise HoerbuchError(f'Die Engine antwortet nicht unter {args.engine}/readyz; Server starten oder Adresse prüfen')
    data = prepare(args.chapter, out, args.section, load_pronunciation(args.buch), args.buch)
    if (args.vollstaendig == 'true') != data['vollstaendig']:
        print('::warning::--vollstaendig passt nicht zur Abschnittsliste; es gilt die Liste', flush=True)
    if data['aussprache']['offen']:
        print('::warning::Aussprache noch nicht bestätigt: ' + ', '.join(data['aussprache']['offen'])
              + f' – vor der Freigabe in {PRONUNCIATION_FILE.as_posix()} festlegen (aussprache --setzen)', flush=True)
    total, rows, frames, params = len(data['chosen']), [], {}, None
    report = {'status': 'läuft', 'model': args.model, 'voice': args.voice, 'engine': args.engine,
              'engine_ref': args.engine_ref, 'model_revision': MODEL['revision'],
              'decoder_revision': DECODER['revision'], 'deadline_seconds': deadline,
              'sections': rows, 'reused': 0, 'generated': 0, 'failed': 0,
              'aussprache': data['aussprache']}
    for entry in data['entries']:
        number, path, sha = entry['number'], entry['path'], entry['sha256']
        target = out / f'abschnitt-{number:02}.wav'
        row = {'section': f'{number:02}', 'number': number, 'title': entry['title'],
               'source': path.as_posix(), 'words': entry['words'], 'text_sha256': sha,
               'markers': entry['markers'], 'audio': target.name, 'reused': False}
        known = read_audio_section(target, sha) if target.exists() else None
        if known:
            frames[number], params = known['frames'], params or known['params']
            row.update({'seconds': known['seconds'], 'reused': True, 'generation_seconds': 0.0})
            report['reused'] += 1
            rows.append(row)
            _write(out, 'abschnitte.json', rows, report)
            print(f'Abschnitt {number}: wiederverwendet (Text unverändert)', flush=True)
            continue
        remaining = deadline - (time.monotonic() - started)
        if remaining < TIMEOUT_MIN_SECONDS:
            report.update(status='Laufzeitgrenze erreicht', failed=total - len(rows))
            _write(out, 'abschnitte.json', rows, report)
            raise HoerbuchError(f'Laufzeitgrenze von {int(deadline)} Sekunden erreicht; {total - len(rows)} Abschnitte '
                                'fehlen. Denselben Aufruf wiederholen, fertige Abschnitte werden wiederverwendet.')
        begin = time.monotonic()
        try:
            current, audio = synthesize(args.engine, entry['text'], args.voice,
                                        max(remaining, TIMEOUT_MIN_SECONDS))
        except HoerbuchError:
            report['failed'] += 1
            _write(out, 'abschnitte.json', rows, report)
            raise
        elapsed = round(time.monotonic() - begin, 2)
        if params is not None and current != params:
            raise HoerbuchError(f'Abschnitt {number}: Audioformat weicht von den vorigen Abschnitten ab')
        params = current
        seconds = round(len(audio) / (current[0] * current[1] * current[2]), 2)
        target.write_bytes(build_wav(current, audio, text_tag(sha)))
        frames[number] = audio
        row.update({'seconds': seconds, 'generation_seconds': elapsed,
                    'real_time_factor': round(elapsed / seconds, 3) if seconds else None})
        report['generated'] += 1
        rows.append(row)
        _write(out, 'abschnitte.json', rows, report)
        print(f'Abschnitt {number}: {entry["words"]} Wörter, {seconds} s Audio in {elapsed} s', flush=True)

    report.update(words=sum(row['words'] for row in rows), audio_seconds=round(sum(row['seconds'] for row in rows), 2),
                  status='vollständig')
    chapter_audio = assemble(out, params, frames, rows, data['vollstaendig'])
    report['chapter_audio'] = chapter_audio
    _write(out, 'abschnitte.json', rows, report)
    freigabe = approval_state(args.chapter, args.buch, data['fingerprint'])
    if freigabe['status'] != 'freigegeben':
        print(f'::warning::Kapitel ist nicht freigegeben ({freigabe["status"]}); Freigabe nach der Hörkontrolle '
              'mit `freigabe --setzen --von <Name>`', flush=True)
    write_metadata(out, data, args, rows, chapter_audio, freigabe)
    return data, rows, chapter_audio


def assemble(output, params, frames, rows, vollstaendig):
    """Kapiteldateien nur, wenn wirklich alle Abschnitte des Kapitels vorliegen."""
    out = Path(output)
    numbers = sorted(frames)
    complete = vollstaendig and params is not None and numbers == list(range(1, len(rows) + 1)) and len(rows) == len(numbers)
    if not complete:
        return {}
    combined = silence(params, PAUSE_SECONDS)
    for number in numbers:
        combined += frames[number] + silence(params, PAUSE_SECONDS)
    sha = hashlib.sha256(''.join(row['text_sha256'] for row in rows).encode('utf-8')).hexdigest()
    chapter_wav = out / 'kapitel.wav'
    chapter_wav.write_bytes(build_wav(params, combined, text_tag(sha)))
    result = {'kapitel_wav': chapter_wav.name,
              'seconds': round(len(combined) / (params[0] * params[1] * params[2]), 2)}
    mp3 = make_mp3(chapter_wav, out / 'kapitel.mp3')
    if mp3:
        result['kapitel_mp3'] = mp3.name
    else:
        result['hinweis'] = 'kapitel.mp3 nicht erzeugt: ffmpeg fehlt oder ist gescheitert'
    return result


def make_mp3(source, target):
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        return None
    done = subprocess.run([ffmpeg, '-y', '-loglevel', 'error', '-i', str(source),
                           '-codec:a', 'libmp3lame', '-b:a', '128k', str(target)],
                          capture_output=True, text=True)
    return target if done.returncode == 0 and target.is_file() else None


def write_metadata(out, data, args, rows, chapter_audio, freigabe=None):
    voice = VOICES.get(args.voice, {})
    payload = {
        'chapter': data['chapter'],
        'folder': data['folder'],
        'title': data['title'],
        'tag': args.tag,
        'stand': data['fingerprint'],
        'model': args.model,
        'model_revision': MODEL['revision'],
        'decoder': {'name': DECODER['name'], 'repo': DECODER['repo'], 'revision': DECODER['revision']},
        'voice': args.voice,
        'voice_license': voice.get('license'),
        'engine': {'repo': 'craitech/tontaube', 'ref': args.engine_ref},
        'sections': [{'number': row['number'], 'title': row['title'], 'source': row['source'],
                      'words': row['words'], 'text_sha256': row['text_sha256'],
                      'audio': row['audio'], 'seconds': row['seconds'], 'reused': row['reused']}
                     for row in rows],
        'vollstaendig': bool(data['vollstaendig'] and len(rows) == len(data['chosen'])),
        'audio': chapter_audio,
        'aussprache': data['aussprache'],
        'freigabe': freigabe or {'status': 'offen'},
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'run': args.run_url or '',
        'license': {
            'model': MODEL['license'],
            'url': LICENSE_URL,
            'attribution': ATTRIBUTION,
            'commercial_free_below_eur': COMMERCIAL_FREE_EUR,
            'audio_note': 'Rechte am Manuskript und an Sprechertexten bleiben beim Autor; Audio nicht als '
                          'Trainingsmaterial für Sprachmodelle weitergeben; als KI-Stimme kennzeichnen.',
        },
    }
    (Path(out) / 'hoerbuch.yml').write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
                                            encoding='utf-8')


# ---------------------------------------------------------------- Befehle

def cmd_prepare(args):
    data = prepare(args.chapter, args.output, args.section, load_pronunciation(args.buch), args.buch)
    print(f'{len(data["entries"])} Abschnitte, {sum(entry["words"] for entry in data["entries"])} Wörter, '
          f'{sum(entry["markers"] for entry in data["entries"])} Marker entfernt, '
          f'vollständig={str(data["vollstaendig"]).lower()}')
    applied = data['aussprache']['angewandt']
    print(f'Aussprache: {len(applied)} Begriffe eingesetzt, {len(data["aussprache"]["offen"])} offen')
    if data['aussprache']['offen']:
        print('  offen: ' + ', '.join(data['aussprache']['offen']))
    return 0


def cmd_check(args):
    chosen = select(Path(args.chapter), chapter_sections(args.chapter), args.section)
    problems = 0
    for _, path in chosen:
        result = compare(path)
        print(f'{Path(path).name}: {result["words"]} Wörter, {result["markers"]} Marker, '
              f'{"gleich" if result["gleich"] else "ABWEICHUNG"}')
        if result['erste_abweichung']:
            first = result['erste_abweichung']
            print(f'  erste Abweichung an Wort {first["stelle"]}: Manuskript {first["manuskript"]!r}, '
                  f'Lesetext {first["lesetext"]!r}')
        if result['leer']:
            print('  Abschnitt hat keinen lesbaren Text')
        problems += 1 if (result['leer'] or not result['gleich']) else 0
    return 0 if problems == 0 else 1


def cmd_run(args):
    data, rows, chapter_audio = run(args)
    print(f'Fertig: {len(rows)} Abschnitte, {sum(row["words"] for row in rows)} Wörter, '
          f'vollständig={str(bool(data["vollstaendig"])).lower()}, '
          f'Kapiteldateien={chapter_audio.get("kapitel_wav") or "keine"}')
    return 0


def cmd_assemble(args):
    out = Path(args.output)
    rows, params, frames = [], None, {}
    for path in sorted(out.glob('abschnitt-*.wav')):
        parsed = wav_parts(path.read_bytes())
        params = params or parsed[0]
        number = int(re.search(r'(\d+)', path.name).group(1))
        frames[number] = parsed[1]
        rows.append({'number': number, 'text_sha256': comment_sha(parsed[2])})
    if not rows:
        raise HoerbuchError(f'Keine Abschnittsdateien in {out}')
    result = assemble(out, params, frames, sorted(rows, key=lambda row: row['number']), True)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result else 1


def cmd_aussprache(args):
    """Begriffe sammeln, bestätigen, entfernen und die offenen eines Kapitels melden."""
    base = args.buch
    entries = load_pronunciation(base)
    if args.setzen:
        begriff = ' '.join(args.setzen.split())
        sprech = ' '.join((args.sprech or '').split())
        if not begriff or not sprech:
            raise UsageError('aussprache --setzen "<Begriff>" braucht --sprech "<Sprechweise>"')
        entries[begriff.casefold()] = {'begriff': begriff, 'sprech': sprech, 'von': args.von,
                                       'am': time.strftime('%Y-%m-%d', time.gmtime()), 'notiz': args.notiz}
        path = save_pronunciation(base, entries)
        print(f'✓ {begriff} → {sprech} ({path.as_posix()})')
        return 0
    if args.entfernen:
        begriff = ' '.join(args.entfernen.split())
        if begriff.casefold() not in entries:
            raise UsageError(f'Keine bestätigte Aussprache für „{begriff}“')
        del entries[begriff.casefold()]
        save_pronunciation(base, entries)
        print(f'✓ Aussprache für „{begriff}“ entfernt')
        return 0
    candidates = book_terms(base)
    offen = []
    if args.chapter:
        text = chapter_text(args.chapter, args.section, entries)
        offen = open_terms(text, entries, candidates)
    rows = [{'begriff': item['begriff'], 'quelle': item['quelle'],
             'sprech': entries.get(item['begriff'].casefold(), {}).get('sprech', ''),
             'von': entries.get(item['begriff'].casefold(), {}).get('von', ''),
             'am': entries.get(item['begriff'].casefold(), {}).get('am', '')}
            for item in candidates]
    known = {item['begriff'].casefold() for item in candidates}
    rows += [{'begriff': entry['begriff'], 'quelle': 'zusätzlich', 'sprech': entry['sprech'],
              'von': entry['von'], 'am': entry['am']}
             for key, entry in sorted(entries.items()) if key not in known]
    if args.json:
        print(json.dumps({'datei': PRONUNCIATION_FILE.as_posix(), 'terms': rows, 'offen': offen},
                         ensure_ascii=False, indent=2))
    else:
        print(f'Aussprache ({PRONUNCIATION_FILE.as_posix()}): {len(entries)} bestätigt, '
              f'{len(rows) - len(entries)} ohne Sprechweise')
        for row in rows:
            mark = f'→ {row["sprech"]}' if row['sprech'] else '→ noch offen'
            print(f'- {row["begriff"]} {mark} ({row["quelle"]})')
        if args.chapter:
            print(f'Kapitel {Path(args.chapter).name}: {len(offen)} Begriffe ohne bestätigte Aussprache')
            for begriff in offen:
                print(f'  offen: {begriff}')
    return 1 if (args.offen and offen) else 0


def cmd_freigabe(args):
    """Freigabe eines Kapitels setzen, zurücknehmen oder prüfen."""
    base, chapter = args.buch, args.chapter
    terms = load_pronunciation(base)
    fingerprint, count = chapter_fingerprint(chapter, (), terms)
    if args.zuruecknehmen:
        path = approval_path(chapter, base)
        if not path.is_file():
            print('Keine Freigabe vorhanden; nichts zu tun.')
            return 0
        path.unlink()
        print(f'✓ Freigabe für {Path(chapter).name} zurückgenommen')
        return 0
    if args.setzen:
        if not args.von.strip():
            raise UsageError('freigabe --setzen braucht --von "<Name>" (wer freigegeben hat)')
        offen = open_terms(chapter_text(chapter, (), terms), terms, book_terms(base))
        if offen:
            raise HoerbuchError('Aussprache zuerst bestätigen (vorab): ' + ', '.join(offen)
                                + ' – `aussprache --setzen "<Begriff>" --sprech "<Sprechweise>"`')
        meta = read_yaml(Path(base) / APPROVAL_ROOT / Path(chapter).name / 'hoerbuch.yml')
        if not meta:
            raise HoerbuchError(f'{Path(chapter).name} ist nicht vertont: '
                                f'{(APPROVAL_ROOT / Path(chapter).name / "hoerbuch.yml").as_posix()} fehlt')
        if not meta.get('vollstaendig'):
            raise HoerbuchError(f'{Path(chapter).name} ist nur teilweise vertont (vollstaendig: false); '
                                'erst das ganze Kapitel erzeugen')
        if str(meta.get('stand') or '') != fingerprint:
            raise HoerbuchError(f'Der Lesetext von {Path(chapter).name} hat sich seit der Vertonung geändert '
                                '(Stand passt nicht); erst neu vertonen, dann freigeben')
        path = approval_path(chapter, base)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump({'chapter': Path(chapter).as_posix(), 'folder': Path(chapter).name,
                                        'stand': fingerprint, 'abschnitte': count,
                                        'von': args.von.strip(),
                                        'am': time.strftime('%Y-%m-%d', time.gmtime()),
                                        'notiz': args.notiz}, allow_unicode=True, sort_keys=False),
                        encoding='utf-8')
        print(f'✓ {Path(chapter).name} freigegeben ({count} Abschnitte, Stand {fingerprint[:8]}, von {args.von.strip()})')
        return 0
    state = approval_state(chapter, base, fingerprint)
    if args.json:
        print(json.dumps({'chapter': Path(chapter).as_posix(), 'stand': fingerprint, **state},
                         ensure_ascii=False, indent=2))
    elif state['status'] == 'freigegeben':
        print(f'✓ {Path(chapter).name}: freigegeben von {state["von"]} am {state["am"]} '
              f'({state["abschnitte"]} Abschnitte, Stand {state["stand"][:8]})')
    elif state['status'] == 'veraltet':
        print(f'✗ {Path(chapter).name}: Freigabe veraltet – der Lesetext hat sich geändert '
              f'(freigegeben {state["stand"][:8]}, jetzt {fingerprint[:8]}). Neu anhören und neu freigeben.')
    else:
        print(f'✗ {Path(chapter).name}: nicht freigegeben')
    return 0 if state['status'] == 'freigegeben' else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)

    def common(target):
        target.add_argument('--chapter', required=True, help='Kapitelordner (chapters/<kapitel>)')
        target.add_argument('--section', action='append', default=[],
                            help='Abschnittsdatei; mehrfach möglich, leer = alle Abschnitte')
        target.add_argument('--buch', default='.', help='Wurzel des Buchs (Vorgabe: der aktuelle Ordner)')

    prepare_parser = sub.add_parser('prepare', help='nur den Lesetext schreiben, ohne Engine')
    common(prepare_parser)
    prepare_parser.add_argument('--output', required=True)
    prepare_parser.set_defaults(func=cmd_prepare)

    check_parser = sub.add_parser('check', help='Wortvergleich gegen das Manuskript')
    common(check_parser)
    check_parser.set_defaults(func=cmd_check)

    run_parser = sub.add_parser('run', help='Lesetext, Vertonung, Kapiteldateien und Metadaten')
    common(run_parser)
    run_parser.add_argument('--output', required=True)
    run_parser.add_argument('--engine', required=True, help='Adresse der Engine, z. B. http://127.0.0.1:8080')
    run_parser.add_argument('--deadline-seconds', required=True, type=int,
                            help='Obergrenze für die Vertonung; danach bleibt das Teilergebnis liegen')
    run_parser.add_argument('--model', default=MODEL['name'])
    run_parser.add_argument('--voice', default=DEFAULT_VOICE, choices=sorted(VOICES))
    run_parser.add_argument('--engine-ref', default='', help='Commit der Engine (kommt in die Metadaten)')
    run_parser.add_argument('--tag', default='', help='Veröffentlichung im Buch-Repository')
    run_parser.add_argument('--run-url', default='', help='Adresse des Laufs')
    run_parser.add_argument('--vollstaendig', default='false', choices=['true', 'false'],
                            help='ob alle Abschnitte des Kapitels gewählt sind')
    run_parser.set_defaults(func=cmd_run)

    assemble_parser = sub.add_parser('assemble', help='kapitel.wav und kapitel.mp3 aus vorhandenen Abschnitten')
    assemble_parser.add_argument('--output', required=True)
    assemble_parser.set_defaults(func=cmd_assemble)

    pronunciation_parser = sub.add_parser('aussprache', help='Aussprache von Namen, Orten und Begriffen festlegen und prüfen')
    pronunciation_parser.add_argument('--buch', default='.', help='Wurzel des Buchs (Vorgabe: der aktuelle Ordner)')
    pronunciation_parser.add_argument('--chapter', help='Kapitelordner; dann zählen nur Begriffe dieses Kapitels')
    pronunciation_parser.add_argument('--section', action='append', default=[],
                                      help='Abschnittsdatei; mehrfach möglich, leer = alle Abschnitte')
    pronunciation_parser.add_argument('--offen', action='store_true',
                                      help='Rückgabe 1, wenn im Kapitel Begriffe ohne bestätigte Aussprache stehen')
    pronunciation_parser.add_argument('--setzen', metavar='BEGRIFF', help='Begriff, dessen Aussprache gilt')
    pronunciation_parser.add_argument('--sprech', metavar='TEXT', help='Sprechweise, z. B. „Moi-ra“')
    pronunciation_parser.add_argument('--entfernen', metavar='BEGRIFF', help='bestätigte Aussprache wieder entfernen')
    pronunciation_parser.add_argument('--von', default='', help='wer die Aussprache bestätigt hat')
    pronunciation_parser.add_argument('--notiz', default='')
    pronunciation_parser.add_argument('--json', action='store_true')
    pronunciation_parser.set_defaults(func=cmd_aussprache)

    approval_parser = sub.add_parser('freigabe', help='Freigabe eines Kapitels setzen, zurücknehmen oder prüfen')
    approval_parser.add_argument('--chapter', required=True, help='Kapitelordner (chapters/<kapitel>)')
    approval_parser.add_argument('--buch', default='.', help='Wurzel des Buchs (Vorgabe: der aktuelle Ordner)')
    approval_parser.add_argument('--setzen', action='store_true', help='Freigabe erteilen (nach der Hörkontrolle)')
    approval_parser.add_argument('--zuruecknehmen', action='store_true', help='Freigabe entziehen')
    approval_parser.add_argument('--von', default='', help='wer freigibt')
    approval_parser.add_argument('--notiz', default='')
    approval_parser.add_argument('--json', action='store_true')
    approval_parser.set_defaults(func=cmd_freigabe)

    args = parser.parse_args(argv)
    if args.command == 'run' and args.model != MODEL['name']:
        print(f'::warning::Modell {args.model} weicht von der geprüften Fassung {MODEL["name"]} ab')
    try:
        return args.func(args)
    except UsageError as error:
        print(f'Fehler im Aufruf: {error}', file=sys.stderr)
        return 2
    except HoerbuchError as error:
        print(f'Fehler: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
