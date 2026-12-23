#!/usr/bin/env python3
"""Satz-Hook back_matter: Bildnachweis und Abbildungsverzeichnis (#29, Kern #1825).

Liest JSON auf stdin: {"hook": "back_matter", "output": "text", "language": "de|en", "part": "nachweis|verzeichnis",
"part_entry": {...}}. Gibt Markdown auf stdout; der Kern setzt es an die Stelle des Teils in structure.back_matter.
Das Buch kommt aus GW_BOOK. Ohne `part` (allgemeiner Hook, kein eingetragener Teil) erscheint nur der Bildnachweis.
Ein Buch ohne passende Bilder gibt nichts aus; der Kern setzt dann keine leere Seite.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import bild_data as D  # noqa: E402


def md_text(text):
    """Text für eine Markdown-Zeile: Zeichen mit Bedeutung für Link, Kursiv und Fett maskieren."""
    return re.sub(r'([\\\[\]*_`])', r'\\\1', str(text or ''))


def link(entry):
    return f'[{md_text(D.caption(entry["meta"]))}](#{entry["id"]})'


def place(entry, base):
    return '; '.join(entry['places']) if D.fundstelle(base) and entry['places'] else ''


def line(entry, base):
    where = place(entry, base)
    return f'- {link(entry)}' + (f' — {where}' if where else '')


def nachweis(base, entries, title):
    groups = {}
    for entry in entries:
        if not D.has_credit(entry['meta']) and D.ohne_credit(base) == 'auslassen':
            continue
        groups.setdefault(D.credit(entry['meta']), []).append(entry)
    if not groups:
        return ''
    lines = [f'# {title} {{.unnumbered .{D.CLASSES["nachweis"]}}}', '']
    for credit in sorted(groups, key=D.german_key):
        lines += [f'**{md_text(credit)}**', '']
        lines += [line(entry, base) for entry in groups[credit]]
        lines.append('')
    return '\n'.join(lines).rstrip()


def verzeichnis(base, entries, title):
    if not entries:
        return ''
    lines = [f'# {title} {{.unnumbered .{D.CLASSES["verzeichnis"]}}}', '']
    lines += [line(entry, base) for entry in entries]
    return '\n'.join(lines)


def main():
    payload = json.load(sys.stdin) if not sys.stdin.isatty() else {}
    base = D.book_base()
    part = str(payload.get('part') or '')
    entry = payload.get('part_entry') or {}
    if part and part not in D.PARTS:
        print('')
        return 0
    wanted = [part] if part else ['nachweis']
    config = D.config(base)
    entries = D.entries(base, config, approved_only=True)
    blocks = []
    for name in wanted:
        title = str(entry.get('title') or '').strip() or D.TITLES[name]
        text = nachweis(base, entries, title) if name == 'nachweis' else verzeichnis(base, entries, title)
        if text:
            blocks.append(text)
    if blocks:
        note = D.hinweis(base)
        if note:
            blocks.append(note)
    print('\n\n'.join(blocks))
    return 0


if __name__ == '__main__':
    sys.exit(main())
