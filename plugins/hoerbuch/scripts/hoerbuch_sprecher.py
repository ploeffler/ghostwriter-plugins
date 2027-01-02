#!/usr/bin/env python3
"""Stimmen je Figur, Dialoge und weitere Sprachdienste für das Plugin Hörbuch (GhostWriter#653, Q615).

Die lokale Engine bleibt die Vorgabe: Sie läuft ohne Schlüssel und ohne Kosten je Aufruf. Der Dienst
`elevenlabs` läuft über den Schlüssel des Nutzers (`ELEVENLABS_API_KEY`) und rechnet je Zeichen ab.
Er startet nur nach ausdrücklicher Bestätigung eines vorher gezeigten Plans (Kosten nach
GhostWriter#66). Einen Preis erfindet das Plugin nicht: Es rechnet nur mit dem Preis, der im Buch
unter `exports/hoerbuch/preise.yml` steht, samt Quelle und Prüfdatum.

Der Schlüssel steht ausschließlich im Kopf der Anfrage. Er kommt aus der Umgebung, wird nie
geschrieben, nie ausgegeben und in Meldungen ersetzt.

Schnittstelle (offizielle Dokumentation, geprüft am 02.01.2027):
  POST https://api.elevenlabs.io/v1/text-to-speech/<voice_id>?output_format=pcm_24000
  Kopfzeilen: `xi-api-key: <Schlüssel>`, `Content-Type: application/json`
  Körper: {"text": "<Text>", "model_id": "<Modell>"}
  Antwort: rohes PCM, vorzeichenbehaftet, 16 Bit, Little Endian, mono, 24 kHz
  Stimmen: GET https://api.elevenlabs.io/v1/voices  (nur zum Anzeigen; die Zuordnung steht im Buch)
  `language_code` wird nicht mitgeschickt: Die Dokumentation schließt es für `eleven_multilingual_v2` aus.

Zuordnung im Buch (`exports/hoerbuch/stimmen.yml`):
  version: 1
  dialoge: true                 # wörtliche Rede mit Stimme je Figur (Vorgabe false)
  erzaehler: {lokal: Juri, elevenlabs: <voice_id>}
  figuren: [{figur: Moira, lokal: Mina, elevenlabs: <voice_id>, von: Peter, am: 2027-01-02}]
"""
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

STIMMEN_FILE = Path('exports') / 'hoerbuch' / 'stimmen.yml'
PREISE_FILE = Path('exports') / 'hoerbuch' / 'preise.yml'
ERZAEHLER = 'Erzähler'
DIENSTE = ('lokal', 'elevenlabs')
SCHLUESSEL = {'elevenlabs': 'ELEVENLABS_API_KEY'}
ELEVENLABS_BASE = 'https://api.elevenlabs.io'
ELEVENLABS_QUELLE = 'https://elevenlabs.io/docs/api-reference/text-to-speech/convert'
ELEVENLABS_STIMMEN_QUELLE = 'https://elevenlabs.io/docs/api-reference/voices/search'
ELEVENLABS_FORMAT = 'pcm_24000'
ELEVENLABS_RATE = 24000
ELEVENLABS_MODELL = 'eleven_multilingual_v2'
ELEVENLABS_MODELLE = ('eleven_multilingual_v2', 'eleven_turbo_v2_5', 'eleven_flash_v2_5')
#: Ein Stück wörtlicher Rede wird nur zugeordnet, wenn eine Sprechweise des Sagens in der Nähe steht.
SPRECHVERBEN = (
    'sagte', 'sagt', 'sagen', 'fragte', 'fragt', 'fragen', 'rief', 'ruft', 'flüsterte', 'flüstert',
    'murmelte', 'murrt', 'antwortete', 'antwortet', 'erwiderte', 'erwidert', 'entgegnete', 'meinte',
    'meint', 'erklärte', 'erklärt', 'wiederholte', 'wiederholt', 'brummte', 'lachte', 'seufzte',
    'schrie', 'stöhnte', 'zischte', 'knurrte', 'hauchte', 'sagte', 'said', 'asked', 'replied',
    'whispered', 'shouted', 'answered', 'murmured', 'added',
)
QUOTE_OPEN = {'„': '“', '»': '«', '"': '"'}
QUOTE_MARKS = re.compile(r'[„»"]')
VERB_PATTERN = re.compile(r'\b(?:' + '|'.join(sorted(set(SPRECHVERBEN), key=len, reverse=True)) + r')\w*\b',
                          re.IGNORECASE)
