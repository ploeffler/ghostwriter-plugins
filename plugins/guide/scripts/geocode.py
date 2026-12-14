#!/usr/bin/env python3
"""Geocoding-Vorschläge aus Ortsnamen (Q229, #1169).

Aufruf:
  python3 geocode.py <buch> [--ort pl-…] [--refresh] [--limit 25]
  python3 geocode.py <buch> --probe
  python3 geocode.py <buch> --apply pl-… [--confirm] [--force]

Vorschläge kommen von Nominatim (`nominatim.openstreetmap.org`) und landen in
`plugins/guide/geocoding.yml` mit `position.source: suggested`. Sie werden nie
gedruckt; erst nach der Bestätigung des Autors steht die Position in
`story/places.yml` mit `position.source: confirmed`. `--apply` zeigt den Block,
mit `--confirm` schreibt es ihn. Kein Manuskripttext wird gesendet.

Ohne `plugins.guide.network: true` im Buch wird nichts gesendet. `--probe`
prüft nur die Erreichbarkeit der Hosts. Nominatim verlangt einen User-Agent,
höchstens eine Abfrage je Sekunde und keine Massenabfragen; `--limit` begrenzt
einen Lauf.
"""
import argparse
import json
import sys
import time
import urllib.parse
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import net  # noqa: E402
from guide_data import read_yaml, text  # noqa: E402

RATE_SECONDS = 1.0
DEFAULT_LIMIT = 25


def _url(name):
    query = urllib.parse.urlencode({"q": name, "format": "jsonv2", "limit": 1, "accept-language": "de"})
    return f"https://{net.HOSTS['geocode'][0]}/search?{query}"


