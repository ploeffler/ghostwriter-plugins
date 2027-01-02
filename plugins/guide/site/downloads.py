#!/usr/bin/env python3
"""Einklinkstelle „Download“ des Plugins guide (#829 im Kern, ghostwriter-plugins#1).

Der Kern baut die Website aus einer Kopie des Buchs; darin liegt, was ``scripts/gpx.py`` als
``exports/guide/kapitel-*.gpx`` abgelegt hat. Dieses Skript nennt nur Dateien, die dort schon stehen —
es rechnet nichts nach und schreibt nichts. Erzeugt wird der Export vorher, z. B. mit
``python scripts/plugins.py export guide/gpx <buch>``.

JSON auf stdin: ``{"site": "downloads", "plugin": "guide", "language": "de", "root": "<buch>"}``
JSON auf stdout: ``{"files": [{"path": "kapitel-02.gpx", "label": "GPX · Vor Ort", "description": "..."}]}``
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from guide_data import read_yaml, slug, text  # noqa: E402

PATTERNS = (("kapitel-*.gpx", "GPX"), ("kapitel-*.geojson", "GeoJSON"))
LABELS = {"de": {"description": "Nur bestätigte Positionen"},
          "en": {"description": "Confirmed positions only"}}


def chapter_titles(root):
    """{Dateiname-Teil des Exports: Kapiteltitel}; der GPX-Export benennt nach ``kapitel-<id>``."""
    config = read_yaml(Path(root) / "ghostwriter.yml")
    titles = {}
    for chapter in (config.get("structure") or {}).get("chapters") or []:
        if isinstance(chapter, dict):
            name = slug(chapter.get("id"))
            if name and text(chapter.get("title")):
                titles[name] = text(chapter.get("title"))
    return titles


def run(root, payload):
    language = str(payload.get("language") or "de")
    labels = LABELS.get(language, LABELS["de"])
    folder = Path(root) / "exports" / "guide"
    titles = chapter_titles(root)
    files = []
    for pattern, name in PATTERNS:
        for path in sorted(folder.glob(pattern)):
            stem = path.stem[len("kapitel-"):] if path.stem.startswith("kapitel-") else path.stem
            files.append({"path": path.name, "label": f"{name} · {titles.get(stem) or stem}",
                          "description": labels["description"]})
    return {"files": files}


def main():
    try:
        payload = json.load(sys.stdin)
    except (ValueError, TypeError):
        payload = {}
    json.dump(run(payload.get("root") or ".", payload), sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
