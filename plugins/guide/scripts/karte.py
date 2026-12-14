#!/usr/bin/env python3
"""Übersichtskarte je Kapitel aus bestätigten Ortsfeldern (Q229, #1169).

Aufruf:
  python3 karte.py <buch> [--kapitel <id>] [--breite 1200] [--hoehe 800]
  python3 karte.py <buch> --probe

Die Karte entsteht aus den bestätigten Positionen (`position.source: confirmed`)
der Orte, die im Kapitel vorkommen. Grundlage sind OpenStreetMap-Kacheln
(`tile.openstreetmap.org`); die Karte trägt den Lizenznachweis
„© OpenStreetMap contributors · ODbL 1.0“ und den Hinweis „Nicht zur Navigation.“.
Keine KI-Karten, kein Manuskripttext, keine Änderung am Manuskript.

Ohne `plugins.guide.network: true` im Buch wird nichts gesendet. `--probe` prüft
nur die Erreichbarkeit der Hosts. Die Bilder liegen unter
`plugins/guide/karten/`, der Nachweis in `plugins/guide/karten.yml`. Das Setzen
als Medium macht der Assistent nach Freigabe mit `scripts/images.py add`.
"""
import argparse
import io
import math
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import net  # noqa: E402
from guide_data import chapters, confirmed, read_yaml, slug, text  # noqa: E402

TILE = 256
MAX_TILES = 12
MAX_ZOOM = 12
MIN_SPAN = 0.1
LICENSE = "© OpenStreetMap contributors · ODbL 1.0"
NOTICE = "Nicht zur Navigation."
ATTRIBUTION = f"{LICENSE} · {NOTICE}"


def _mercator(lat, lon, zoom):
    """Web-Mercator-Pixel (x, y) bei 256-px-Kacheln."""
    lat = max(min(float(lat), 85.05112878), -85.05112878)
    n = TILE * 2 ** zoom
    x = (float(lon) + 180.0) / 360.0 * n
    y = (1.0 - math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat))) / math.pi) / 2.0 * n
    return x, y


def _bbox(points, ratio, pad=0.08):
    """Bounding-Box in Mercator-Pixeln bei Zoom 0, auf das Seitenverhältnis erweitert."""
    xs, ys = zip(*[_mercator(lat, lon, 0) for lat, lon, _ in points])
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    width, height = max(right - left, MIN_SPAN), max(bottom - top, MIN_SPAN)
    if width / height < ratio:
        width = height * ratio
    else:
        height = width / ratio
    cx, cy = (left + right) / 2, (top + bottom) / 2
    left, right, top, bottom = cx - width / 2, cx + width / 2, cy - height / 2, cy + height / 2
    return left - width * pad, top - height * pad, right + width * pad, bottom + height * pad


def _tile_range(bbox, zoom):
    scale = 2 ** zoom
    return (math.floor(bbox[0] * scale / TILE), math.floor(bbox[2] * scale / TILE),
            math.floor(bbox[1] * scale / TILE), math.floor(bbox[3] * scale / TILE))


def _zoom_for(bbox, width, height):
    for zoom in range(MAX_ZOOM, 0, -1):
        scale = 2 ** zoom
        x0, x1, y0, y1 = _tile_range(bbox, zoom)
        if ((bbox[2] - bbox[0]) * scale <= width and (bbox[3] - bbox[1]) * scale <= height - 120
                and (x1 - x0 + 1) * (y1 - y0 + 1) <= MAX_TILES):
            return zoom
    return 1


def _font(size, bold=False):
    names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    names += [f"/usr/share/fonts/truetype/dejavu/{n}" for n in names]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _label(draw, xy, value, font):
    try:
        draw.text(xy, value, fill="black", font=font, stroke_width=2, stroke_fill="white")
    except (TypeError, ValueError):
        draw.text(xy, value, fill="black", font=font)


