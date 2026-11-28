#!/usr/bin/env python3
"""Plugin film: Prüfungen nach der Erzeugung (Ruckel-Prüfung, Anschlussvergleich).

Beides sind Näherungen und ersetzen die Sichtung nicht. Sie machen einen Befund vor der Sichtung sichtbar.
Benötigt numpy und Pillow (nicht im Kern); Videos zerlegt `ffmpeg`, falls vorhanden. Kein Netz.

  film_qa.py jitter <bilder-ordner | video.mp4> [--region name=x0,y0,x1,y1 ...] [--json]
      Bildunterschied und senkrechte Verschiebung (Phasenkorrelation, Teilpixel) je Region über alle Bilder.
      Regionen als Anteile 0–1 (links, oben, rechts, unten); Vorgabe: oben, mitte, unten.
  film_qa.py compare <schlussbild-vorher> <anfangsbild-nachher> <ausgabe.png> [--json]
      Beide Bilder nebeneinander mit Differenzbild; meldet die auffälligsten Rasterfelder.
  film_qa.py frame <video> <ausgabe.png> [--last | --at SEKUNDEN]
      Einzelbild aus einem Video (für den Anschlussvergleich: das tatsächliche Schlussbild).
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError:   # Kein Absturz beim Import: die Tests überspringen sich, die Befehle sagen es klar
    np = Image = ImageDraw = None

DEFAULT_REGIONS = {'oben': (0, 0, 1, 1 / 3), 'mitte': (0, 1 / 3, 1, 2 / 3), 'unten': (0, 2 / 3, 1, 1)}
IMAGE_EXT = {'.png', '.jpg', '.jpeg', '.webp'}
MAX_WIDTH = 480


def need_libs():
    if np is None:
        raise SystemExit('numpy und Pillow werden benötigt: pip install numpy pillow')


def load_gray(path, width=MAX_WIDTH):
    img = Image.open(path).convert('L')
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    return np.asarray(img, dtype=np.float64)


def shift_between(a, b):
    """(dy, dx) in Pixeln, um die b gegen a verschoben ist (Phasenkorrelation, Teilpixel durch Parabel am Maximum)."""
    window = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    fa, fb = np.fft.fft2((a - a.mean()) * window), np.fft.fft2((b - b.mean()) * window)
    cross = fa * np.conj(fb)
    cross /= np.maximum(np.abs(cross), 1e-12)
    corr = np.fft.ifft2(cross).real
    py, px = np.unravel_index(np.argmax(corr), corr.shape)

    def refine(line, i):
        n = len(line)
        l, c, r = line[(i - 1) % n], line[i], line[(i + 1) % n]
        denom = l - 2 * c + r
        return 0.0 if abs(denom) < 1e-12 else 0.5 * (l - r) / denom

    dy = py + refine(corr[:, px], py)
    dx = px + refine(corr[py, :], px)
    h, w = corr.shape
    dy = dy - h if dy > h / 2 else dy
    dx = dx - w if dx > w / 2 else dx
    return float(dy), float(dx)


def region_slice(shape, box):
    h, w = shape
    x0, y0, x1, y1 = box
    return slice(int(round(y0 * h)), max(int(round(y1 * h)), int(round(y0 * h)) + 8)), slice(int(round(x0 * w)), max(int(round(x1 * w)), int(round(x0 * w)) + 8))


def analyze(frames, regions=None, jitter_px=0.3, jerk_ratio=4.0):
    """Werte je Region über alle Bildpaare. Zittern: Streuung der senkrechten Verschiebung; Stoß: größte Verschiebung
    im letzten Sechstel, deutlich über dem Üblichen. Schwellen sind Näherungen (jitter_px, jerk_ratio)."""
    regions = regions or DEFAULT_REGIONS
    if len(frames) < 3:
        raise ValueError('Mindestens drei Bilder nötig')
    result = {}
    for name, box in regions.items():
        sl = region_slice(frames[0].shape, box)
        diffs, dys = [], []
        for prev, cur in zip(frames, frames[1:]):
            a, b = prev[sl], cur[sl]
            diffs.append(float(np.abs(a - b).mean()))
            dys.append(shift_between(a, b)[0])
        dys_a = np.asarray(dys)
        steps = np.abs(dys_a)
        median = float(np.median(steps))
        tail = steps[-max(1, len(steps) // 6):]
        spread = float(np.std(dys_a))
        jerk = bool(tail.max() > max(jerk_ratio * median, 0.5))
        result[name] = {'mean_diff': round(float(np.mean(diffs)), 3), 'dy_mean': round(float(dys_a.mean()), 3),
                        'dy_std': round(spread, 3), 'dy_max_abs': round(float(steps.max()), 3),
                        'dy_max_at_pair': int(np.argmax(steps)) + 1, 'zittern': bool(spread > jitter_px), 'stoss_am_ende': jerk}
    return {'frames': len(frames), 'regions': result,
            'hinweis': 'Näherung, ersetzt die Sichtung nicht. Zittern = Streuung der senkrechten Verschiebung über der Schwelle; '
                       'Stoß = größte Verschiebung im letzten Sechstel deutlich über dem Üblichen.'}


def frames_from(path):
    path = Path(path)
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_EXT)
        if not files:
            raise ValueError('Keine Bilder im Ordner')
        return [load_gray(p) for p in files]
    if not path.is_file():
        raise ValueError(f'Nicht gefunden: {path}')
    if not shutil.which('ffmpeg'):
        raise SystemExit('ffmpeg fehlt: Bilder vorher in einen Ordner schreiben und den Ordner angeben')
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', f'scale={MAX_WIDTH}:-2', str(Path(tmp) / 'f%05d.png')], check=True)
        return frames_from(tmp)


def parse_region(text):
    name, _, box = text.partition('=')
    parts = [float(v) for v in box.split(',')]
    if not name or len(parts) != 4 or not all(0 <= v <= 1 for v in parts) or parts[0] >= parts[2] or parts[1] >= parts[3]:
        raise ValueError(f'Region „{text}“: name=links,oben,rechts,unten mit Werten von 0 bis 1')
    return name, tuple(parts)


def compare(path_a, path_b, out, grid=(6, 4)):
    """Nebeneinander A | B | Differenz; Rasterfelder nach mittlerer Abweichung."""
    a, b = Image.open(path_a).convert('RGB'), Image.open(path_b).convert('RGB')
    size = (min(a.width, 640), round(min(a.width, 640) * a.height / a.width))
    a, b = a.resize(size, Image.LANCZOS), b.resize(size, Image.LANCZOS)
    A, B = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    diff = np.abs(A - B)
    cols, rows = grid
    h, w = diff.shape[:2]
    cells = []
    for r in range(rows):
        for c in range(cols):
            block = diff[r * h // rows:(r + 1) * h // rows, c * w // cols:(c + 1) * w // cols]
            cells.append({'feld': f'{c + 1},{r + 1}', 'abweichung': round(float(block.mean()), 2)})
    cells.sort(key=lambda x: -x['abweichung'])
    heat = Image.fromarray(np.clip(diff * 3, 0, 255).astype('uint8'))
    sheet = Image.new('RGB', (size[0] * 3 + 40, size[1] + 40), (30, 30, 30))
    for i, (img, label) in enumerate(((a, 'Schlussbild vorher'), (b, 'Anfangsbild nachher'), (heat, 'Differenz (x3)'))):
        sheet.paste(img, (i * (size[0] + 20), 30))
        ImageDraw.Draw(sheet).text((i * (size[0] + 20) + 4, 8), label, fill=(230, 230, 230))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return {'mean_abweichung': round(float(diff.mean()), 2), 'auffaellige_felder': cells[:3], 'bild': str(out),
            'hinweis': 'Haltung, Kleidung, Armposition und Abstand mit bloßem Auge prüfen und die Entscheidung '
                       '(angeglichen oder harter Schnitt) mit film_tools.py connection festhalten.'}


def extract_frame(video, out, last=True, at=0.0):
    if not shutil.which('ffmpeg'):
        raise SystemExit('ffmpeg fehlt')
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ['ffmpeg', '-v', 'error', '-y'] + (['-sseof', '-0.1'] if last else ['-ss', str(at)]) + ['-i', str(video), '-frames:v', '1', '-update', '1', str(out)]
    subprocess.run(cmd, check=True)
    return str(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    j = sub.add_parser('jitter')
    j.add_argument('source')
    j.add_argument('--region', action='append', default=[])
    j.add_argument('--json', action='store_true')
    c = sub.add_parser('compare')
    c.add_argument('before')
    c.add_argument('after')
    c.add_argument('out')
    c.add_argument('--json', action='store_true')
    f = sub.add_parser('frame')
    f.add_argument('video')
    f.add_argument('out')
    f.add_argument('--last', action='store_true')
    f.add_argument('--at', type=float, default=0.0)
    a = ap.parse_args(argv)
    need_libs()
    try:
        if a.cmd == 'jitter':
            regions = dict(parse_region(r) for r in a.region) or None
            r = analyze(frames_from(a.source), regions)
            if a.json:
                print(json.dumps(r, ensure_ascii=False, indent=2))
            else:
                print(f"{r['frames']} Bilder")
                for name, v in r['regions'].items():
                    flags = ', '.join(k for k in ('zittern', 'stoss_am_ende') if v[k]) or 'unauffällig'
                    print(f"  {name}: Abweichung {v['mean_diff']}, dy-Streuung {v['dy_std']} px, größte Verschiebung {v['dy_max_abs']} px "
                          f"(Paar {v['dy_max_at_pair']}) → {flags}")
                print(r['hinweis'])
        elif a.cmd == 'compare':
            r = compare(a.before, a.after, a.out)
            if a.json:
                print(json.dumps(r, ensure_ascii=False, indent=2))
            else:
                print(f"Mittlere Abweichung {r['mean_abweichung']}; auffällig: " + ', '.join(f"Feld {x['feld']} ({x['abweichung']})" for x in r['auffaellige_felder']))
                print(r['bild'])
                print(r['hinweis'])
        else:
            print(extract_frame(a.video, a.out, last=a.last or not a.at, at=a.at))
    except (ValueError, OSError, subprocess.CalledProcessError) as e:
        print('Fehler:', e, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
