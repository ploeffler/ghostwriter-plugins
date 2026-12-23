#!/usr/bin/env python3
"""Lesehilfen für das Plugin bildnachweis (Q530, ghostwriter-plugins#29).

Liest nur: `ghostwriter.yml`, `approvals.yml`, die Abschnitts- und Vor-/Nachspanndateien und die
Bildbeschreibungen (`images/…/img-*.yml`, Schema schemas/image.schema.json im Kern). Keine Schreib- oder
Netzzugriffe. Das Buch kommt aus `GW_BOOK` (Satz-Hook) oder aus dem Feld `book` der Prüfung.

„Verwendet“ heißt: im Text mit `![](bild:img-…)` genannt und der Abschnitt steht in der Auflage. Für die
Auflage zählen nur abgeschlossene Kapitel, Abschnitte und Nachspannteile (wie scripts/assemble.py).
"""
import hashlib
import os
import re
import unicodedata
from pathlib import Path

import yaml

PARTS = ('nachweis', 'verzeichnis')
TITLES = {'nachweis': 'Bildnachweis', 'verzeichnis': 'Abbildungsverzeichnis'}
CLASSES = {'nachweis': 'bildnachweis', 'verzeichnis': 'abbildungsverzeichnis'}
OWN_CREDIT = 'Eigenes Bild'
MISSING_CREDIT = 'Urheber fehlt'
IMAGE_REF = re.compile(r'!\[([^\]]*)\]\(bild:(img-[a-z0-9][a-z0-9-]*)\)')
FRONTMATTER = re.compile(r'\A---\n(.*?)\n---\n', re.S)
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


def config(base):
    return load_yaml(Path(base) / 'ghostwriter.yml')


def settings(base):
    plugins = config(base).get('plugins')
    own = (plugins or {}).get('bildnachweis') if isinstance(plugins, dict) else None
    return own if isinstance(own, dict) else {}


def fundstelle(base):
    return settings(base).get('fundstelle') is not False


def ohne_credit(base):
    value = str(settings(base).get('ohne_credit') or 'zeigen')
    return value if value in ('zeigen', 'auslassen') else 'zeigen'


def hinweis(base):
    return str(settings(base).get('hinweis') or '').strip()


def german_key(text):
    """Sortierschlüssel nach DIN 5007-1: ä wie a, ß wie ss, Groß-/Kleinschreibung egal."""
    folded = str(text or '').lower().replace('ß', 'ss')
    return unicodedata.normalize('NFD', folded).replace('\u0308', '')


def _masked(text):
    return CODE.sub(lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text or '')


def refs_in(text):
    """Bild-IDs der Verweise ![…](bild:img-…) im Text, ohne Code und Kommentare, in Textreihenfolge."""
    return [m.group(2) for m in IMAGE_REF.finditer(_masked(text))]


def read_part(path):
    """(Kopf, Manuskript) einer Abschnitts- oder Nachspanndatei wie scripts/render_view.py."""
    text = Path(path).read_text(encoding='utf-8')
    match = FRONTMATTER.match(text)
    head = yaml.safe_load(match.group(1)) if match else {}
    body = text[match.end():] if match else text
    manuscript = body.split('\n## Manuskript\n', 1)[1].strip() if '\n## Manuskript\n' in body else ''
    return (head if isinstance(head, dict) else {}), manuscript


def latest_approval(base, kind, entity_id):
    data = load_yaml(Path(base) / 'approvals.yml')
    for entry in reversed(data.get('entries') or []):
        if isinstance(entry, dict) and entry.get('kind') == kind and entry.get('id') == entity_id:
            return entry
    return None


def approved(base, kind, entity_id, head, manuscript):
    """Freigabe wie scripts/assemble.py: Status approved, Abschnittsfreigabe gesetzt, letzter Eintrag passt zum Text."""
    approval = head.get('approvals') or {}
    digest = hashlib.sha256(manuscript.encode('utf-8')).hexdigest()
    record = latest_approval(base, kind, entity_id)
    return (head.get('status') == 'approved'
            and approval.get('section') is True
            and record is not None
            and record.get('action') == 'granted'
            and record.get('note') == 'content_sha256=' + digest)


