#!/usr/bin/env python3
"""Prüfung der Leserunden (Art 4, GhostWriter#649).

Liest JSON auf stdin: {"check": "runden", "scope": "project", "book": "<pfad>"}.
Gibt JSON {"errors": [...], "hints": [...]} auf stdout. Ändert nichts.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import leserunde as lr  # noqa: E402


def main():
    try:
        payload = json.load(sys.stdin)
    except (ValueError, TypeError):
        payload = {}
    book = Path(payload.get('book') or '.')
    errors, hints = [], []
    folder = book / lr.FOLDER / lr.ROUNDS
    paths = sorted(folder.glob('*.yml'))
    if not paths:
        hints.append('Keine Leserunden gefunden; das Plugin ist eingeschaltet, aber noch nicht genutzt.')
    for path in paths:
        try:
            data = lr.read_yaml(path)
            lr.validate_round(book, data, path.name)
            if data.get('answers') and not lr.findings_path(book, data['checkout']).is_file():
                hints.append(f'{path.name}: Antworten ohne Befunddatei; „antwort“ erneut ausführen.')
            if path.stem != data.get('checkout'):
                errors.append(f'{path.name}: Dateiname und Checkout-Kennung stimmen nicht überein.')
        except lr.LeserundeError as exc:
            errors.append(str(exc))
    json.dump({'errors': errors, 'hints': hints}, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == '__main__':
    sys.exit(main())
