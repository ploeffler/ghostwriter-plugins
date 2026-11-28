#!/usr/bin/env python3
"""Hüllen eines Plugins zur Vorschau erzeugen (ghostwriter-plugins#2).

Die Hüllen entstehen im Buch beim Einschalten (`python scripts/plugins.py wrappers` im Kern);
hier lässt sich ansehen, was daraus wird. Dieselbe Erzeugung wie im Kern, kein eigener Code.

  python scripts/build_wrappers.py plugins/hello [--core <ordner>]
"""
import argparse
import sys

import check_plugins


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('folder')
    ap.add_argument('--core')
    a = ap.parse_args(argv)
    errors = check_plugins.check([a.folder], a.core)
    problems = [e for es in errors.values() for e in es]
    if problems:
        print('\n'.join(problems), file=sys.stderr)
        return 1
    sys.stdout.write(check_plugins.skill(a.folder, a.core))
    return 0


if __name__ == '__main__':
    sys.exit(main())
