#!/usr/bin/env python3
"""Prüfung des Index (Q528, #1825/#30).

Liest JSON auf stdin: {"check": "stand", "scope": "project|edition", "book": "<pfad>"}.
Gibt JSON {"errors": [...], "hints": [...]} auf stdout, nur Texte, keine Dateiänderung.

Fehler: Indexstelle ohne Eintrag, Eintrag ohne passende Spalte, doppelte Eintrags-ID, unbekannte Art, Daten fehlen.
Hinweis: Eintrag ohne Stelle im Text; mit Umfang edition ist ein zu alter Stand ein Fehler („vor Druck neu prüfen“).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import index_data as D  # noqa: E402


LONG_WORD = 20


def long_words(entries, col):
    """Hinweis auf Zellwerte mit sehr langem Wort: im PDF bricht TeX sie nicht um (GhostWriter#1864)."""
    if col['art'] not in ('text', 'link'):
        return []
    seen = set()
    for entry in entries:
        for word in str((entry.get('werte') or {}).get(col['name']) or '').split():
            if len(word) < LONG_WORD or word in seen:
                continue
            seen.add(word)
            yield (f'Spalte „{col["name"]}“: „{word}“ ist {len(word)} Zeichen lang; im PDF bricht ein so langes '
                   f'Wort nicht um und ragt über den Rand. Spalte breiter machen oder im Eintrag kürzen')


def problems(base, scope):
    errors, hints = [], []
    configured = {v['id'] for v in D.verzeichnisse(base)}
    refs = D.references(base)
    for (vid, eid) in sorted(refs):
        if vid not in configured:
            errors.append(f'Indexstelle zu „{vid}/{eid}“: Verzeichnis „{vid}“ ist nicht eingetragen (plugins.index.verzeichnisse)')
        elif D.entry(base, vid, eid) is None:
            errors.append(f'Indexstelle zu „{vid}/{eid}“: Eintrag fehlt in {D.DATA_DIR.as_posix()}/{vid}.yml')
    for vid in sorted(configured):
        if not D.data_file(base, vid).is_file():
            errors.append(f'Verzeichnis „{vid}“: {D.DATA_DIR.as_posix()}/{vid}.yml fehlt')
            continue
        seen = set()
        for entry in D.directory(base, vid)['eintraege']:
            if entry['id'] in seen:
                errors.append(f'Verzeichnis „{vid}“: Eintrag „{entry["id"]}“ steht doppelt')
            seen.add(entry['id'])
            if (vid, entry['id']) not in refs:
                hints.append(f'Verzeichnis „{vid}“: Eintrag „{entry["id"]}“ hat keine Stelle im Text')
            age = D.date_age(entry['stand'])
            if age is not None and age > D.max_alter(base):
                line = f'Verzeichnis „{vid}“: Stand von „{entry["id"]}“ ist {age} Tage alt ({D.german_date(entry["stand"])}); vor Druck neu prüfen'
                (errors if scope == 'edition' else hints).append(line)
        for col in D.spalten(base, vid):
            if col['art'] not in D.ARTS:
                errors.append(f'Verzeichnis „{vid}“: Spalte „{col["name"]}“ hat die unbekannte Art „{col["art"]}“ (möglich: {", ".join(D.ARTS)})')
            for line in long_words(D.directory(base, vid)['eintraege'], col):
                hints.append(line)
    for col in D.settings(base).get('spalten') or []:
        if isinstance(col, dict) and str(col.get('verzeichnis') or '') not in configured:
            errors.append(f'Spalte „{col.get("name")}“ gehört zum Verzeichnis „{col.get("verzeichnis")}“, das nicht eingetragen ist')
    return errors, hints


def main():
    payload = json.load(sys.stdin)
    base = D.book_base(payload.get('book'))
    errors, hints = problems(base, str(payload.get('scope') or 'project'))
    print(json.dumps({'errors': errors, 'hints': hints}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