def units(base, config):
    """[{bereich, id, label, path, folder, approved}] in Buchreihenfolge: Vorspann, Kapitel, Nachspann.
    Plugin-Teile (kind: plugin) haben keinen Text und keine Bilder und fehlen."""
    structure = (config or {}).get('structure') or {}
    out = []
    for item in structure.get('front_matter') or []:
        if not (isinstance(item, dict) and item.get('path') and item.get('kind') != 'plugin'):
            continue
        head, manuscript = read_part(Path(base) / item['path'])
        out.append({'bereich': 'front', 'id': str(item.get('id') or ''), 'label': str(item.get('title') or ''),
                    'path': item['path'], 'folder': f'matter/images/{item.get("id")}',
                    'approved': approved(base, 'matter', str(item.get('id') or ''), head, manuscript)})
    for ci, chapter in enumerate(structure.get('chapters') or [], start=1):
        chapter_id = str(chapter.get('id') or '')
        chapter_approved = (chapter.get('status') == 'approved'
                            and (latest_approval(base, 'chapter', chapter_id) or {}).get('action') == 'granted')
        for si, section in enumerate(chapter.get('sections') or [], start=1):
            head, manuscript = read_part(Path(base) / section['path'])
            out.append({'bereich': 'chapter', 'id': str(section.get('id') or ''),
                        'label': f'{ci}.{si} {section.get("title") or ""}'.strip(),
                        'path': section['path'], 'folder': f'{chapter.get("path")}/images/{section.get("id")}',
                        'approved': chapter_approved and approved(base, 'section', str(section.get('id') or ''), head, manuscript)})
    for item in structure.get('back_matter') or []:
        if not (isinstance(item, dict) and item.get('path') and item.get('kind') != 'plugin'):
            continue
        head, manuscript = read_part(Path(base) / item['path'])
        out.append({'bereich': 'back', 'id': str(item.get('id') or ''), 'label': str(item.get('title') or ''),
                    'path': item['path'], 'folder': f'matter/images/{item.get("id")}',
                    'approved': approved(base, 'matter', str(item.get('id') or ''), head, manuscript)})
    return out


def all_images(base, config):
    """{img-id: Beschreibung} über alle Bildordner des Buchs (auch nicht abgeschlossener Abschnitte)."""
    out = {}
    for unit in units(base, config):
        folder = Path(base) / unit['folder']
        if not folder.is_dir():
            continue
        for meta_path in sorted(folder.glob('img-*.yml')):
            meta = load_yaml(meta_path)
            if isinstance(meta, dict):
                out.setdefault(str(meta.get('id') or meta_path.stem), meta)
    return out


def references(base, config, approved_only=False):
    """[(img-id, Fundstelle)] in Buchreihenfolge, je Bild und Stelle einmal."""
    out, seen = [], set()
    for unit in units(base, config):
        if approved_only and not unit['approved']:
            continue
        path = Path(base) / unit['path']
        if not path.is_file():
            continue
        for iid in refs_in(path.read_text(encoding='utf-8')):
            key = (iid, unit['label'])
            if key in seen:
                continue
            seen.add(key)
            out.append((iid, unit['label']))
    return out


def entries(base, config, approved_only=True):
    """[{id, meta, places}] der verwendeten Bilder mit Beschreibung, in Buchreihenfolge."""
    images = all_images(base, config)
    out = {}
    for iid, place in references(base, config, approved_only):
        meta = images.get(iid)
        if meta is None:
            continue
        entry = out.setdefault(iid, {'id': iid, 'meta': meta, 'places': []})
        if place and place not in entry['places']:
            entry['places'].append(place)
    return list(out.values())


def caption(meta):
    return ' '.join(str((meta or {}).get('caption') or '').split()) or str((meta or {}).get('id') or '')


def own_image(meta):
    """Eigenes, nicht im Chat oder bei einem anderen Dienst erzeugtes Bild (source own; ältere Bücher ohne source)."""
    meta = meta or {}
    source = meta.get('source')
    return source == 'own' or (source not in ('chat', 'copy') and meta.get('ai_generated') is False)


def credit(meta):
    value = str((meta or {}).get('credit') or '').strip()
    if value:
        return value
    return OWN_CREDIT if own_image(meta) else MISSING_CREDIT


def has_credit(meta):
    return bool(str((meta or {}).get('credit') or '').strip())