VOICE_ID = re.compile(r'^[A-Za-z0-9_-]{6,64}$')
UNAMBIGUOUS_RADIUS = 60


class SprecherError(Exception):
    """Meldung aus diesem Bereich; der Aufrufer gibt sie als Fehler aus (Rückgabe 1)."""


# ---------------------------------------------------------------- Zuordnung im Buch

def read_yaml(path):
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
    except yaml.YAMLError as error:
        raise SprecherError(f'{path.name} ist kein gültiges YAML: {error.__class__.__name__}') from error
    return data if isinstance(data, dict) else {}


def _entry(item):
    entry = {'figur': ' '.join(str(item.get('figur') or item.get('name') or '').split())}
    for dienst in DIENSTE:
        entry[dienst] = str(item.get(dienst) or '').strip()
    entry['von'] = str(item.get('von') or '')
    entry['am'] = str(item.get('am') or '')
    entry['notiz'] = str(item.get('notiz') or '')
    return entry


def load_cast(base='.'):
    """Zuordnung aus dem Buch; fehlt die Datei, gibt es keine Zuordnung und keine Dialoge."""
    data = read_yaml(Path(base) / STIMMEN_FILE)
    erzaehler = data.get('erzaehler') if isinstance(data.get('erzaehler'), dict) else {}
    cast = {'datei': STIMMEN_FILE.as_posix(), 'dialoge': bool(data.get('dialoge')),
            'erzaehler': {dienst: str(erzaehler.get(dienst) or '').strip() for dienst in DIENSTE},
            'figuren': {}}
    for item in data.get('figuren') or []:
        if isinstance(item, dict):
            entry = _entry(item)
            if entry['figur']:
                cast['figuren'][entry['figur'].casefold()] = entry
    return cast


def save_cast(base, cast):
    path = Path(base) / STIMMEN_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [cast['figuren'][key] for key in sorted(cast['figuren'])]
    path.write_text(yaml.safe_dump({'version': 1, 'dialoge': bool(cast['dialoge']),
                                    'erzaehler': cast['erzaehler'], 'figuren': rows},
                                   allow_unicode=True, sort_keys=False), encoding='utf-8')
    return path


def set_voice(cast, figur, stimme, dienst, von='', notiz='', am=''):
    """Stimme einer Figur (oder des Erzählers) setzen; nichts wird geraten, der Name kommt aus dem Buch."""
    name = ' '.join(str(figur or '').split())
    if not name or not str(stimme or '').strip():
        raise SprecherError('stimmen --setzen braucht --figur "<Name>" und --stimme "<Stimme>"')
    if dienst not in DIENSTE:
        raise SprecherError(f'Unbekannter Dienst „{dienst}“; möglich: {", ".join(DIENSTE)}')
    stimme = str(stimme).strip()
    if name.casefold() == ERZAEHLER.casefold():
        cast['erzaehler'][dienst] = stimme
        return cast
    entry = cast['figuren'].setdefault(name.casefold(), {'figur': name, 'lokal': '', 'elevenlabs': '',
                                                         'von': '', 'am': '', 'notiz': ''})
    entry['figur'], entry[dienst] = name, stimme
    entry['von'], entry['notiz'], entry['am'] = von, notiz, am
    return cast


def remove_voice(cast, figur, dienst):
    name = ' '.join(str(figur or '').split())
    if dienst not in DIENSTE:
        raise SprecherError(f'Unbekannter Dienst „{dienst}“; möglich: {", ".join(DIENSTE)}')
    if name.casefold() == ERZAEHLER.casefold():
        if not cast['erzaehler'].get(dienst):
            raise SprecherError(f'Für den Erzähler ist beim Dienst {dienst} keine Stimme eingetragen')
        cast['erzaehler'][dienst] = ''
        return cast
    entry = cast['figuren'].get(name.casefold())
    if entry is None or not entry.get(dienst):
        raise SprecherError(f'Keine Stimme für „{name}“ beim Dienst {dienst}')
    entry[dienst] = ''
    if not any(entry[dienst] for dienst in DIENSTE):
        del cast['figuren'][name.casefold()]
    return cast


def stimme_fuer(cast, dienst, sprecher, erzaehler_stimme=''):
    """Stimme eines Sprechers für einen Dienst; ohne Eintrag spricht der Erzähler, und das wird gemeldet."""
    if not sprecher or sprecher.casefold() == ERZAEHLER.casefold():
        return erzaehler_stimme or cast['erzaehler'].get(dienst, ''), ''
    entry = cast['figuren'].get(sprecher.casefold()) or {}
    stimme = entry.get(dienst) or ''
    if stimme:
        return stimme, ''
    return erzaehler_stimme or cast['erzaehler'].get(dienst, ''), f'{entry.get("figur") or sprecher}: keine Stimme'


