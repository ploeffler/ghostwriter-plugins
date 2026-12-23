#!/usr/bin/env python3
"""Prüfung der Sammelband-Verweise (#1579, Plugin sammelband).

Liest JSON auf stdin: {"check": "verweise", "scope": "project|edition", "book": "<pfad>"}.
Gibt JSON {"errors": [...], "hints": [...]} auf stdout. Nur Texte, keine Dateiänderung.

Geprüft werden die Sammelbände der Bibliothek (plugins/sammelband/*.yml auf dem Standard-Branch):
fehlendes Buch, fehlendes Kapitel, fehlender Abschnitt, fehlende Abschnittsdatei, doppelter
Eintrag, unbekannte Quelle. Für ein einzelnes Buch ohne Bibliotheksdaten meldet die Prüfung nichts.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import sammelband  # noqa: E402


def main():
    try:
        payload = json.load(sys.stdin)
    except (ValueError, TypeError):
        payload = {}
    root = sammelband.library_root(payload.get('book') or '.')
    errors, hints = sammelband.problems(root)
    print(json.dumps({'errors': errors, 'hints': hints}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
