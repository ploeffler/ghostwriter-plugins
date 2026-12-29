"""PDF-Messungen für die Plattformprüfung (Q603, #655): Seitenmaß, Seitenzahl, Schriften, Bildauflösung.

Nutzt die Poppler-Werkzeuge pdfinfo, pdffonts und pdfimages. Fehlen sie, ist das Ergebnis None (kein Befund,
nur ein Hinweis „nicht gemessen“). Keine Netznutzung, keine Dateiänderung.
"""
import re
import shutil
import subprocess

PT_MM = 25.4 / 72


def _run(cmd):
    if not shutil.which(cmd[0]):
        return None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def parse_info(text):
    """{'seiten': n, 'breite_mm': x, 'hoehe_mm': y} (erste Seite) aus der Ausgabe von pdfinfo."""
    out = {}
    m = re.search(r'^Pages:\s+(\d+)', text, re.M)
    if m:
        out['seiten'] = int(m.group(1))
    m = re.search(r'^Page size:\s+([\d.]+) x ([\d.]+) pts', text, re.M)
    if m:
        out['breite_mm'] = float(m.group(1)) * PT_MM
        out['hoehe_mm'] = float(m.group(2)) * PT_MM
    return out


def parse_fonts(text):
    """Namen der nicht eingebetteten Schriften aus der Ausgabe von pdffonts."""
    lines = [l for l in text.splitlines() if l.strip()]
    missing = []
    for line in lines[2:]:
        m = re.match(r'^(\S+)\s+.*?\s(yes|no)\s+(yes|no)\s+(yes|no)\s+\d+\s+\d+\s*$', line)
        if m and m.group(2) == 'no':
            missing.append(m.group(1))
    return sorted(set(missing))


def parse_images(text):
    """Kleinste Auflösung (ppi) aller Bilder aus der Ausgabe von pdfimages -list, None ohne Bilder."""
    values = []
    for line in text.splitlines()[2:]:
        parts = line.split()
        if len(parts) >= 14 and parts[0].isdigit():
            try:
                values.append(min(int(parts[12]), int(parts[13])))
            except ValueError:
                continue
    return min(values) if values else None


def messen(path):
    """Messwerte einer PDF-Datei: info (dict), nicht_eingebettet (Liste), min_ppi; None bei fehlendem Werkzeug."""
    info = _run(['pdfinfo', str(path)])
    if info is None:
        return None
    fonts = _run(['pdffonts', str(path)])
    images = _run(['pdfimages', '-list', str(path)])
    return {'info': parse_info(info),
            'nicht_eingebettet': parse_fonts(fonts) if fonts is not None else None,
            'min_ppi': parse_images(images) if images is not None else None,
            'bilder_gemessen': images is not None}
