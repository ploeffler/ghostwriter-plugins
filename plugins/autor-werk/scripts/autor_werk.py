#!/usr/bin/env python3
"""Lesehilfen für das Plugin autor-werk (Q529, #28).

Liest nur: `ghostwriter.yml` (plugins.autor-werk, project, cover), `cover/rueckseite.md` und, sofern vorhanden,
`series/<ser-id>/series.yml`. Keine Schreib- oder Netzzugriffe. Das Buch kommt aus `GW_BOOK` (Satz-Hook) oder aus
dem Feld `book` der Prüfung.
"""
import os
import re
from datetime import date
from pathlib import Path

import yaml

NAME = 'autor-werk'
PARTS = ('ueber-den-autor', 'weitere-buecher', 'rezension', 'link')
COVER_TEXT = Path('cover') / 'rueckseite.md'
SERIES_DIR = Path('series')
DEFAULT_WIDTH = 40
DEFAULT_QR_CM = 2.5
MORE = {'de': 'Mehr erfahren', 'en': 'Learn more'}
REZENSION = {
    'de': 'Hat Ihnen dieses Buch gefallen? Eine kurze Rezension hilft anderen Leserinnen und Lesern bei der Auswahl '
          'und dem Autor bei der nächsten Geschichte. Vielen Dank!',
    'en': 'Did you enjoy this book? A short review helps other readers decide and helps the author with the next story. '
          'Thank you!',
}
BIO_HEAD = re.compile(r'(?ms)^## Über[^\n]*\n(.*?)(?=^## |\Z)')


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
    """plugins.autor-werk aus dem Buchprofil; leer, wenn das Plugin nicht eingetragen ist."""
    own = (config(base).get('plugins') or {}).get(NAME)
    return own if isinstance(own, dict) else {}


def plugin_parts(base):
    """Einträge in structure.back_matter, die dieses Plugin liefert (kind: plugin, plugin: autor-werk)."""
    items = ((config(base).get('structure') or {}).get('back_matter') or [])
    return [i for i in items if isinstance(i, dict) and i.get('plugin') == NAME]


def enabled(base, part):
    """Teil eingeschaltet? Ohne Eintrag `teile` sind alle Teile eingeschaltet."""
    teile = settings(base).get('teile')
    if teile is None:
        return True
    return isinstance(teile, list) and part in [str(t) for t in teile]


def placeholder(value):
    """Platzhalter der Vorlage („<…>“) und leere Angaben zählen nicht."""
    text = str(value or '').strip()
    return not text or text.startswith('<')


def bio_text(base):
    """Autorentext: eigener Text aus den Einstellungen, sonst der Abschnitt „## Über …“ in cover/rueckseite.md."""
    own = str(settings(base).get('autor_text') or '').strip()
    if own:
        return own
    path = Path(base) / COVER_TEXT
    if not path.is_file():
        return ''
    head = BIO_HEAD.search(path.read_text(encoding='utf-8'))
    text = head.group(1).strip() if head else ''
    return '' if placeholder(text) else text


def author_image(base):
    """(Pfad oder None, eingetragener Pfad): eigenes Bild, sonst cover.author_image aus dem Buchprofil."""
    own = str(settings(base).get('autor_bild') or '').strip()
    image = own or str(((config(base).get('cover') or {}).get('author_image')) or '').strip()
    if placeholder(image):
        return None, ''
    path = Path(base) / image
    return (path if path.is_file() else None), image


def image_width(base):
    value = settings(base).get('autor_bild_breite')
    return value if isinstance(value, int) and 10 <= value <= 100 else DEFAULT_WIDTH


def books(base):
    """Bücher aus plugins.autor-werk.buecher als Zuordnungen (titel, untertitel, reihe, band, jahr, verlag, link),
    in der eingetragenen Reihenfolge; Einträge ohne Titel fehlen."""
    out = []
    for entry in settings(base).get('buecher') or []:
        if not isinstance(entry, dict) or placeholder(entry.get('titel')):
            continue
        band = entry.get('band')
        out.append({
            'titel': str(entry['titel']).strip(),
            'untertitel': str(entry.get('untertitel') or '').strip(),
            'reihe': str(entry.get('reihe') or '').strip(),
            'band': band if isinstance(band, int) else None,
            'jahr': entry.get('jahr') if isinstance(entry.get('jahr'), int) else None,
            'verlag': str(entry.get('verlag') or '').strip(),
            'link': str(entry.get('link') or '').strip(),
        })
    return out


def book_line(entry, lang='de'):
    """Eine Zeile der Liste „Weitere Bücher“ als Markdown."""
    line = f'- *{entry["titel"]}*'
    if entry['untertitel']:
        line += f' – {entry["untertitel"]}'
    bits = []
    if entry['reihe']:
        bits.append(f'{entry["reihe"]}, Band {entry["band"]}' if entry['band'] else entry['reihe'])
    if entry['verlag'] and entry['jahr']:
        bits.append(f'{entry["verlag"]} {entry["jahr"]}')
    elif entry['jahr']:
        bits.append(str(entry['jahr']))
    elif entry['verlag']:
        bits.append(entry['verlag'])
    if bits:
        line += ' · ' + ' · '.join(bits)
    if entry['link']:
        line += f' · [{MORE.get(lang, MORE["de"])}]({entry["link"]})'
    return line


def rezension_text(base, lang='de'):
    own = str(settings(base).get('rezension_text') or '').strip()
    return own or REZENSION.get(lang, REZENSION['de'])


def link(base):
    """{text, url, qr, breite}: Link auf Website oder Newsletter und der QR-Code dazu."""
    own = settings(base)
    width = own.get('link_qr_breite')
    return {
        'text': str(own.get('link_text') or '').strip() or 'Website',
        'url': str(own.get('link_url') or '').strip(),
        'qr': str(own.get('link_qr') or 'aus').strip() == 'an',
        'breite': float(width) if isinstance(width, (int, float)) and 1 <= width <= 10 else DEFAULT_QR_CM,
    }


def web(url):
    return url.startswith(('http://', 'https://'))


def display_url(url):
    """Adresse ohne Schema und Schlussschrägstrich: „example.org/anna“ für die Bildunterschrift im Druck."""
    return url.split('://', 1)[-1].rstrip('/')


def future_year(year, today=None):
    """Erscheinungsjahr liegt in der Zukunft (unveröffentlichter Titel)."""
    return bool(year and year > (today or date.today()).year)


def series(base):
    """Serien aus series/<ser-id>/series.yml (Bibliothek) bzw. GHOSTWRITER_SERIES_DIR; in einem Buchordner gibt es sie nicht."""
    root = Path(os.environ.get('GHOSTWRITER_SERIES_DIR') or (Path(base) / SERIES_DIR))
    out = []
    if not root.is_dir():
        return out
    for path in sorted(root.glob('*/series.yml')):
        data = load_yaml(path)
        if isinstance(data, dict) and data.get('title'):
            out.append(data)
    return out
