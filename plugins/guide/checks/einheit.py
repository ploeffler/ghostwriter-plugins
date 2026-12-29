#!/usr/bin/env python3
"""Prüfung für Guide-Einheiten und Pläne (Q227, #1167; Einstufung #1944).

Liest JSON auf stdin: {"check": "einheit", "scope": "project|edition", "book": "<pfad>"}.
Gibt JSON {"errors": [...], "hints": [...]} auf stdout. Nur Texte, keine Dateiänderung.

Mit `scope: project` (laufende Prüfung, Einspielen in ein Bestandsbuch) sind fehlende oder
unvollständige Einheiten, Positionen, Quellen, Lizenzen und der Impressums-Hinweis Hinweise.
Mit `scope: edition` (vor einer Auflage) sind sie Fehler. Ein KI-erzeugtes Bild als `plan` oder
`karte` bleibt in beiden Umfängen ein Fehler; zulässig ist allein die Art `skizze`.
"""
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from guide_data import confirmed
from koordinaten import from_text

NOTICE = "nicht zur Navigation"
COORD = re.compile(r"^\s*\d{1,3}\s*°\s*\d{1,2}(?:[,.]\d+)?\s*′\s*[NS]\s+\d{1,3}\s*°\s*\d{1,2}(?:[,.]\d+)?\s*′\s*[EW]\s*$")
REF = re.compile(r"\[\]\(ort:([^)\s]+)\)")
CODE = re.compile(r"(?s)```.*?```|~~~.*?~~~|`[^`\n]*`|<!--.*?-->")
ART_NAMES = {"plan": "Plan", "karte": "Karte", "skizze": "Skizze"}
ART_FILES = {"plan": "Plandatei", "karte": "Kartendatei", "skizze": "Bilddatei"}


def refs(markdown):
    """[(Ort-ID, Zeile)] der Ortsverweise im Text, ohne Code und Kommentare."""
    masked = CODE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), markdown or "")
    return [(m.group(1), masked.count("\n", 0, m.start()) + 1) for m in REF.finditer(masked)]


def position_confirmed(place):
    return confirmed(place) is not None


def read_yaml(path):
    if not path.is_file():
        return {}
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def text(value):
    return str(value or "").strip()


