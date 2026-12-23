#!/usr/bin/env python3
"""Satz-Hook back_matter: Über den Autor, weitere Bücher, Bitte um eine Rezension und Link ans Buchende (Q529, #28).

Liest JSON auf stdin: {"hook": "back_matter", "output": "…", "language": "de|en", "part": "<teil>",
"part_entry": {…}}. Gibt Markdown auf stdout; der Kern setzt es an die Stelle des Teils im Nachspann
(structure.back_matter, scripts/blocks.py) oder, ohne angemeldete Teile, hinter den Inhalt. Das Buch kommt aus
GW_BOOK. Leere und ausgeschaltete Teile geben nichts aus und erzeugen keine Seite. Keine Dateiänderung im Buch.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import autor_werk as A  # noqa: E402
import qr as Q  # noqa: E402

TITLES = {
    'de': {'ueber-den-autor': 'Über den Autor', 'weitere-buecher': 'Weitere Bücher',
           'rezension': 'Bitte um eine Rezension', 'link': 'Website und Newsletter'},
    'en': {'ueber-den-autor': 'About the Author', 'weitere-buecher': 'More Books',
           'rezension': 'A Request for a Review', 'link': 'Website and Newsletter'},
}


def heading(title):
    return f'# {title} {{.unnumbered}}'


def ueber_den_autor(base, lang, title):
    text = A.bio_text(base)
    if not text:
        return ''
    out = [heading(title), '']
    image, _ = A.author_image(base)
    if image:   # ohne Bildbeschreibung, damit keine Bildunterschrift unter dem Foto steht
        out += [f'![]({image.as_posix()}){{width={A.image_width(base)}%}}', '']
    out.append(text)
    return '\n'.join(out)


def weitere_buecher(base, lang, title):
    rows = A.books(base)
    if not rows:
        return ''
    return heading(title) + '\n\n' + '\n'.join(A.book_line(entry, lang) for entry in rows)


def rezension(base, lang, title):
    text = A.rezension_text(base, lang)
    return f'{heading(title)}\n\n{text}' if text else ''


def link(base, lang, title):
    data = A.link(base)
    if not A.web(data['url']):
        return ''
    out = [heading(title), '', f'[{data["text"]}]({data["url"]})']
    if data['qr'] and len(data['url'].encode('utf-8')) <= Q.MAX_BYTES:
        image = Q.path(data['url'])
        shown = A.display_url(data['url'])
        out += ['', f'![]({image.as_posix()}){{width={data["breite"]}cm}} QR-Code: {shown}']
    return '\n'.join(out)


RENDER = {'ueber-den-autor': ueber_den_autor, 'weitere-buecher': weitere_buecher, 'rezension': rezension, 'link': link}


def main():
    payload = json.load(sys.stdin) if not sys.stdin.isatty() else {}
    lang = 'en' if str(payload.get('language') or '') == 'en' else 'de'
    base = A.book_base()
    wanted = str(payload.get('part') or '').strip()
    entry = payload.get('part_entry') if isinstance(payload.get('part_entry'), dict) else {}
    if wanted and wanted not in A.PARTS:
        print('')
        return 0
    chosen = [p for p in ([wanted] if wanted else A.PARTS) if A.enabled(base, p)]
    blocks = []
    for part in chosen:
        title = str(entry.get('title') or '').strip() or TITLES[lang][part]
        blocks.append(RENDER[part](base, lang, title))
    print('\n\n'.join(block for block in blocks if block))
    return 0


if __name__ == '__main__':
    sys.exit(main())