# ---------------------------------------------------------------- Dialoge

def _quotes(text):
    """Wörtliche Rede finden: (Anfang, Ende, Inhalt). Ohne Gegenstück kommt (Anfang, None, None)."""
    position = 0
    while True:
        match = QUOTE_MARKS.search(text, position)
        if match is None:
            return
        close = QUOTE_OPEN[match.group(0)]
        end = text.find(close, match.end())
        if end == -1:
            yield match.start(), None, None
            return
        yield match.start(), end + len(close), text[match.end():end]
        position = end + len(close)


def _paragraph(text, start, end):
    begin = text.rfind('\n\n', 0, start) + 2
    close = text.find('\n\n', end)
    return begin, len(text) if close == -1 else close


def _window(text, start, end):
    """Text um die wörtliche Rede herum, ohne sie selbst: Grundlage der Zuschreibung."""
    begin, close = _paragraph(text, start, end)
    return text[begin:start] + ' ' + text[end:close]


def _speaker(text, start, end, figures):
    """Figur, die der Text in der Nähe einer Sprechweise ausdrücklich nennt. Leer heißt: unklar."""
    window = _window(text, start, end)
    found = set()
    for match in VERB_PATTERN.finditer(window):
        near = window[max(0, match.start() - UNAMBIGUOUS_RADIUS):match.end() + UNAMBIGUOUS_RADIUS]
        for key, entry in figures.items():
            if re.search(r'(?<!\w)' + re.escape(entry['figur']) + r'(?!\w)', near, re.IGNORECASE):
                found.add(entry['figur'])
    if len(found) == 1:
        return found.pop(), ''
    return '', ('mehrere Sprecher genannt' if found else 'keine Sprechweise des Sagens mit einer Figur')


def split_dialogue(text, figures):
    """Text in Sprechstücke teilen: Erzähler und wörtliche Rede.

    Zugeordnet wird nur, was der Text ausdrücklich zuschreibt (Figur in der Nähe einer Sprechweise
    des Sagens). Alles andere spricht der Erzähler und wird als unklar gemeldet – nichts geraten.
    """
    parts, unclear, position = [], [], 0
    for start, end, inner in _quotes(text):
        if end is None:
            parts.append({'sprecher': ERZAEHLER, 'text': text[position:], 'unklar': True})
            unclear.append({'absatz': text.count('\n\n', 0, start) + 1, 'stelle': 0,
                            'grund': 'Anführungszeichen ohne Gegenstück', 'text': ''})
            position = len(text)
            break
        if start > position:
            parts.append({'sprecher': ERZAEHLER, 'text': text[position:start], 'unklar': False})
        speaker, reason = _speaker(text, start, end, figures)
        if speaker:
            parts.append({'sprecher': speaker, 'text': inner, 'unklar': False})
        else:
            parts.append({'sprecher': ERZAEHLER, 'text': inner, 'unklar': True})
            unclear.append({'absatz': text.count('\n\n', 0, start) + 1,
                            'stelle': start - text.rfind('\n\n', 0, start) - 2,
                            'grund': reason, 'text': ' '.join(inner.split())[:60]})
        position = end
    if position < len(text):
        parts.append({'sprecher': ERZAEHLER, 'text': text[position:], 'unklar': False})
    return [part for part in parts if part['text'].strip()], unclear


def plan_sha(parts):
    """Prüfsumme über Sprecher und Text: Ändert sich eine Stimme, ist der Abschnitt neu."""
    rows = [[part.get('sprecher') or ERZAEHLER, part.get('stimme') or '', part['text']] for part in parts]
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode('utf-8')).hexdigest()


