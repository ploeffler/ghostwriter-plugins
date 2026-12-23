#!/usr/bin/env python3
"""Prüfung von „Autor und Werk“ (Q529, #28).

Liest JSON auf stdin: {"check": "teile", "scope": "project|edition", "book": "<pfad>"}.
Gibt JSON {"errors": [...], "hints": [...]} auf stdout, nur Texte, keine Dateiänderung.

Fehler: unbekannter oder doppelter Teil im Nachspann, Buch ohne Titel oder doppelt genannt, Link ohne http(s),
Erscheinungsjahr in der Zukunft (unveröffentlichte Titel), Band der eigenen Reihe („Ebenfalls in dieser Reihe“),
eingetragenes Autorenbild fehlt, QR-Adresse zu lang. Hinweis: Teil bleibt leer — im Umfang `edition` ein Fehler,
denn eine angemeldete Seite soll im gedruckten Buch nicht stillschweigend fehlen. Kein Netz, keine Schlüssel.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import autor_werk as A  # noqa: E402
import qr as Q  # noqa: E402


def parts_problems(base):
    errors, declared = [], []
    for item in A.plugin_parts(base):
        part = str(item.get('part') or '').strip()
        if part not in A.PARTS:
            errors.append(f'Teil „{part or "?"}“ in structure.back_matter ist unbekannt '
                          f'(möglich: {", ".join(A.PARTS)})')
        elif part in declared:
            errors.append(f'Teil „{part}“ steht mehrfach im Nachspann')
        else:
            declared.append(part)
    teile = A.settings(base).get('teile')
    for part in teile if isinstance(teile, list) else []:
        if str(part) not in A.PARTS:
            errors.append(f'plugins.{A.NAME}.teile: „{part}“ ist unbekannt (möglich: {", ".join(A.PARTS)})')
    return errors, declared


def books_problems(base, declared, note):
    errors = []
    raw = A.settings(base).get('buecher') or []
    series = A.series(base)
    seen = set()
    for entry in raw:
        if not isinstance(entry, dict):
            errors.append('plugins.autor-werk.buecher: Eintrag ist keine Zuordnung aus Titel, Jahr und Link')
            continue
        title = str(entry.get('titel') or '').strip()
        if A.placeholder(title):
            errors.append('plugins.autor-werk.buecher: Eintrag ohne Titel')
            continue
        if title.casefold() in seen:
            errors.append(f'Weitere Bücher: „{title}“ steht doppelt')
        seen.add(title.casefold())
        link = str(entry.get('link') or '').strip()
        if link and not A.web(link):
            errors.append(f'Weitere Bücher: Link zu „{title}“ beginnt nicht mit http:// oder https://')
        if A.future_year(entry.get('jahr') if isinstance(entry.get('jahr'), int) else None):
            errors.append(f'Weitere Bücher: „{title}“ erscheint erst {entry["jahr"]}; '
                          'unveröffentlichte Titel gehören nicht in den Nachspann')
        for ser in series:
            if str(entry.get('reihe') or '').strip().casefold() != str(ser.get('title') or '').strip().casefold():
                continue
            if ser.get('also_in_series', True) is not False:
                errors.append(f'Weitere Bücher: „{title}“ gehört zur Reihe „{ser["title"]}“; ihre Bände stehen schon '
                              'unter „Ebenfalls in dieser Reihe“ und dürfen nicht doppelt erscheinen')
    if not A.books(base) and want(base, 'weitere-buecher', declared):
        note('„Weitere Bücher“ bleibt leer: kein Titel unter plugins.autor-werk.buecher')
    return errors


def want(base, part, declared):
    """Teil erscheint im Buch: eingeschaltet und, sobald Teile angemeldet sind, auch angemeldet."""
    return A.enabled(base, part) and (not declared or part in declared)


def problems(base, scope='project'):
    errors, hints = [], []
    note = (errors if scope == 'edition' else hints).append
    part_errors, declared = parts_problems(base)
    errors += part_errors
    errors += books_problems(base, declared, note)
    if want(base, 'ueber-den-autor', declared) and not A.bio_text(base):
        note('„Über den Autor“ bleibt leer: plugins.autor-werk.autor_text und der Abschnitt „## Über …“ '
             'in cover/rueckseite.md fehlen')
    image, configured = A.author_image(base)
    if configured and image is None:
        errors.append(f'Autorenbild „{configured}“ fehlt im Buch')
    data = A.link(base)
    if want(base, 'link', declared):
        if not data['url']:
            errors.append('„Website und Newsletter“ braucht plugins.autor-werk.link_url')
        elif not A.web(data['url']):
            errors.append('plugins.autor-werk.link_url beginnt nicht mit http:// oder https://')
        if data['qr']:
            if len(data['url'].encode('utf-8')) > Q.MAX_BYTES:
                errors.append(f'QR-Code: die Adresse ist länger als {Q.MAX_BYTES} Byte und lässt sich nicht als '
                              'Code setzen; kürzen oder link_qr auf „aus“ stellen')
    return errors, hints


def main():
    payload = json.load(sys.stdin)
    base = A.book_base(payload.get('book'))
    errors, hints = problems(base, str(payload.get('scope') or 'project'))
    print(json.dumps({'errors': errors, 'hints': hints}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
