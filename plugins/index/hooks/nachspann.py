#!/usr/bin/env python3
"""Satz-Hook back_matter: die Verzeichnisse als Tabellen ans Buchende (#1825, #30).

Liest JSON auf stdin: {"hook": "back_matter", "output": "latex|html|docx|text", "language": "de|en"}.
Gibt Markdown auf stdout; der Kern setzt es hinter den Inhalt (scripts/blocks.py, Hook back_matter). Das Buch kommt
aus GW_BOOK. Eine Spalte „verweis“ füllt das Plugin aus den Indexstellen im Text (Abschnittsnummer, mit
`verweise: titel` auch der Titel),
ein Datum wird als TT.MM.JJJJ gesetzt und ein zu alter Stand mit ⚠ markiert. Keine Dateiänderung.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import index_data as D  # noqa: E402

STALE = '⚠ Stand prüfen'


def anchor(vid, eid):
    return f'idx-{vid}-{eid}'


def place(number, title, lang):
    """Fundstelle: Nummer allein oder mit Titel; Titel allein, wenn der Teil keine Nummer hat."""
    if lang == 'titel' or not number:
        return f'{number} {title}'.strip()
    return number


def cell(text, col, first, vid, eid, refs, base, lang='nummer'):
    art = col['art'] if col['art'] in D.ARTS else 'text'
    if art == 'verweis':
        places = refs.get((vid, eid)) or []
        return ', '.join(place(num, title, lang) for num, title in places) or '–'
    value = str(text or '').strip()
    if art == 'datum':
        shown = D.german_date(value)
    elif art == 'link':
        label = value or eid
        shown = f'[{label}]({value})' if value.startswith(('http://', 'https://')) else label
    else:
        shown = value
    if first and shown:
        return f'[{shown}]{{#{anchor(vid, eid)}}}'
    return shown or '–'


def widths_row(cols):
    """Trennzeile der Tabelle aus den Spaltenbreiten in Prozent (#30).

    Pandoc übernimmt die Spaltenbreiten nur, wenn die Trennzeile länger ist als die Satzbreite (--columns, 72).
    Deshalb summiert sie sich auf 120 Zeichen und verteilt sie im Verhältnis der Breiten; ohne Breite gleich.
    """
    shares = [c['breite'] if isinstance(c.get('breite'), int) and c['breite'] > 0 else 0 for c in cols]
    if not any(shares):
        shares = [1] * len(cols)
    total = sum(shares)
    return '|'.join('-' * max(3, round(120 * share / total)) for share in shares)


def table(base, verzeichnis, refs):
    vid = verzeichnis['id']
    cols = D.spalten(base, vid)
    if not cols:
        return None
    data = D.directory(base, vid)
    age_limit, today = D.max_alter(base), None
    widths = widths_row(cols)
    lines = [f"# {verzeichnis['titel']} {{.unnumbered .index}}", '',
             '| ' + ' | '.join(c['name'] for c in cols) + ' |', '|' + widths + '|']
    for e in sorted(data['eintraege'], key=lambda x: D.german_key(x['titel'])):
        cells = []
        for i, c in enumerate(cols):
            value = e['werte'].get(c['name'], '')
            if c['art'] == 'datum' and value and (D.date_age(value, today) or 0) > age_limit:
                value = f'{value} {STALE}'
            cells.append(cell(value, c, i == 0, vid, e['id'], refs, base, verzeichnis.get('verweise', 'nummer')))
        lines.append('| ' + ' | '.join(cells) + ' |')
    if verzeichnis.get('hinweis'):
        lines += ['', verzeichnis['hinweis']]
    return '\n'.join(lines)


def main():
    payload = json.load(sys.stdin) if not sys.stdin.isatty() else {}
    base = D.book_base()
    refs = D.references(base)
    wanted = str(payload.get('part') or '')   # Kern setzt den Teil an seine Stelle (#1825); ohne part alle Verzeichnisse
    parts = [table(base, v, refs) for v in D.verzeichnisse(base) if not wanted or v['id'] == wanted]
    parts = [p for p in parts if p]
    if not parts:
        print('')
        return 0
    print('\n\n'.join(parts))
    return 0


if __name__ == '__main__':
    sys.exit(main())
