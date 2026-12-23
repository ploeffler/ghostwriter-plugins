#!/usr/bin/env python3
"""Sammelband: Verweise auf Kapitel und Abschnitte mehrerer Bücher (#1579, Stufe 1).

Ein Sammelband liegt auf der Bibliotheksebene als `plugins/sammelband/<slug>.yml` auf dem
Standard-Branch. Er hat keinen eigenen Manuskripttext: `parts` verweist in eigener Reihenfolge
auf Kapitel und Abschnitte der Bücher (`buch/<slug>` oder ein Ordner mit `ghostwriter.yml`).

  python scripts/sammelband.py list [--library PFAD] [--json]
  python scripts/sammelband.py resolve <slug|datei> [--library PFAD] [--text] [--json]
  python scripts/sammelband.py check [--library PFAD] [--json]

`resolve` liest die Verweise beim Lesen auf: Titel, Reihenfolge und, mit `--text`, der aktuelle
Manuskripttext aus den Quellbüchern. Es wird nichts kopiert. `check` meldet kaputte Verweise
(Buch, Kapitel oder Abschnitt fehlt, Abschnittsdatei fehlt, Eintrag doppelt).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml

DATA = Path('plugins') / 'sammelband'
SOURCES = ('latest', 'edition')
BAND_KEYS = ('slug', 'title', 'subtitle', 'isbn', 'volume', 'source', 'parts', 'matter', 'note')


def git(root, *args):
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True)


def library_root(start='.'):
    """Bibliotheksordner: der nächste Ordner mit .git oder ghostwriter-manifest.yml."""
    path = Path(start or '.').resolve()
    for candidate in (path, *path.parents):
        if (candidate / '.git').exists() or (candidate / 'ghostwriter-manifest.yml').is_file():
            return candidate
    return path


def band_files(root):
    folder = Path(root) / DATA
    return sorted(p for p in folder.glob('*.yml') if p.is_file()) if folder.is_dir() else []


def read_band(path):
    data = yaml.safe_load(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('kein YAML-Mapping')
    data['_path'] = Path(path)
    data['_slug'] = str(data.get('slug') or Path(path).stem)
    return data


class Book:
    """Ein Quellbuch: Ordner mit ghostwriter.yml oder Branch der Bibliothek (nie ausgecheckt nötig)."""

    def __init__(self, root, ref):
        self.root = Path(root)
        self.ref = str(ref or '').strip()
        self.folder = None
        self.branch = None
        self.config = {}
        names = [self.ref]
        if self.ref.startswith('buch/'):
            names.append(self.ref.split('/', 1)[1])
        for name in names:
            if not name:
                continue
            for candidate in (self.root / name, self.root / 'books' / name, self.root / 'buch' / name):
                if candidate.is_dir() and (candidate / 'ghostwriter.yml').is_file():
                    self.folder = candidate.resolve()
                    self.config = yaml.safe_load((self.folder / 'ghostwriter.yml').read_text(encoding='utf-8')) or {}
                    return
        for name in names:
            for ref in (name, f'refs/heads/{name}', f'origin/{name}', f'refs/remotes/origin/{name}'):
                shown = git(self.root, 'show', f'{ref}:ghostwriter.yml')
                if shown.returncode == 0:
                    self.branch = ref
                    self.config = yaml.safe_load(shown.stdout) or {}
                    return

    def found(self):
        return bool(self.folder or self.branch)

    def exists(self, rel):
        if self.folder:
            return (self.folder / rel).is_file()
        return git(self.root, 'cat-file', '-e', f'{self.branch}:{rel}').returncode == 0

    def read(self, rel):
        if self.folder:
            return (self.folder / rel).read_text(encoding='utf-8')
        shown = git(self.root, 'show', f'{self.branch}:{rel}')
        if shown.returncode != 0:
            raise OSError(f'git show {self.branch}:{rel}')
        return shown.stdout


def find_chapter(config, key):
    chapters = (config.get('structure') or {}).get('chapters') or []
    key = str(key).strip()
    for number, chapter in enumerate(chapters, start=1):
        names = {str(chapter.get('id') or ''), str(number), f'{number:02d}', f'{number:03d}'}
        path = str(chapter.get('path') or '')
        if path:
            names.add(path.rstrip('/').rsplit('/', 1)[-1])
        if key in names:
            return number, chapter
    return None, None


def find_section(chapter, key):
    key = str(key).strip()
    for number, section in enumerate(chapter.get('sections') or [], start=1):
        names = {str(section.get('id') or ''), str(number), f'{number:02d}'}
        path = str(section.get('path') or '')
        if path:
            names.add(Path(path).stem)
        if key in names:
            return number, section
    return None, None


def chapter_title(chapter):
    return str(chapter.get('title') or chapter.get('id') or '')


def part_label(where, number):
    return f'{where}: Teil {number}'


def resolve_part(root, part, where, number):
    """Ein Teil des Sammelbands: {'book', 'chapter', 'sections'} gegen das Quellbuch auflösen."""
    label = part_label(where, number)
    if not isinstance(part, dict):
        return None, [f'{label}: Eintrag ist kein Mapping mit book und chapter']
    errors = []
    ref = str(part.get('book') or '').strip()
    key = str(part.get('chapter') or '').strip()
    if not ref:
        errors.append(f'{label}: book fehlt')
    if not key:
        errors.append(f'{label}: chapter fehlt')
    if errors:
        return None, errors
    book = Book(root, ref)
    if not book.found():
        return None, [f'{label}: Buch „{ref}“ nicht gefunden (kein Ordner mit ghostwriter.yml, kein Branch)']
    chapter_number, chapter = find_chapter(book.config, key)
    if chapter is None:
        return None, [f'{label}: Kapitel „{key}“ fehlt in „{ref}“']
    wanted = part.get('sections')
    if wanted in (None, []):
        selected = list(enumerate(chapter.get('sections') or [], start=1))
    elif not isinstance(wanted, list):
        return None, [f'{label}: sections ist keine Liste']
    else:
        selected = []
        for wanted_key in wanted:
            section_number, section = find_section(chapter, wanted_key)
            if section is None:
                errors.append(f'{label}: Abschnitt „{wanted_key}“ fehlt in Kapitel „{chapter_title(chapter)}“ von „{ref}“')
            else:
                selected.append((section_number, section))
    sections = []
    for section_number, section in selected:
        rel = str(section.get('path') or '').strip()
        entry = {
            'id': str(section.get('id') or ''),
            'number': section_number,
            'title': str(section.get('title') or ''),
            'path': rel,
        }
        if not rel:
            errors.append(f'{label}: Abschnitt „{entry["id"] or section_number}“ hat keinen Pfad in „{ref}“')
        elif not book.exists(rel):
            errors.append(f'{label}: Abschnittsdatei „{rel}“ fehlt in „{ref}“')
        sections.append(entry)
    if not sections and not errors:
        errors.append(f'{label}: Kapitel „{chapter_title(chapter)}“ in „{ref}“ hat keine Abschnitte')
    result = {
        'book': ref,
        'book_title': str(((book.config.get('project') or {}).get('title')) or ''),
        'title': str(part.get('title') or chapter_title(chapter)),
        'chapter': {'id': str(chapter.get('id') or ''), 'number': chapter_number, 'title': chapter_title(chapter)},
        'sections': sections,
        '_book': book,
    }
    return result, errors


def resolve(root, band, with_text=False):
    """Sammelband auflösen: Metadaten, Reihenfolge und auf Wunsch den aktuellen Quelltext."""
    where = band['_path'].name
    parts, errors = [], []
    for number, part in enumerate(band.get('parts') or [], start=1):
        resolved, part_errors = resolve_part(root, part, where, number)
        errors += part_errors
        if resolved:
            if with_text:
                for section in resolved['sections']:
                    try:
                        section['text'] = manuscript(resolved['_book'].read(section['path']))
                    except OSError:
                        section['text'] = ''
            resolved.pop('_book')
            parts.append(resolved)
    data = {
        'slug': band['_slug'],
        'title': str(band.get('title') or ''),
        'subtitle': str(band.get('subtitle') or ''),
        'isbn': str(band.get('isbn') or ''),
        'source': str(band.get('source') or 'latest'),
        'file': where,
        'parts': parts,
    }
    return data, errors


def manuscript(text):
    """Abschnittstext ohne YAML-Kopf."""
    text = text or ''
    if text.startswith('---'):
        end = text.find('\n---', 3)
        if end != -1:
            start = text.find('\n', end + 4)
            text = text[start + 1:] if start != -1 else ''
    return text.strip('\n')


def as_text(data):
    """Sammelband als Markdown in eigener Reihenfolge; jeder Teil nennt sein Quellbuch."""
    lines = [f'# {data["title"] or data["slug"]}']
    if data['subtitle']:
        lines += ['', f'*{data["subtitle"]}*']
    for part in data['parts']:
        lines += ['', f'## {part["title"]}', '', f'Aus: {part["book"]}']
        for section in part['sections']:
            if section['title']:
                lines += ['', f'### {section["title"]}']
            lines += ['', section.get('text', '').strip('\n')]
    return '\n'.join(lines).strip('\n') + '\n'


def problems(root):
    """Kaputte Verweise und Formatfehler aller Sammelbände: (errors, hints)."""
    root = Path(root)
    errors, hints = [], []
    seen = {}
    for path in band_files(root):
        rel = path.relative_to(root).as_posix()
        try:
            band = read_band(path)
        except (yaml.YAMLError, ValueError, OSError) as error:
            errors.append(f'{rel}: nicht lesbar ({error.__class__.__name__})')
            continue
        for key in band:
            if key not in BAND_KEYS and not key.startswith('_'):
                hints.append(f'{rel}: unbekannter Schlüssel „{key}“ (wird ignoriert)')
        slug = band['_slug']
        if slug in seen:
            errors.append(f'{rel}: slug „{slug}“ schon in {seen[slug]}')
        seen[slug] = rel
        if str(band.get('slug') or '') and str(band['slug']) != path.stem:
            errors.append(f'{rel}: slug „{band["slug"]}“ passt nicht zum Dateinamen „{path.stem}“')
        if not str(band.get('title') or '').strip():
            errors.append(f'{rel}: title fehlt')
        source = str(band.get('source') or 'latest')
        if source not in SOURCES:
            errors.append(f'{rel}: source „{source}“ ist unbekannt (latest oder edition)')
        elif source == 'edition':
            hints.append(f'{rel}: source „edition“ wertet erst Stufe 2 aus; gelesen wird der neueste Stand')
        if not str(band.get('isbn') or '').strip():
            hints.append(f'{rel}: isbn noch leer (für die eigene Auflage in Stufe 2)')
        parts = band.get('parts')
        if not isinstance(parts, list) or not parts:
            errors.append(f'{rel}: parts fehlt oder ist leer')
            continue
        data, part_errors = resolve(root, band)
        errors += part_errors
        entries = [f'{part["book"]}:{section["id"] or section["path"]}'
                   for part in data['parts'] for section in part['sections']]
        for entry in sorted({e for e in entries if entries.count(e) > 1}):
            errors.append(f'{rel}: Abschnitt „{entry}“ ist doppelt eingetragen')
    return errors, hints


def load_band(root, key):
    """Sammelband nach slug oder Dateipfad; None, wenn es ihn nicht gibt."""
    path = Path(key)
    if path.is_file():
        return read_band(path)
    for candidate in band_files(root):
        if candidate.stem == key or candidate.name == key:
            return read_band(candidate)
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['list', 'resolve', 'check'])
    ap.add_argument('key', nargs='?', help='slug oder Datei eines Sammelbands (resolve)')
    ap.add_argument('--library', default='.', help='Bibliotheksordner (Vorgabe: der aktuelle)')
    ap.add_argument('--text', action='store_true', help='resolve: den aktuellen Quelltext mit ausgeben')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)
    root = library_root(args.library)

    if args.command == 'list':
        bands = [read_band(p) for p in band_files(root)]
        if args.json:
            print(json.dumps([{'slug': b['_slug'], 'title': str(b.get('title') or ''),
                               'parts': len(b.get('parts') or [])} for b in bands], ensure_ascii=False, indent=2))
        else:
            print('\n'.join(sorted(b['_slug'] for b in bands)) or 'Keine Sammelbände.')
        return 0

    if args.command == 'check':
        errors, hints = problems(root)
        if args.json:
            print(json.dumps({'errors': errors, 'hints': hints}, ensure_ascii=False, indent=2))
        else:
            for line in errors:
                print(f'✗ {line}')
            for line in hints:
                print(f'· {line}')
            print(f'{len(errors)} Fehler, {len(hints)} Hinweise')
        return 1 if errors else 0

    if not args.key:
        ap.error('resolve braucht einen slug oder eine Datei')
    band = load_band(root, args.key)
    if band is None:
        print(f'Sammelband „{args.key}“ nicht gefunden in {DATA}', file=sys.stderr)
        return 1
    data, errors = resolve(root, band, with_text=args.text)
    if errors:
        for line in errors:
            print(f'✗ {line}', file=sys.stderr)
        return 1
    print(json.dumps(data, ensure_ascii=False, indent=2) if args.json else as_text(data), end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
