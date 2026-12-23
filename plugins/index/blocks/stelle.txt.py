#!/usr/bin/env python3
"""Darstellung einer Indexstelle im Text (#1825, #30).

Liest JSON auf stdin (Baustein: name, kind, attributes, content, output, language) und gibt Markdown zurück:
ein Verweis auf den Eintrag in der Tabelle am Buchende, im PDF, EPUB und DOCX als interner Link. Der sichtbare
Text ist der Inhalt der Klammer, sonst der Titel des Eintrags, sonst die Kennung. Ist der Eintrag unbekannt,
bleibt nur der Text; die Prüfung (checks/stand.py) nennt die Stelle. Das Buch kommt aus GW_BOOK.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import index_data as D  # noqa: E402


def main():
    payload = json.load(sys.stdin)
    attrs = payload.get('attributes') or {}
    vid, eid = str(attrs.get('verzeichnis') or ''), str(attrs.get('eintrag') or '')
    label = (payload.get('content') or '').strip()
    base = D.book_base()
    entry = D.entry(base, vid, eid) if vid and eid else None
    if not label:
        label = (entry or {}).get('titel') or eid or vid
    print(f'[{label}](#idx-{vid}-{eid})' if entry else label)
    return 0


if __name__ == '__main__':
    sys.exit(main())
