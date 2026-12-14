#!/usr/bin/env python3
"""GPX 1.1 je Kapitel aus den Orten der Guide-Einheiten (Q228, #1168).

JSON auf stdin (wie bei Plugin-Exporten üblich):
``{"export": "gpx", "plugin": "guide", "fields": {...}, "book": "<pfad>"}``

JSON auf stdout: ``{"note": "...", "files": [{"path": "kapitel-....gpx", "content": "..."}]}``

Nur bestätigte Positionen (``position.source: confirmed``) werden ausgegeben,
die Reihenfolge folgt dem Buch (Ortsverweise ``[](ort:pl-…)`` je Kapitel).
``fields.geojson: true`` schreibt zusätzlich eine GeoJSON-Datei je Kapitel.
Der Kern legt die Dateien unter ``exports/guide/`` ab, nie im Manuskript.
"""
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from koordinaten import to_text  # noqa: E402

GPX_NS = "http://www.topografix.com/GPX/1/1"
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
    position = (place or {}).get("position")
    if not isinstance(position, dict) or position.get("source") != "confirmed":
        return None
    try:
        lat, lon = float(position["lat"]), float(position["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    return lat, lon


def unit_places(book):
    """{Ort-ID: (Einheit, Ort)} für Einheiten mit Ortsangabe."""
    data = read_yaml(book / "plugins" / "guide" / "einheiten.yml")
    units = data.get("einheiten") if isinstance(data, dict) else None
    places = {p.get("id"): p for p in (read_yaml(book / "story" / "places.yml").get("places") or [])
              if isinstance(p, dict) and p.get("id")}
    out = {}
    for unit in units if isinstance(units, list) else []:
        if not isinstance(unit, dict):
            continue
        place_id = text(unit.get("ort"))
        if place_id and place_id in places and place_id not in out:
            out[place_id] = (unit, places[place_id])
    return out


def chapters(book, config):
    """[(Dateiname-Teil, Titel, [(Ort-ID, Einheit, Ort)])] in Buchreihenfolge."""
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
            slug = _slug(chapter.get("id")) or f"kapitel-{number}"
            title = text(chapter.get("title")) or text(chapter.get("id")) or f"Kapitel {number}"
            result.append((slug, title, waypoints))
    if not result and not (structure.get("chapters") or []):
        waypoints = [(place_id, unit, place) for place_id, (unit, place) in units.items() if confirmed(place)]
        if waypoints:
            result.append(("einheiten", "Einheiten", waypoints))
            seen_units.update(place_id for place_id, _, _ in waypoints)
    return result, seen_units, units


def _slug(value):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text(value)).strip("-.")


def _number(value):
    return f"{float(value):.6f}".rstrip("0").rstrip(".")


def gpx_text(title, waypoints, book_title):
    ET.register_namespace("", GPX_NS)
    root = ET.Element(f"{{{GPX_NS}}}gpx", {"version": "1.1", "creator": "GhostWriter guide"})
    metadata = ET.SubElement(root, f"{{{GPX_NS}}}metadata")
    ET.SubElement(metadata, f"{{{GPX_NS}}}name").text = title
    description = "Nicht zur Navigation. Nur bestätigte Positionen."
    if book_title:
        description = f"{book_title}. {description}"
    ET.SubElement(metadata, f"{{{GPX_NS}}}desc").text = description
    for place_id, unit, place in waypoints:
        lat, lon = confirmed(place)
        point = ET.SubElement(root, f"{{{GPX_NS}}}wpt", {"lat": _number(lat), "lon": _number(lon)})
        ET.SubElement(point, f"{{{GPX_NS}}}name").text = text(unit.get("titel")) or text(place.get("name")) or place_id
        shown = text(unit.get("koordinate")) or to_text(lat, lon)
        where = text(place.get("name"))
        ET.SubElement(point, f"{{{GPX_NS}}}desc").text = f"{where}: {shown}" if where else shown
    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def geojson_text(title, waypoints):
    features = []
    for place_id, unit, place in waypoints:
        lat, lon = confirmed(place)
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {
                "name": text(unit.get("titel")) or text(place.get("name")) or place_id,
                "chapter": title,
                "coordinate": text(unit.get("koordinate")) or to_text(lat, lon),
            },
        })
    return json.dumps({"type": "FeatureCollection", "name": title, "features": features},
                      ensure_ascii=False, indent=2) + "\n"


def run(book, fields):
    config = read_yaml(book / "ghostwriter.yml")
    book_title = text((config.get("project") or {}).get("title"))
    groups, used, units = chapters(book, config)
    want = text(fields.get("format")).lower()
    geojson = bool(fields.get("geojson")) or want in ("geojson", "both")
    gpx = want not in ("geojson",)
    files = []
    names = set()
    for slug, title, waypoints in groups:
        name = slug
        counter = 2
        while name in names:
            name, counter = f"{slug}-{counter}", counter + 1
        names.add(name)
        if gpx:
            files.append({"path": f"kapitel-{name}.gpx", "content": gpx_text(title, waypoints, book_title)})
        if geojson:
            files.append({"path": f"kapitel-{name}.geojson", "content": geojson_text(title, waypoints)})
    skipped = sum(1 for place_id, (_, place) in units.items() if place_id not in used and not confirmed(place))
    points = sum(len(group[2]) for group in groups)
    note = f"{len(groups)} Kapitel, {points} {'Wegpunkt' if points == 1 else 'Wegpunkte'}, nur bestätigte Positionen."
    if skipped:
        note += f" {skipped} {'Ort' if skipped == 1 else 'Orte'} ohne Bestätigung ausgelassen."
    if not groups:
        note = "Keine Einheiten mit bestätigter Position gefunden; keine Dateien geschrieben."
    return {"note": note, "files": files}


def main():
    try:
        payload = json.load(sys.stdin)
    except (ValueError, TypeError):
        payload = {}
    book = Path(payload.get("book") or ".")
    fields = payload.get("fields") if isinstance(payload.get("fields"), dict) else {}
    json.dump(run(book, fields), sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
