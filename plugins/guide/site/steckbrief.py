#!/usr/bin/env python3
"""Einklinkstelle „Seitenleiste“ des Plugins guide (#829 im Kern, ghostwriter-plugins#1).

JSON auf stdin (Schnittstelle: docs/PLUGINS.md im Kern, „Einklinkstellen auf der Website“):
``{"site": "sidebar", "plugin": "guide", "language": "de", "root": "<buch>", "sections": [...]}``

JSON auf stdout: ``{"items": [{"sections": ["sec-02-02"], "title": "Triest", "rows": [["Position", "..."]]}]}``

Je gezeigter Abschnitt steht ein Steckbrief für jede Einheit, die der Abschnitt über ``[](ort:pl-…)``
nennt; ein Abschnitt ohne Ortsverweis bekommt keinen Block. Die Position erscheint nur zweifach bestätigt
(``position.source: confirmed`` und ``koordinate_bestaetigt: true``), in der Schreibweise des Profils; ist sie
unbestätigt, sagt der Block das und nennt keine Zahl.
Gelesen werden nur ``ghostwriter.yml``, ``story/places.yml`` und ``plugins/guide/einheiten.yml``;
kein Netz, kein Schreiben.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from guide_data import confirmed, read_yaml, refs, text, unit_places  # noqa: E402
from koordinaten import to_text  # noqa: E402

LABELS = {
    "de": {"position": "Position", "funk": "Funkkanal", "liegeplaetze": "Liegeplätze", "tiefen": "Wassertiefen",
           "formalitaeten": "Einklarieren", "stand": "Stand", "unbestaetigt": "nicht bestätigt"},
    "en": {"position": "Position", "funk": "Radio", "liegeplaetze": "Berths", "tiefen": "Water depths",
           "formalitaeten": "Clearance", "stand": "As of", "unbestaetigt": "not confirmed"},
}
FIELDS = (("funkkanal", "funk"), ("liegeplaetze", "liegeplaetze"), ("wassertiefen", "tiefen"),
          ("formalitaeten", "formalitaeten"), ("stand", "stand"))


def _lines(value):
    """Ein Feld, das Text oder Liste sein darf, als ein Satz."""
    if isinstance(value, list):
        return "; ".join(text(item) for item in value if text(item))
    return text(value)


def fact_rows(unit, place, profile, language="de"):
    """[[Bezeichnung, Wert]] des Steckbriefs; leere Felder fallen weg, die Position erscheint nur bestätigt."""
    labels = LABELS.get(language, LABELS["de"])
    # Wie im Druck: der Ort braucht eine bestätigte Position und die Einheit die Bestätigung des Autors (#1825).
    position = confirmed(place) if unit.get("koordinate_bestaetigt") is True else None
    shown = (text(unit.get("koordinate")) or to_text(position[0], position[1], profile=profile)) if position else ""
    rows = [[labels["position"], shown or labels["unbestaetigt"]]]
    for key, label in FIELDS:
        value = _lines(unit.get(key))
        if value:
            rows.append([labels[label], value])
    return rows


def run(root, payload):
    root = Path(root)
    language = text(payload.get("language")) or "de"
    config = read_yaml(root / "ghostwriter.yml")
    profile = text(((config.get("plugins") or {}).get("guide") or {}).get("profile")) or "revier"
    units = unit_places(root)
    shown = {text(section.get("id")) for section in payload.get("sections") or [] if isinstance(section, dict)}
    items = []
    for chapter in (config.get("structure") or {}).get("chapters") or []:
        if not isinstance(chapter, dict):
            continue
        for section in chapter.get("sections") or []:
            section = section if isinstance(section, dict) else {}
            section_id = text(section.get("id"))
            path = root / text(section.get("path"))
            if section_id not in shown or not path.is_file():
                continue
            seen = set()
            for place_id in refs(path.read_text(encoding="utf-8")):
                if place_id in seen or place_id not in units:
                    continue
                seen.add(place_id)
                unit, place = units[place_id]
                items.append({"sections": [section_id],
                              "title": text(unit.get("titel")) or text(place.get("name")) or place_id,
                              "rows": fact_rows(unit, place, profile, language)})
    return {"items": items}


def main():
    try:
        payload = json.load(sys.stdin)
    except (ValueError, TypeError):
        payload = {}
    try:
        result = run(payload.get("root") or ".", payload)
    except OSError as error:
        print(f"guide: {error}", file=sys.stderr)
        return 1
    json.dump(result, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
