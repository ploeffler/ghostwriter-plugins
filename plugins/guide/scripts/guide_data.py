#!/usr/bin/env python3
"""Gemeinsame Lesehilfen für Guide-Daten (Q228/Q229, #1168/#1169).

Liest nur: `story/places.yml`, `plugins/guide/einheiten.yml` und die Kapitel aus
`ghostwriter.yml`. Keine Netz- oder Schreibzugriffe.
"""
import math
import re
from pathlib import Path

import yaml

REF = re.compile(r"\[\]\(ort:([^)\s]+)\)")
CODE = re.compile(r"(?s)```.*?```|~~~.*?~~~|`[^`\n]*`|<!--.*?-->")


def read_yaml(path):
    if not path.is_file():
        return {}
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def text(value):
    return str(value or "").strip()


def refs(markdown):
    """Ortsverweise ohne Code und Kommentare, in Reihenfolge des Textes."""
    masked = CODE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), markdown or "")
    return [m.group(1) for m in REF.finditer(masked)]


def confirmed(place):
    """(lat, lon) einer bestätigten Position, sonst None."""
    position = (place or {}).get("position")
    if not isinstance(position, dict) or position.get("source") != "confirmed":
        return None
    if any(isinstance(position.get(key), bool) for key in ("lat", "lon")):
        return None
    try:
        lat, lon = float(position["lat"]), float(position["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def unit_places(book):
    """{Ort-ID: (Einheit, Ort)} für Einheiten mit Ortsangabe."""
    data = read_yaml(Path(book) / "plugins" / "guide" / "einheiten.yml")
    units = data.get("einheiten") if isinstance(data, dict) else None
    places = {p.get("id"): p for p in (read_yaml(Path(book) / "story" / "places.yml").get("places") or [])
              if isinstance(p, dict) and p.get("id")}
    out = {}
    for unit in units if isinstance(units, list) else []:
        if not isinstance(unit, dict):
            continue
        place_id = text(unit.get("ort"))
        if place_id and place_id in places and place_id not in out:
            out[place_id] = (unit, places[place_id])
    return out


def slug(value):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text(value)).strip("-.")


def chapters(book, config):
    """[(Dateiname-Teil, Titel, [(Ort-ID, Einheit, Ort)])] in Buchreihenfolge."""
    book = Path(book)
    units = unit_places(book)
    structure = config.get("structure") or {}
    result, seen_units = [], set()
    for number, chapter in enumerate(structure.get("chapters") or [], 1):
        if not isinstance(chapter, dict):
            continue
        waypoints, seen = [], set()
        for section in chapter.get("sections") or []:
            path = book / text((section or {}).get("path"))
            if not path.is_file():
                continue
            for place_id in refs(path.read_text(encoding="utf-8")):
                if place_id in seen or place_id not in units:
                    continue
                unit, place = units[place_id]
                if not confirmed(place):
                    continue
                seen.add(place_id)
                seen_units.add(place_id)
                waypoints.append((place_id, unit, place))
        if waypoints:
            name = slug(chapter.get("id")) or f"kapitel-{number}"
            title = text(chapter.get("title")) or text(chapter.get("id")) or f"Kapitel {number}"
            result.append((name, title, waypoints))
    if not result and not (structure.get("chapters") or []):
        waypoints = [(place_id, unit, place) for place_id, (unit, place) in units.items() if confirmed(place)]
        if waypoints:
            result.append(("einheiten", "Einheiten", waypoints))
            seen_units.update(place_id for place_id, _, _ in waypoints)
    return result, seen_units, units
