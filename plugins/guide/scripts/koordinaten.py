#!/usr/bin/env python3
"""Umrechnung zwischen Dezimalgrad und Grad/Dezimalminuten (Q228, #1168).

Schreibweise: ``45°38,6′ N 013°45,5′ E`` – Grad, Dezimalminute und
Himmelsrichtung. Gerundet wird auf eine Dezimalminute; Süd und West tragen
ein negatives Vorzeichen. Aus der gerundeten Schreibweise entsteht wieder
derselbe Text (verlustfrei innerhalb der Rundung).

Aufruf:
  python3 koordinaten.py 45.6433 13.7583
  python3 koordinaten.py --reverse "45°38,6′ N 013°45,5′ E"
  python3 koordinaten.py --profile wandern 45.6433 13.7583
"""
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

PROFILES = ("revier", "wandern", "rad", "stadt")
PART = re.compile(r"(\d{1,3})\s*°\s*(\d{1,2}(?:[.,]\d+)?)\s*[′']\s*([NSEW])", re.IGNORECASE)


def _rounded_minutes(value, decimals):
    """Minuten (0 bis 60) aus dem Betrag eines Dezimalgrads, kaufmännisch gerundet."""
    total = (abs(Decimal(str(value))) * 60).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    degrees = int(total // 60)
    return degrees, total - degrees * 60


def degrees_to_text(value, positive, negative, decimals=1, width=0):
    """Ein Dezimalgrad als Grad/Dezimalminuten, z. B. ``45°38,6′ N``."""
    value = float(value)
    if not -180 <= value <= 180:
        raise ValueError(f"Grad außerhalb von ±180: {value}")
    hemisphere = positive if value >= 0 else negative
    degrees, minutes = _rounded_minutes(value, decimals)
    number = f"{minutes:0{decimals + 3}.{decimals}f}".replace(".", ",")
    return f"{degrees:0{width}d}°{number}′ {hemisphere}"


def to_text(lat, lon, decimals=1, profile="revier"):
    """Dezimalgrad als Paar, z. B. ``45°38,6′ N 013°45,5′ E``.

    Im Profil ``revier`` steht die Länge dreistellig (Seekarten-Schreibweise),
    in den übrigen Profilen ohne führende Nullen.
    """
    if profile not in PROFILES:
        raise ValueError(f"Unbekanntes Profil: {profile}")
    if not -90 <= float(lat) <= 90:
        raise ValueError(f"Breite außerhalb von ±90: {lat}")
    if not -180 <= float(lon) <= 180:
        raise ValueError(f"Länge außerhalb von ±180: {lon}")
    lon_width = 3 if profile == "revier" else 0
    lat_width = 2 if profile == "revier" else 0
    return f"{degrees_to_text(lat, 'N', 'S', decimals, lat_width)} {degrees_to_text(lon, 'E', 'W', decimals, lon_width)}"


def from_text(text):
    """``45°38,6′ N 013°45,5′ E`` als ``(lat, lon)`` in Dezimalgrad."""
    parts = PART.findall(text or "")
    if len(parts) != 2:
        raise ValueError("Erwartet werden zwei Angaben wie 45°38,6′ N 013°45,5′ E")
    values = {}
    for degrees, minutes, hemisphere in parts:
        hemisphere = hemisphere.upper()
        if hemisphere in values:
            raise ValueError(f"Himmelsrichtung {hemisphere} kommt doppelt vor")
        minute = Decimal(minutes.replace(",", "."))
        if minute >= 60:
            raise ValueError(f"Minuten müssen unter 60 liegen: {minutes}")
        value = float(Decimal(degrees) + minute / 60)
        values[hemisphere] = -value if hemisphere in "SW" else value
    if not (("N" in values or "S" in values) and ("E" in values or "W" in values)):
        raise ValueError("Breite (N/S) und Länge (E/W) werden beide gebraucht")
    lat = values.get("N", values.get("S"))
    lon = values.get("E", values.get("W"))
    if abs(lat) > 90 or abs(lon) > 180:
        raise ValueError("Breite über 90 oder Länge über 180")
    return lat, lon


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    profile, decimals, reverse, values = "revier", 1, False, []
    while args:
        item = args.pop(0)
        if item in ("-h", "--help"):
            print(__doc__)
            return 0
        if item in ("-r", "--reverse"):
            reverse = True
        elif item in ("-p", "--profile"):
            profile = args.pop(0) if args else ""
        elif item == "--decimals":
            decimals = int(args.pop(0)) if args else 1
        else:
            values.append(item)
    try:
        if reverse:
            lat, lon = from_text(" ".join(values))
            print(f"{lat:.6f} {lon:.6f}")
        else:
            if len(values) != 2:
                raise ValueError("Erwartet werden Breite und Länge in Dezimalgrad")
            print(to_text(float(values[0]), float(values[1]), decimals, profile))
    except (ValueError, IndexError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
