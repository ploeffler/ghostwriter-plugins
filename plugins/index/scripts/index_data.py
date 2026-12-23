#!/usr/bin/env python3
"""Lesehilfen für das Plugin index (Q528, #1825/#30).

Liest nur: `ghostwriter.yml` (plugins.index), `plugins/index/eintraege/<verzeichnis>.yml`, die Abschnitts- und
Vor-/Nachspanndateien des Buchs. Keine Schreib- oder Netzzugriffe. Das Buch kommt aus `GW_BOOK` (Satz-Hook und
Baustein) oder aus dem Feld `book` der Prüfung.
"""
import os
import re
import unicodedata
from datetime import date
from pathlib import Path

import yaml

DATA_DIR = Path('plugins') / 'index' / 'eintraege'
ARTS = ('text', 'datum', 'link', 'verweis')
DEFAULT_MAX_AGE = 365
USE = re.compile(r'\[([^\]\n]*)\]\{([^}\n]*)\}')
ATTR = re.compile(r'([A-Za-z_][\w-]*)=(?:"([^"]*)"|\'([^\']*)\'|(\S+))')
CODE = re.compile(r'(?s)```.*?```|~~~.*?~~~|`[^`\n]*`|<!--.*?-->')


def book_base(value=None):
    """Buchordner: Argument, sonst GW_BOOK, sonst der aktuelle Ordner."""
    return Path(value or os.environ.get('GW_BOOK') or '.').resolve()


def load_yaml(path):
    if not Path(path).is_file():
        return {}
    try:
        return yaml.safe_load(Path(path).read_text(encoding='utf-8')) or {}
    except (OSError, yaml.YAMLError):
        return {}


def settings(base):
    config = load_yaml(Path(base) / 'ghostwriter.yml')
    plugins = config.get('plugins') if isinstance(config, dict) else None
    own = (plugins or {}).get('index') if isinstance(plugins, dict) else None
    return own if isinstance(own, dict) else {}


def verzeichnisse(base):
    out = []
    for v in settings(base).get('verzeichnisse') or []:
        if isinstance(v, dict) and v.get('id'):
            art = str(v.get('verweise') or 'nummer')
            out.append({'id': str(v['id']), 'titel': str(v.get('titel') or v['id']), 'hinweis': str(v.get('hinweis') or ''),
                        'verweise': art if art in ('nummer', 'titel') else 'nummer'})
    return out


def spalten(base, vid):
    out = []
    for c in settings(base).get('spalten') or []:
        if isinstance(c, dict) and str(c.get('verzeichnis') or '') == vid and c.get('name'):
            out.append({'name': str(c['name']), 'art': str(c.get('art') or 'text'), 'breite': c.get('breite')})
    return out


def max_alter(base):
    value = settings(base).get('max_alter_tage')
    return value if isinstance(value, int) and value > 0 else DEFAULT_MAX_AGE


def data_file(base, vid):
    return Path(base) / DATA_DIR / f'{vid}.yml'


def directory(base, vid):
    """{verzeichnis, stand, eintraege: [...]} eines Verzeichnisses aus plugins/index/eintraege/<id>.yml."""
    data = load_yaml(data_file(base, vid))
    rows = []
    for e in data.get('eintraege') or []:
        if isinstance(e, dict) and e.get('id'):
            werte = e.get('werte') if isinstance(e.get('werte'), dict) else {}
            rows.append({'id': str(e['id']), 'titel': str(e.get('titel') or e['id']),
                         'stand': str(e.get('stand') or data.get('stand') or ''),
                         'werte': {str(k): str(v) for k, v in werte.items() if v is not None}})
    return {'verzeichnis': vid, 'stand': str(data.get('stand') or ''), 'eintraege': rows}


def entry(base, vid, eid):
    return next((e for e in directory(base, vid)['eintraege'] if e['id'] == eid), None)


def german_key(text):
    """Sortierschlüssel nach DIN 5007-1: ä wie a, ß wie ss, Groß-/Kleinschreibung egal."""
    folded = str(text or '').lower().replace('ß', 'ss')
    return unicodedata.normalize('NFD', folded).replace('\u0308', '')


def sections(base):
    """[(Nummer, Titel, Pfad)] aller Abschnitte und Kernteile von Vor- und Nachspann in Buchreihenfolge."""
    config = load_yaml(Path(base) / 'ghostwriter.yml')
    structure = (config.get('structure') or {}) if isinstance(config, dict) else {}
    out = []
    for ci, chapter in enumerate(structure.get('chapters') or [], start=1):
        for si, section in enumerate(chapter.get('sections') or [], start=1):
            out.append((f'{ci}.{si}', str(section.get('title') or ''), str(section.get('path') or '')))
    for key in ('front_matter', 'back_matter'):
        for item in structure.get(key) or []:
            if isinstance(item, dict) and item.get('path'):
                out.append(('', str(item.get('title') or ''), str(item['path'])))
    return out


def _masked(text):
    return CODE.sub(lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text or '')


def markers_in(text):
    """[(Verzeichnis, Eintrag, Text)] der Indexstellen [.…]{.baustein name="index/stelle" …} ohne Code."""
    out = []
    for use in USE.finditer(_masked(text)):
        if '.baustein' not in use.group(2):
            continue
        attrs = {m.group(1): next(g for g in m.groups()[1:] if g is not None) for m in ATTR.finditer(use.group(2))}
        if attrs.get('name') == 'index/stelle' and attrs.get('verzeichnis') and attrs.get('eintrag'):
            out.append((attrs['verzeichnis'], attrs['eintrag'], use.group(1).strip()))
    return out


def references(base):
    """{(Verzeichnis, Eintrag): [(Nummer, Titel)]} aus den Indexstellen im Manuskript, Fundstellen doppelt nur einmal."""
    found = {}
    for number, title, rel in sections(base):
        path = Path(base) / rel
        if not path.is_file():
            continue
        for vid, eid, _ in markers_in(path.read_text(encoding='utf-8')):
            place = (number, title)
            hits = found.setdefault((vid, eid), [])
            if place not in hits:
                hits.append(place)
    return found


def german_date(value):
    """2026-12-01 → 01.12.2026; alles andere bleibt, wie es ist."""
    match = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', str(value or '').strip())
    return f'{match.group(3)}.{match.group(2)}.{match.group(1)}' if match else str(value or '')


def date_age(value, today=None):
    """Alter des Stands in Tagen oder None, wenn das Datum nicht lesbar ist."""
    match = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', str(value or '').strip())
    if not match:
        return None
    try:
        then = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None
    return ((today or date.today()) - then).days
