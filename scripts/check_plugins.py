#!/usr/bin/env python3
"""Plugins nach dem Format des Kerns prüfen (ghostwriter-plugins#2).

Das Format (Schema `schemas/plugin.schema.json`, Prüfung `scripts/plugins.py`) gehört dem
Kern ploeffler/GhostWriter und steht dort an genau einer Stelle. Dieses Skript ruft sie auf.
Den Kern findet es über `--core <ordner>`, die Umgebungsvariable GHOSTWRITER_CORE oder
einen Nachbarordner `../GhostWriter` bzw. `../ghostwriter`.

  python scripts/check_plugins.py                      # alle Plugins unter plugins/
  python scripts/check_plugins.py plugins/hello ...    # einzelne Plugins
  python scripts/check_plugins.py --skill plugins/hello   # erzeugte Hülle zur Vorschau
"""
import argparse
import importlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_core = None


def core_dir(explicit=None):
    candidates = [explicit, os.environ.get('GHOSTWRITER_CORE'), ROOT.parent / 'GhostWriter', ROOT.parent / 'ghostwriter']
    for c in candidates:
        if c and (Path(c) / 'scripts' / 'plugins.py').is_file():
            return Path(c)
    return None


def _load(explicit=None):
    global _core
    if _core is None:
        folder = core_dir(explicit)
        if folder is None:
            raise SystemExit('Kern ploeffler/GhostWriter nicht gefunden (--core, GHOSTWRITER_CORE oder Nachbarordner)')
        sys.path.insert(0, str(folder / 'scripts'))
        _core = importlib.import_module('plugins')
        _core.ROOT = folder
        _core.SCHEMA = folder / 'schemas' / 'plugin.schema.json'
    return _core


def find(paths=None):
    if paths:
        return [Path(p) for p in paths]
    return sorted(p for p in (ROOT / 'plugins').glob('*') if (p / 'plugin.yml').is_file() or p.is_dir())


def check(folders, core=None):
    """{name: [Fehler]} nach der Prüfung des Kerns."""
    kern = _load(core)
    return {Path(f).resolve().name: kern.check(f) for f in folders}


def skill(folder, core=None):
    return _load(core).skill_text(folder)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('folders', nargs='*')
    ap.add_argument('--core')
    ap.add_argument('--skill', action='store_true')
    a = ap.parse_args(argv)
    folders = find(a.folders)
    if a.skill:
        for f in folders:
            sys.stdout.write(skill(f, a.core))
        return 0
    failed = False
    for name, errors in check(folders, a.core).items():
        if errors:
            failed = True
            print(f'✗ {name}: {len(errors)} Fehler')
            for e in errors:
                print(f'  - {e}')
        else:
            print(f'✓ {name}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