def plan_marke(bestandteile):
    """Kurze Marke des geprüften Plans; sie ist die ausdrückliche Bestätigung, die der Lauf verlangt."""
    return hashlib.sha256(json.dumps(bestandteile, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()[:16]


# ---------------------------------------------------------------- Kosten (GhostWriter#66)

def load_price(base, dienst, modell=''):
    """Preis je 1000 Zeichen aus dem Buch, mit Quelle und Prüfdatum; ohne Eintrag gibt es keinen Preis."""
    data = read_yaml(Path(base) / PREISE_FILE)
    for item in data.get('preise') or []:
        if not isinstance(item, dict) or str(item.get('dienst') or '') != dienst:
            continue
        if modell and str(item.get('modell') or '') not in ('', modell):
            continue
        try:
            price = float(item.get('preis_je_1000_zeichen'))
        except (TypeError, ValueError):
            continue
        return {'dienst': dienst, 'modell': str(item.get('modell') or ''), 'preis_je_1000_zeichen': price,
                'waehrung': str(item.get('waehrung') or ''), 'quelle': str(item.get('quelle') or ''),
                'geprueft_am': str(item.get('geprueft_am') or '')}
    return None


def cost_estimate(characters, price):
    """Geschätzte Kosten aus dem hinterlegten Preis; ohne Preis keine Zahl (kein erfundener Preis)."""
    if not price or not characters:
        return None
    return round(characters / 1000 * price['preis_je_1000_zeichen'], 2)


# ---------------------------------------------------------------- Dienste

def key_from_env(environ, dienst):
    """Schlüssel aus der Umgebung; fehlt er, gibt es dazu eine klare Meldung ohne jeden Wert."""
    name = SCHLUESSEL.get(dienst)
    if not name:
        return ''
    value = (environ or {}).get(name, '')
    if not str(value).strip():
        raise SprecherError(f'Der Schlüssel {name} fehlt. Der Dienst {dienst} läuft nur mit dem eigenen '
                            f'Schlüssel des Eigentümers (Secret {name} eintragen); die lokale Engine '
                            'bleibt die Vorgabe (--dienst lokal).')
    return str(value).strip()


def redact(text, secret):
    """Meldung ohne Schlüssel: Der Wert darf nie in einer Ausgabe oder einem Protokoll stehen."""
    if secret and text:
        return str(text).replace(secret, '***')
    return str(text)


def list_voices(key, base=None, timeout=20):
    """Stimmen des Kontos (GET /v1/voices) für die Auswahl; der Aufruf kostet nichts und erzeugt nichts."""
    if not key:
        raise SprecherError(f'Der Schlüssel {SCHLUESSEL["elevenlabs"]} fehlt')
    request = urllib.request.Request(f'{(base or ELEVENLABS_BASE).rstrip("/")}/v1/voices',
                                     headers={'Accept': 'application/json', 'xi-api-key': key})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        raise SprecherError(f'ElevenLabs hat die Stimmenliste abgelehnt (HTTP {error.code})') from None
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise SprecherError(f'Die Stimmenliste ließ sich nicht holen ({error})') from None
    rows = []
    for item in data.get('voices') or []:
        if isinstance(item, dict) and item.get('voice_id'):
            rows.append({'name': str(item.get('name') or ''), 'voice_id': str(item['voice_id']),
                         'category': str(item.get('category') or '')})
    return rows


def synthesize(text, voice, key, model=ELEVENLABS_MODELL, timeout=600, base=None):
    """Vertonung über ElevenLabs; Rückgabe (Kanäle, Bytes je Wert, Rate, Rahmen) wie beim lokalen Dienst."""
    if not key:
        raise SprecherError(f'Der Schlüssel {SCHLUESSEL["elevenlabs"]} fehlt')
    if not VOICE_ID.match(str(voice or '')):
        raise SprecherError(f'Für ElevenLabs fehlt eine gültige Stimmen-ID („{voice}“). Sie steht in '
                            f'{STIMMEN_FILE.as_posix()} oder kommt mit --voice; Quelle: {ELEVENLABS_STIMMEN_QUELLE}')
    url = (f'{(base or ELEVENLABS_BASE).rstrip("/")}/v1/text-to-speech/'
           f'{urllib.parse.quote(str(voice), safe="")}?output_format={ELEVENLABS_FORMAT}')
    request = urllib.request.Request(
        url, data=json.dumps({'text': text, 'model_id': model}).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'Accept': 'audio/pcm', 'xi-api-key': key})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            audio = response.read()
    except urllib.error.HTTPError as error:
        raise SprecherError(f'ElevenLabs hat den Auftrag abgelehnt (HTTP {error.code}); Schlüssel, '
                            f'Stimmen-ID und Guthaben prüfen ({ELEVENLABS_QUELLE})') from None
    except (urllib.error.URLError, OSError) as error:
        raise SprecherError(f'ElevenLabs ist nicht erreichbar oder hat zu lange gebraucht '
                            f'({error.__class__.__name__})') from None
    if not audio:
        raise SprecherError('ElevenLabs hat leeres Audio geliefert')
    if len(audio) % 2:
        audio = audio[:-1]
    return (1, 2, ELEVENLABS_RATE), audio