def search(name, fetch=net.fetch):
    """Ersten Nominatim-Treffer als {lat, lon, display_name, type}, sonst None."""
    try:
        result = json.loads(fetch(_url(name)).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise net.NetworkError(f"{net.HOSTS['geocode'][0]}: Antwort ist kein gültiges JSON") from None
    if not isinstance(result, list) or not result:
        return None
    top = result[0]
    try:
        return {"lat": float(top["lat"]), "lon": float(top["lon"]),
                "display_name": text(top.get("display_name")), "type": text(top.get("type"))}
    except (KeyError, TypeError, ValueError):
        return None


def _places(book):
    data = read_yaml(Path(book) / "story" / "places.yml")
    return (data.get("places") if isinstance(data, dict) else []) or []


def _write_geocoding(book, entries):
    path = Path(book) / "plugins" / "guide" / "geocoding.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({"vorschlaege": entries}, allow_unicode=True, sort_keys=False), encoding="utf-8")


def suggestions(book, only=None, refresh=False, limit=DEFAULT_LIMIT, fetch=net.fetch, sleep=time.sleep, today=None):
    """Vorschläge holen und in plugins/guide/geocoding.yml ablegen. Gibt {note, vorschlaege} oder {error}."""
    book = Path(book)
    if not net.approved(book):
        return {"error": net.blocked_message(["geocode"])}
    places = _places(book)
    wanted = set(only or [])
    candidates = []
    for place in places if isinstance(places, list) else []:
        if not isinstance(place, dict) or not place.get("id"):
            continue
        place_id = text(place.get("id"))
        if wanted and place_id not in wanted:
            continue
        position = place.get("position")
        if isinstance(position, dict) and position.get("source") == "confirmed":
            continue
        if isinstance(position, dict) and position.get("source") == "suggested" and not refresh:
            continue
        candidates.append(place)
    if limit:
        candidates = candidates[:limit]
    existing = {e.get("ort"): e for e in (read_yaml(book / "plugins" / "guide" / "geocoding.yml").get("vorschlaege") or [])
                if isinstance(e, dict) and e.get("ort")}
    made, missing = [], []
    for index, place in enumerate(candidates):
        if index:
            sleep(RATE_SECONDS)
        name = text(place.get("name"))
        try:
            hit = search(name, fetch) if name else None
        except net.NetworkError as error:
            return {"error": str(error)}
        if not hit:
            missing.append(text(place.get("id")))
            continue
        entry = {
            "ort": text(place.get("id")),
            "name": name,
            "position": {"lat": round(hit["lat"], 6), "lon": round(hit["lon"], 6), "source": "suggested"},
            "dienst": "nominatim",
            "abgefragt": (today or date.today()).isoformat(),
            "treffer": 1,
            "note": "Vorschlag aus dem Ortsnamen; vor dem Druck bestätigen.",
        }
        existing[entry["ort"]] = entry
        made.append(entry)
    if made or existing:
        _write_geocoding(book, list(existing.values()))
    note = f"{len(made)} Vorschläge als suggested gespeichert; sie werden nicht gedruckt."
    if missing:
        note += f" Kein Treffer: {', '.join(missing)}."
    if not made:
        note = "Keine neuen Vorschläge; nichts geändert." if not candidates else "Kein Treffer; nichts geändert."
    return {"note": note, "vorschlaege": made, "missing": missing}


def apply(book, place_id, confirm=False, force=False):
    """Einen Vorschlag nach story/places.yml übernehmen; ohne confirm nur zeigen."""
    book = Path(book)
    entries = [e for e in (read_yaml(book / "plugins" / "guide" / "geocoding.yml").get("vorschlaege") or [])
               if isinstance(e, dict) and e.get("ort") == place_id]
    if not entries:
        return {"error": f"Kein Geocoding-Vorschlag für {place_id}."}
    entry = entries[0]
    path = book / "story" / "places.yml"
    data = read_yaml(path)
    places = data.get("places") if isinstance(data, dict) else []
    place = next((p for p in places if isinstance(p, dict) and p.get("id") == place_id), None)
    if place is None:
        return {"error": f"Ort {place_id} fehlt in story/places.yml."}
    current = place.get("position") if isinstance(place.get("position"), dict) else {}
    if current.get("source") == "confirmed" and not force:
        return {"error": f"{place_id} hat bereits eine bestätigte Position; nur mit --force ersetzen."}
    position = {"lat": entry["position"]["lat"], "lon": entry["position"]["lon"], "source": "confirmed",
                "note": "Vom Autor bestätigt (Geocoding-Vorschlag)."}
    block = yaml.safe_dump({"position": position}, allow_unicode=True, sort_keys=False).strip()
    if not confirm:
        return {"note": f"Trockenlauf für {place_id}; nichts geändert. Mit --confirm übernehmen.", "block": block}
    place["position"] = position
    path.write_text(yaml.safe_dump({"places": places}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    remaining = [e for e in (read_yaml(book / "plugins" / "guide" / "geocoding.yml").get("vorschlaege") or [])
                 if isinstance(e, dict) and e.get("ort") != place_id]
    _write_geocoding(book, remaining)
    return {"note": f"{place_id} als bestätigt übernommen; der Vorschlag ist entfernt.", "position": position}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("book")
    ap.add_argument("--ort", action="append", default=[], help="nur diesen Ort (mehrfach möglich)")
    ap.add_argument("--refresh", action="store_true", help="auch vorhandene Vorschläge neu abfragen")
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="höchstens so viele Abfragen (0 = alle)")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--apply", metavar="ORT")
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if a.probe:
        results = net.probe_all()
        for kind, ok, message in results:
            print(("✓ " if ok else "✗ ") + message)
        if not all(ok for _, ok, _ in results):
            print(net.blocked_message(), file=sys.stderr)
            return 2
        return 0
    if a.apply:
        result = apply(a.book, a.apply, a.confirm, a.force)
    else:
        result = suggestions(a.book, a.ort, a.refresh, a.limit)
    if result.get("error"):
        print(f"Fehler: {result['error']}", file=sys.stderr)
        return 2
    print(result.get("note", ""))
    for entry in result.get("vorschlaege") or []:
        print(f"- {entry['ort']}: {entry['position']['lat']}, {entry['position']['lon']} (suggested)")
    if result.get("block"):
        print(result["block"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