def compose(points, title, width, height, fetch=net.fetch):
    """Eine Karte als PIL-Bild; `points` = [(lat, lon, Beschriftung)]."""
    if not points:
        raise ValueError("Ohne bestätigte Positionen entsteht keine Karte")
    bbox = _bbox(points, width / (height - 120))
    zoom = _zoom_for(bbox, width, height)
    x0, x1, y0, y1 = _tile_range(bbox, zoom)
    while (x1 - x0 + 1) * (y1 - y0 + 1) > MAX_TILES and zoom > 1:
        zoom -= 1
        x0, x1, y0, y1 = _tile_range(bbox, zoom)
    base = Image.new("RGB", ((x1 - x0 + 1) * TILE, (y1 - y0 + 1) * TILE), "white")
    for tx in range(x0, x1 + 1):
        for ty in range(y0, y1 + 1):
            data = fetch(f"https://{net.HOSTS['karte'][0]}/{zoom}/{tx}/{ty}.png")
            with Image.open(io.BytesIO(data)) as tile:
                base.paste(tile.convert("RGB"), ((tx - x0) * TILE, (ty - y0) * TILE))

    factor = 2 ** zoom
    left = max(x0 * TILE, bbox[0] * factor)
    top = max(y0 * TILE, bbox[1] * factor)
    right = min((x1 + 1) * TILE, bbox[2] * factor)
    bottom = min((y1 + 1) * TILE, bbox[3] * factor)
    crop = base.crop((int(left - x0 * TILE), int(top - y0 * TILE),
                      int(right - x0 * TILE), int(bottom - y0 * TILE)))

    scale = min(width / crop.width, (height - 120) / crop.height)
    shown = crop.resize((max(1, int(crop.width * scale)), max(1, int(crop.height * scale))), Image.LANCZOS)
    out = Image.new("RGB", (width, height), "white")
    ox, oy = (width - shown.width) // 2, 60 + ((height - 120) - shown.height) // 2
    out.paste(shown, (ox, oy))

    draw = ImageDraw.Draw(out)
    draw.text((12, 12), f"Übersichtskarte · {title}", fill="black", font=_font(24, bold=True))
    marker = _font(14, bold=True)
    label = _font(14)
    for number, (lat, lon, name) in enumerate(points, 1):
        x, y = _mercator(lat, lon, zoom)
        px, py = ox + (x - left) * scale, oy + (y - top) * scale
        draw.ellipse((px - 10, py - 10, px + 10, py + 10), fill="#c0392b", outline="white", width=2)
        draw.text((px - 4, py - 7), str(number), fill="white", font=marker)
        _label(draw, (px + 14, py - 8), name, label)
    draw.text((12, height - 30), ATTRIBUTION, fill="#333333", font=_font(14))
    return out


def _entry(name, title, points):
    return {
        "kapitel": name,
        "titel": title,
        "pfad": f"plugins/guide/karten/karte-{name}.png",
        "quelle": "OpenStreetMap",
        "lizenz": "ODbL 1.0",
        "ai_generated": False,
        "hinweis": f"{LICENSE}. {NOTICE}",
        "orte": [place_id for place_id, _, _ in points],
    }


def run(book, chapter=None, width=1200, height=800, fetch=net.fetch, probe=False, approved=None):
    """Karten erzeugen. Gibt {note, karten} oder {error} zurück; schreibt nur unter plugins/guide/."""
    book = Path(book)
    if probe:
        return {"note": "Probeaufruf je Host; es wird keine Karte geschrieben.", "probe": net.probe_all(fetch)}
    if approved is None:
        approved = net.approved(book)
    if not approved:
        return {"error": net.blocked_message(["karte"])}
    config = read_yaml(book / "ghostwriter.yml")
    groups, _, _ = chapters(book, config)
    if chapter:
        groups = [g for g in groups if chapter in (g[0], g[1])]
    if not groups:
        return {"note": "Keine bestätigten Positionen in den Kapiteln; keine Karte geschrieben.", "karten": []}

    entries, written = [], []
    for name, title, waypoints in groups:
        points = []
        for place_id, unit, place in waypoints:
            position = confirmed(place)
            if position:
                points.append((position[0], position[1],
                               text(unit.get("titel")) or text(place.get("name")) or place_id))
        try:
            image = compose(points, title, width, height, fetch)
        except net.NetworkError as error:
            return {"error": str(error)}
        except (OSError, ValueError) as error:
            return {"error": f"Karte „{title}“: {error}"}
        target = book / "plugins" / "guide" / "karten" / f"karte-{slug(name)}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, "PNG")
        entries.append(_entry(slug(name), title, waypoints))
        written.append(str(target.relative_to(book)))

    path = book / "plugins" / "guide" / "karten.yml"
    old = read_yaml(path).get("karten")
    kept = [k for k in old if isinstance(k, dict) and k.get("kapitel") not in {e["kapitel"] for e in entries}] if isinstance(old, list) else []
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({"karten": kept + entries}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    points = sum(len(e["orte"]) for e in entries)
    return {
        "note": f"{len(entries)} Kapitel, {points} Orte, nur bestätigte Positionen. {LICENSE}; {NOTICE}",
        "karten": entries,
        "written": written,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("book")
    ap.add_argument("--kapitel")
    ap.add_argument("--breite", type=int, default=1200)
    ap.add_argument("--hoehe", type=int, default=800)
    ap.add_argument("--probe", action="store_true")
    a = ap.parse_args(argv)
    result = run(a.book, a.kapitel, a.breite, a.hoehe, probe=a.probe)
    if result.get("probe"):
        for kind, ok, message in result["probe"]:
            print(("✓ " if ok else "✗ ") + message)
        if not all(ok for _, ok, _ in result["probe"]):
            print(net.blocked_message(), file=sys.stderr)
            return 2
        return 0
    if result.get("error"):
        print(f"Fehler: {result['error']}", file=sys.stderr)
        return 2
    print(result["note"])
    for entry in result["karten"]:
        print(f"- {entry['pfad']} ({entry['kapitel']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
