#!/usr/bin/env python3
"""Plugin figuren: Stammbaum und Beziehungsnetz (#645, #1500).

Dünne Hülle um das Kernskript `scripts/family_tree.py` des Buchs. Es liest nur
`characters/` und `story/chronology.yml`, zeichnet SVG oder PNG und ändert nichts
im Buch; `--image` legt ein PNG als Entwurfsbild in einen Vor- oder Nachsatz.

Aufruf:
  python stammbaum.py <buch> [--view tree|network] [--format svg|png] [--out datei]
  python stammbaum.py <buch> --view network --chapter ch-… --from 1944 --to 1945 --text
  python stammbaum.py <buch> --view network --format png --image mat-nachwort --caption "Beziehungen"

Ohne Buchargument gilt `GW_BOOK` (setzt der Kern, wenn er ein Plugin-Skript aufruft).
Fehlt das Kernskript, sagt das Plugin es und arbeitet nicht mit einer eigenen Kopie.
"""
import argparse
import importlib.util
import os
import sys
from pathlib import Path


def core_script(book):
    return Path(book) / 'scripts' / 'family_tree.py'


def load_core(book):
    path = core_script(book)
    if not path.is_file():
        raise SystemExit(f'Kernskript fehlt: {path} (GhostWriter ab 1.9.29 nötig)')
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location('family_tree', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv=None):
    ap = argparse.ArgumentParser(description='Stammbaum und Beziehungsnetz (Plugin figuren).')
    ap.add_argument('buch', nargs='?', default=os.environ.get('GW_BOOK') or '',
                    help='Projektordner des Buchs (sonst GW_BOOK)')
    ap.add_argument('--view', choices=['tree', 'network'], default='tree')
    ap.add_argument('--format', choices=['svg', 'png'], default='svg')
    ap.add_argument('--out')
    ap.add_argument('--chapter')
    ap.add_argument('--from', dest='date_from')
    ap.add_argument('--to', dest='date_to')
    ap.add_argument('--text', action='store_true')
    ap.add_argument('--image', metavar='MAT-ID')
    ap.add_argument('--caption', default='')
    a = ap.parse_args(argv)
    if not a.buch:
        raise SystemExit('Buchordner fehlt: <buch> angeben oder GW_BOOK setzen.')
    book = Path(a.buch).resolve()
    if not (book / 'ghostwriter.yml').is_file():
        raise SystemExit(f'{book} ist kein Projektordner (ghostwriter.yml fehlt).')
    module = load_core(book)
    args = [str(book), '--view', a.view, '--format', a.format]
    for name, value in (('--out', a.out), ('--chapter', a.chapter), ('--from', a.date_from),
                        ('--to', a.date_to), ('--image', a.image), ('--caption', a.caption)):
        if value not in (None, ''):
            args += [name, value]
    if a.text:
        args.append('--text')
    return module.main(args)


if __name__ == '__main__':
    raise SystemExit(main())