def main():
    try:
        payload = json.load(sys.stdin)
    except (ValueError, TypeError):
        payload = {}
    book = Path(payload.get("book") or ".")
    edition = (payload.get("scope") or "project") == "edition"
    errors, hints = [], []

    def finding(message):
        """Fehlende oder unvollständige Angabe: vor einer Auflage Fehler, sonst Hinweis (#1944)."""
        (errors if edition else hints).append(message)

    config = read_yaml(book / "ghostwriter.yml")
    plugins_cfg = config.get("plugins") if isinstance(config.get("plugins"), dict) else {}
    guide = plugins_cfg.get("guide") if isinstance(plugins_cfg.get("guide"), dict) else {}
    notice_declared = guide.get("bildhinweis") is True
    places = {p.get("id"): p for p in (read_yaml(book / "story" / "places.yml").get("places") or [])
              if isinstance(p, dict) and p.get("id")}

    units_data = read_yaml(book / "plugins" / "guide" / "einheiten.yml")
    units = units_data.get("einheiten") if isinstance(units_data, dict) else None
    profile = guide.get("profile", "revier")
    profile_data = read_yaml(Path(__file__).resolve().parents[1] / "schemas" / "profil-revier.yml")
    required_fields = {key: value for key, value in profile_data.get("fields", {}).items()
                       if value.get("required")} if profile == "revier" else {}
    unconfirmed = set()
    if units is None:
        finding("Keine plugins/guide/einheiten.yml gefunden; Einheiten können nicht geprüft werden.")
    elif not isinstance(units, list) or not units:
        finding("plugins/guide/einheiten.yml enthält keine Einheiten.")
    else:
        for number, unit in enumerate(units, 1):
            if not isinstance(unit, dict):
                finding(f"Einheit {number}: Eintrag ist kein Objekt.")
                continue
            label = text(unit.get("titel")) or f"Einheit {number}"
            for key, field in required_fields.items():
                if not unit.get(key) or not text(unit.get(key)):
                    finding(f"{label}: Pflichtangabe „{field['label']['de']}“ fehlt ({key}).")
            place_id = text(unit.get("ort"))
            if not place_id:
                finding(f"{label}: Ort fehlt.")
            elif place_id not in places:
                finding(f"{label}: Ort „{place_id}“ fehlt in story/places.yml.")
            else:
                if not position_confirmed(places[place_id]):
                    unconfirmed.add(place_id)
                    finding(f"{label}: Position von „{place_id}“ ist nicht bestätigt oder ungültig (gültige WGS84-Werte und position.source: confirmed erforderlich).")
            coord = text(unit.get("koordinate"))
            if not coord:
                finding(f"{label}: Koordinate fehlt.")
            elif not COORD.fullmatch(coord):
                finding(f"{label}: Koordinate „{coord}“ ist nicht in Seekarten-Schreibweise (z. B. 45°38,6′ N 013°45,5′ E).")
            else:
                try:
                    from_text(coord)
                except ValueError:
                    finding(f"{label}: Koordinate liegt außerhalb gültiger WGS84-Grad-/Minutengrenzen.")
            if unit.get("koordinate_bestaetigt") is not True:
                finding(f"{label}: Koordinate ist nicht als bestätigt markiert (koordinate_bestaetigt: true).")

    for filename, key in (("plaene.yml", "plaene"), ("karten.yml", "karten")):
        data = read_yaml(book / "plugins" / "guide" / filename)
        entries = data.get(key) if isinstance(data, dict) else None
        if entries is None:
            continue
        if not isinstance(entries, list):
            finding(f"plugins/guide/{filename}: „{key}“ muss eine Liste sein.")
            continue
        default_art = "karte" if filename == "karten.yml" else "plan"
        for number, plan in enumerate(entries, 1):
            if not isinstance(plan, dict):
                finding(f"Plan {number}: Eintrag ist kein Objekt.")
                continue
            art = text(plan.get("art")).lower() or default_art
            label = text(plan.get("titel")) or text(plan.get("id")) or f"{ART_NAMES.get(art, 'Plan')} {number}"
            if art not in ART_NAMES:
                finding(f"{label}: „art“ muss plan, karte oder skizze sein.")
                art = "plan"
            if plan.get("ai_generated") is True and art != "skizze":
                errors.append(f"{label}: KI-erzeugte Pläne und Karten sind nicht erlaubt (ai_generated: true); "
                              "KI-Bilder nur als art: skizze.")
            if art != "skizze":   # eine Skizze hat keine fremde Karte als Quelle und keine Lizenz daran
                if not text(plan.get("quelle")):
                    finding(f"{label}: Quelle fehlt.")
                if not (text(plan.get("lizenz")) or text(plan.get("license"))):
                    finding(f"{label}: Lizenz fehlt.")
            notice = text(plan.get("hinweis"))
            path = text(plan.get("pfad"))
            if path:
                file = book / path
                if not file.is_file():
                    finding(f"{label}: {ART_FILES[art]} „{path}“ fehlt.")
                elif not notice_declared and file.suffix.lower() in (".md", ".txt", ".svg"):
                    try:
                        notice += "\n" + file.read_text(encoding="utf-8")
                    except (OSError, UnicodeDecodeError):
                        pass
            if not notice_declared and NOTICE.lower() not in notice.lower():
                where = {"karte": "an der Karte", "skizze": "an der Skizze"}.get(art, "am Plan")
                finding(f"{label}: Hinweis „{NOTICE}“ fehlt ({where}).")
            for place_id in plan.get("orte") or []:
                if place_id not in places:
                    finding(f"{label}: Ort „{place_id}“ fehlt in story/places.yml.")
                elif not position_confirmed(places[place_id]):
                    finding(f"{label}: Ort „{place_id}“ hat keine bestätigte Position (position.source: confirmed).")

    geo = read_yaml(book / "plugins" / "guide" / "geocoding.yml")
    geo_entries = geo.get("vorschlaege") if isinstance(geo, dict) else None
    if isinstance(geo_entries, list) and geo_entries:
        hints.append(f"{len(geo_entries)} Geocoding-Vorschläge warten auf Bestätigung; sie werden nicht gedruckt "
                     "(plugins/guide/geocoding.yml).")

    reported = set(unconfirmed)
    for chapter in (config.get("structure") or {}).get("chapters") or []:
        for section in (chapter or {}).get("sections") or []:
            rel = text((section or {}).get("path"))
            if not rel:
                continue
            try:
                markdown = (book / rel).read_text(encoding="utf-8")
            except OSError:
                continue
            for place_id, line in refs(markdown):
                place = places.get(place_id)
                if place is None or position_confirmed(place) or place_id in reported:
                    continue
                reported.add(place_id)
                finding(f"{rel}, Zeile {line}: Ort „{place_id}“ im Text hat keine bestätigte Position (position.source: confirmed).")

    if not notice_declared:
        imprint = ""
        for rel in ("plugins/guide/impressum.md", "frontmatter/impressum.md", "matter/impressum.md"):
            path = book / rel
            if path.is_file():
                try:
                    imprint += "\n" + path.read_text(encoding="utf-8")
                except OSError:
                    pass
        imprint += "\n" + text((config.get("publication") or {}).get("rights"))
        if NOTICE.lower() not in imprint.lower():
            finding(f"Impressum: Pflicht-Hinweis „{NOTICE}“ fehlt (publication.rights, plugins/guide/impressum.md "
                    "oder plugins.guide.bildhinweis: true).")

    json.dump({"errors": errors, "hints": hints}, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
