#!/usr/bin/env python3
"""Prüfung des Bildnachweises (Q530, ghostwriter-plugins#29).

Liest JSON auf stdin: {"check": "nachweis", "scope": "project|edition", "book": "<pfad>"}.
Gibt JSON {"errors": [...], "hints": [...]} auf stdout, nur Texte, keine Dateiänderung.

Fehler: unbekannter Teil im Nachspann, derselbe Teil mehrfach.
Hinweis: eigenes Bild ohne Bildnachweis (credit); freigegebenes Bild ohne Verwendung; eingetragener Teil ohne
Bilder in der Auflage. Fremde Bilder ohne credit prüft der Kern (scripts/rechte.py); diese Prüfung wiederholt das nicht.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import bild_data as D  # noqa: E402


def configured_parts(config):
    """[(id, part)] der Teile dieses Plugins in structure.back_matter."""
    items = ((config or {}).get('structure') or {}).get('back_matter') or []
    return [(str(i.get('id') or '(ohne ID)'), str(i.get('part') or ''))
            for i in items if isinstance(i, dict) and i.get('kind') == 'plugin' and i.get('plugin') == 'bildnachweis']


def problems(base, scope):
    errors, hints = [], []
    config = D.config(base)
    parts = configured_parts(config)
    seen = set()
    for mid, part in parts:
        if part not in D.PARTS:
            errors.append(f'Plugin-Teil {mid}: unbekannter Teil „{part}“ (möglich: {", ".join(D.PARTS)})')
        if part in seen:
            errors.append(f'Plugin-Teil {mid}: Teil „{part}“ steht mehrfach im Nachspann')
        seen.add(part)
    images = D.all_images(base, config)
    used = {iid for iid, _ in D.references(base, config, approved_only=scope == 'edition')}
    for iid in sorted(used):
        meta = images.get(iid)
        if meta is None:
            hints.append(f'Bild {iid} steht im Text, hat aber keine Beschreibung (images/…/img-{iid[4:]}.yml)')
        elif D.own_image(meta) and not D.has_credit(meta):
            hints.append(f'Bild „{D.caption(meta)}“ ({iid}) hat keinen Bildnachweis (credit); Urheber eintragen')
    for iid, meta in sorted(images.items()):
        if meta.get('status') == 'approved' and iid not in used:
            hints.append(f'Bild „{D.caption(meta)}“ ({iid}) ist freigegeben, steht aber in keinem Text und fehlt im Nachweis')
    if parts and not D.entries(base, config, approved_only=True):
        hints.append('Der Bildnachweis ist im Nachspann eingetragen, aber kein Bild steht in der Auflage; der Teil bleibt leer')
    return errors, hints


def main():
    try:
        payload = json.load(sys.stdin)
    except (ValueError, TypeError):
        payload = {}
    base = D.book_base(payload.get('book'))
    errors, hints = problems(base, str(payload.get('scope') or 'project'))
    print(json.dumps({'errors': errors, 'hints': hints}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
