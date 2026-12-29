#!/usr/bin/env python3
"""Plattformprüfung für Self-Publishing (Q603, ghostwriter-plugins/GhostWriter#655): KDP, Tolino Media, BoD, epubli.

Ergebnis je Plattform: „passt“ oder „anpassen“ mit Grund. Es wird nichts hochgeladen, nichts im Buch geändert und
kein Netz benutzt. Die Vorgaben liegen als Daten unter ../vorgaben/<plattform>.yml, jede mit Quelle und Prüfdatum.

Zwei Wege:
  1. Prüfung des Plugins (checks): JSON {"check": "plattform", "scope": "project|edition", "book": "<pfad>"} auf stdin,
     JSON {"errors": [...], "hints": [...]} auf stdout. Fehler gibt es nur im Umfang edition und nur gegen Vorgaben mit
     status geprueft; sonst sind alle Befunde Hinweise.
  2. Befehl: python plattform.py <buch> [--plattform kdp ...] [--innen f.pdf] [--umschlag f.pdf] [--epub f.epub] [--json]

Eingaben des Buchs: ghostwriter.yml (project, typesetting, print, publication) und plugins/verlag/pruefung.yml
(plattformen, dateien, stichworte, kategorien). Dateien sind die gebauten Ausgaben einer Auflage (PDF Druck, PDF Umschlag, EPUB).
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import epubpruef  # noqa: E402
import pdfpruef  # noqa: E402

VORGABEN = HERE.parent / 'vorgaben'
DATEN = Path('plugins/verlag/pruefung.yml')
PAGE_MM = {'a5': (148, 210), '12x19': (120, 190), '13.5x21.5': (135, 215), 'a4': (210, 297)}
MAX_ALTER_TAGE = 365
TOL_MM = 1.0


def lade_vorgaben(ordner=VORGABEN):
    """{plattform: dict} aller Vorgaben; ungültige Dateien werden übersprungen (siehe vorgaben_fehler)."""
    out = {}
    for f in sorted(Path(ordner).glob('*.yml')):
        data = _yaml(f)
        if isinstance(data, dict) and data.get('plattform') == f.stem:
            out[f.stem] = data
    return out


def vorgaben_fehler(data):
    """Formfehler einer Vorgabe: Quelle und Prüfdatum sind Pflicht, bei status geprueft muss das Datum stehen."""
    errs = []
    if not data.get('name'):
        errs.append('name fehlt')
    quellen = data.get('quellen')
    if not isinstance(quellen, list) or not quellen or not all(isinstance(q, dict) and str(q.get('url', '')).startswith('https://')
                                                               for q in quellen):
        errs.append('quellen fehlen oder haben keine https-Adresse')
    if data.get('status') not in ('geprueft', 'ungeprueft'):
        errs.append('status muss geprueft oder ungeprueft sein')
    if data.get('status') == 'geprueft' and not _datum(data.get('geprueft')):
        errs.append('status geprueft braucht geprueft: JJJJ-MM-TT')
    return errs


def _yaml(path):
    try:
        return yaml.safe_load(Path(path).read_text(encoding='utf-8')) or {}
    except (OSError, yaml.YAMLError):
        return {}


def _datum(value):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def isbn_ok(value):
    d = re.sub(r'[^0-9Xx]', '', str(value or '')).upper()
    if len(d) == 13 and d.isdigit():
        return sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(d)) % 10 == 0
    if len(d) == 10 and d[:9].isdigit():
        total = sum((10 - i) * (10 if c == 'X' else int(c)) for i, c in enumerate(d))
        return total % 11 == 0
    return False


class Bef:
    """Sammelt Befunde: fehler (anpassen) und hinweise."""

    def __init__(self):
        self.fehler, self.hinweise, self.offen = [], [], False

    def f(self, text):
        self.fehler.append(text)

    def h(self, text):
        self.hinweise.append(text)

    def o(self, text):
        """Hinweis auf einen Teil, der nicht geprüft werden konnte (Datei, Werkzeug oder Vorgabe fehlt)."""
        self.hinweise.append(text)
        self.offen = True


def kontext(base):
    base = Path(base)
    cfg = _yaml(base / 'ghostwriter.yml')
    daten = _yaml(base / DATEN)
    return cfg, daten


def _pfad(base, value):
    return (Path(base) / str(value)) if value else None


def pruefe_plattform(base, key, vorg, cfg, daten, dateien):
    """Befunde einer Plattform: dict(plattform, name, ergebnis, geprueft, fehler, hinweise)."""
    b = Bef()
    proj, pub, pr = cfg.get('project') or {}, cfg.get('publication') or {}, cfg.get('print') or {}
    ts = cfg.get('typesetting') or {}
    druck, ebook, meta = vorg.get('druck') or {}, vorg.get('ebook') or {}, vorg.get('metadaten') or {}
    # Stand der Vorgabe
    stand = _datum(vorg.get('geprueft'))
    if vorg.get('status') != 'geprueft' or not stand:
        b.o(f'Die Vorgaben für {vorg["name"]} sind noch nicht gegen die Quelle geprüft; Ergebnis nur als Hinweis verstehen')
    elif (date.today() - stand).days > MAX_ALTER_TAGE:
        b.h(f'Die Vorgaben für {vorg["name"]} wurden am {stand.isoformat()} geprüft; Quelle neu abgleichen')
    # Metadaten
    titel = str(proj.get('title') or '').strip()
    if not titel:
        b.f('Titel fehlt (project.title)')
    elif meta.get('titel_max') and len(titel) > meta['titel_max']:
        b.f(f'Titel hat {len(titel)} Zeichen, erlaubt sind {meta["titel_max"]}')
    if not str(proj.get('author') or '').strip():
        b.f('Autor fehlt (project.author)')
    desc = str(proj.get('description') or '').strip()
    if not desc:
        b.h('Beschreibung fehlt (project.description); die Plattform verlangt sie beim Einstellen')
    elif meta.get('beschreibung_max') and len(desc) > meta['beschreibung_max']:
        b.f(f'Beschreibung hat {len(desc)} Zeichen, erlaubt sind {meta["beschreibung_max"]}')
    stichworte = [str(s) for s in daten.get('stichworte') or []]
    if meta.get('stichworte_max') and len(stichworte) > meta['stichworte_max']:
        b.f(f'{len(stichworte)} Stichworte, erlaubt sind {meta["stichworte_max"]}')
    if meta.get('stichwort_laenge_max'):
        zu_lang = [s for s in stichworte if len(s) > meta['stichwort_laenge_max']]
        if zu_lang:
            b.f(f'Stichwort länger als {meta["stichwort_laenge_max"]} Zeichen: „{zu_lang[0]}“')
    kat = daten.get('kategorien') or []
    kat = kat.get(key) if isinstance(kat, dict) else kat
    if meta.get('kategorien_max') and len(kat or []) > meta['kategorien_max']:
        b.f(f'{len(kat)} Kategorien, erlaubt sind {meta["kategorien_max"]}')
    for feld, dkey in (('isbn_print', 'druck'), ('isbn_ebook', 'ebook')):
        if pub.get(feld) and not isbn_ok(pub[feld]):
            b.f(f'ISBN {pub[feld]} ({feld}) hat eine ungültige Prüfziffer')
    # Druck
    wanted = daten.get('ausgaben') or ['druck', 'ebook']
    seiten = None
    for art, block, name in (('druck', druck, 'Druck'), ('ebook', ebook, 'eBook')):
        if art in wanted and not block:
            b.o(f'Für {vorg["name"]} sind keine {name}-Vorgaben hinterlegt; {name} nicht geprüft')
    if druck and 'druck' in wanted:
        if druck.get('isbn') == 'erforderlich' and not pub.get('isbn_print'):
            b.f('ISBN der Druckausgabe fehlt (publication.isbn_print)')
        elif druck.get('isbn') == 'optional' and not pub.get('isbn_print'):
            b.h('Keine ISBN der Druckausgabe eingetragen; die Plattform kann eine eigene Kennung vergeben, im Handel dann nur dort')
        w, h = PAGE_MM.get(ts.get('page_size') or 'a5', PAGE_MM['a5'])
        fm = druck.get('format_mm')
        if fm and not (fm['breite'][0] - 0.2 <= w <= fm['breite'][1] + 0.2 and fm['hoehe'][0] - 0.2 <= h <= fm['hoehe'][1] + 0.2):
            b.f(f'Seitenformat {w:g} × {h:g} mm liegt außerhalb dessen, was {vorg["name"]} druckt')
        fl = druck.get('formate_mm')
        if fl and not any(abs(w - a) <= 0.5 and abs(h - c) <= 0.5 for a, c in fl):
            b.f(f'Seitenformat {w:g} × {h:g} mm gibt es bei {vorg["name"]} nicht (möglich: '
                + ', '.join(f'{a:g} × {c:g}' for a, c in fl) + ')')
        innen = dateien.get('innen')
        if innen is None:
            b.o('Druck-PDF nicht angegeben; Seitenformat, Seitenzahl, Schriften und Bildauflösung nicht geprüft')
        else:
            seiten = _innen(b, innen, druck, (w, h), vorg)
        _umschlag(b, dateien.get('umschlag'), druck, pr, (w, h), seiten, vorg)
    # eBook
    if ebook and 'ebook' in wanted:
        if ebook.get('isbn') == 'erforderlich' and not pub.get('isbn_ebook'):
            b.f('ISBN des eBooks fehlt (publication.isbn_ebook)')
        epub = dateien.get('epub')
        if epub is None:
            b.o('EPUB nicht angegeben; EPUB-Aufbau nicht geprüft')
        elif not Path(epub).is_file():
            b.f(f'EPUB-Datei nicht gefunden: {epub}')
        else:
            _groesse(b, epub, ebook.get('dateigroesse_max_mb'), 'EPUB')
            fe, fh, info = epubpruef.pruefen(epub)
            if str(ebook.get('version') or '') and not str(info.get('version') or '').startswith(str(ebook['version'])):
                b.f(f'{vorg["name"]} verlangt EPUB {ebook["version"]}, die Datei ist EPUB {info.get("version") or "?"}')
            for t in fe:
                b.f(t)
            for t in fh:
                b.h(t)
            b.offen = b.offen or bool(info.get('unvollstaendig'))
    ergebnis = 'anpassen' if b.fehler else ('nicht_vollstaendig' if b.offen else 'passt')
    return {'plattform': key, 'name': vorg['name'], 'ergebnis': ergebnis,
            'vorgabe': {'status': vorg.get('status'), 'geprueft': str(stand) if stand else None,
                        'quellen': [q.get('url') for q in vorg.get('quellen') or []]},
            'fehler': b.fehler, 'hinweise': b.hinweise}


def _groesse(b, path, max_mb, name):
    if max_mb and Path(path).is_file() and Path(path).stat().st_size > max_mb * 1024 * 1024:
        b.f(f'{name} ist größer als {max_mb} MB')


def _innen(b, path, druck, trim, vorg):
    if not Path(path).is_file():
        b.f(f'Druck-PDF nicht gefunden: {path}')
        return None
    m = pdfpruef.messen(path)
    if m is None:
        b.o('pdfinfo (Poppler) ist nicht installiert; Druck-PDF nicht gemessen')
        return None
    info = m['info']
    seiten = info.get('seiten')
    s = druck.get('seiten') or {}
    if seiten is not None:
        if s.get('min') and seiten < s['min']:
            b.f(f'{seiten} Seiten; {vorg["name"]} verlangt mindestens {s["min"]}')
        if s.get('max') and seiten > s['max']:
            b.f(f'{seiten} Seiten; {vorg["name"]} erlaubt höchstens {s["max"]}')
        t = s.get('teilbar_durch')
        if t and seiten % t:
            b.h(f'{seiten} Seiten sind nicht durch {t} teilbar; {vorg["name"]} ergänzt fehlende Seiten')
        elif not t and seiten % 2:
            b.h(f'Ungerade Seitenzahl ({seiten}); die Plattform ergänzt eine Leerseite oder lehnt ab')
    _groesse(b, path, druck.get('dateigroesse_max_mb'), 'Druck-PDF')
    if 'breite_mm' in info:
        bl = float(druck.get('beschnitt_mm') or 0)
        w, h = trim
        ok_trim = abs(info['breite_mm'] - w) <= TOL_MM and abs(info['hoehe_mm'] - h) <= TOL_MM
        seiten_b = druck.get('beschnitt_seiten')
        varianten = {3: [(w + bl, h + 2 * bl)], 4: [(w + 2 * bl, h + 2 * bl)]}.get(seiten_b, [(w + bl, h + 2 * bl), (w + 2 * bl, h + 2 * bl)])
        ok_bleed = bl and any(abs(info['breite_mm'] - vb) <= TOL_MM and abs(info['hoehe_mm'] - vh) <= TOL_MM for vb, vh in varianten)
        if not (ok_trim or ok_bleed):
            b.f(f'Seitenmaß des Druck-PDF {info["breite_mm"]:.1f} × {info["hoehe_mm"]:.1f} mm passt weder zum Buchformat '
                f'{w:g} × {h:g} mm noch zum Format mit Beschnitt von {bl:g} mm')
    if m['nicht_eingebettet']:
        b.f('Schriften nicht eingebettet: ' + ', '.join(m['nicht_eingebettet'][:5]))
    elif m['nicht_eingebettet'] is None:
        b.o('pdffonts nicht verfügbar; Schriften nicht geprüft')
    dpi = druck.get('bildaufloesung_dpi')
    if dpi and m['bilder_gemessen'] and m['min_ppi'] is not None and m['min_ppi'] < dpi:
        b.f(f'Ein Bild hat nur {m["min_ppi"]} ppi, verlangt sind {dpi}')
    elif dpi and not m['bilder_gemessen']:
        b.o('pdfimages nicht verfügbar; Bildauflösung nicht geprüft')
    return seiten


def _umschlag(b, path, druck, pr, trim, seiten, vorg):
    if path is None:
        b.o('Umschlag-PDF nicht angegeben; Umschlagmaß mit Rücken nicht geprüft')
        return
    if not Path(path).is_file():
        b.f(f'Umschlag-PDF nicht gefunden: {path}')
        return
    m = pdfpruef.messen(path)
    if m is None:
        b.o('pdfinfo (Poppler) ist nicht installiert; Umschlag nicht gemessen')
        return
    _groesse(b, path, druck.get('dateigroesse_max_mb'), 'Umschlag-PDF')
    bleed = float(pr.get('bleed_mm', druck.get('beschnitt_mm') or 0))
    if druck.get('beschnitt_mm') and bleed < float(druck['beschnitt_mm']) - 0.05:
        b.f(f'Beschnitt {bleed:g} mm ist kleiner als die verlangten {druck["beschnitt_mm"]:g} mm (print.bleed_mm)')
    spine = pr.get('spine_mm')
    if spine is None and pr.get('paper_mm_per_page') is not None and seiten:
        spine = seiten * float(pr['paper_mm_per_page'])
    if spine is None and druck.get('papier_mm_je_seite') and seiten:
        papier = pr.get('paper') or 'white'
        if papier not in druck['papier_mm_je_seite']:
            b.f(f'Papier „{papier}“ gibt es bei {vorg["name"]} nicht ({", ".join(druck["papier_mm_je_seite"])})')
            return
        spine = seiten * druck['papier_mm_je_seite'][papier]
    if spine is None:
        if druck.get('ruecken') == 'nur_rechner':
            b.f(f'Rückenbreite angeben (print.spine_mm); sie nennt nur der Rechner von {vorg["name"]}')
        else:
            b.o('Rückenbreite nicht bestimmbar (Seitenzahl des Druck-PDF fehlt); Umschlagmaß nicht geprüft')
        return
    w, h = trim
    soll_b, soll_h = 2 * bleed + 2 * w + float(spine), 2 * bleed + h
    info = m['info']
    if 'breite_mm' not in info:
        return
    # Schnittmarken-Zugabe (slug) ist erlaubt: Maß nur nach unten zu klein ist ein Fehler
    if info['breite_mm'] < soll_b - TOL_MM or info['hoehe_mm'] < soll_h - TOL_MM:
        b.f(f'Umschlag {info["breite_mm"]:.1f} × {info["hoehe_mm"]:.1f} mm ist kleiner als nötig: '
            f'{soll_b:.1f} × {soll_h:.1f} mm (zweimal {w:g} mm Seite, Rücken {float(spine):.2f} mm, Beschnitt {bleed:g} mm)')
    elif abs(info['breite_mm'] - soll_b) > TOL_MM or abs(info['hoehe_mm'] - soll_h) > TOL_MM:
        b.h(f'Umschlag {info["breite_mm"]:.1f} × {info["hoehe_mm"]:.1f} mm, erwartet {soll_b:.1f} × {soll_h:.1f} mm '
            '(größer: Schnittmarken oder falsche Rückenbreite?)')
    min_dpi = druck.get('umschlag_dpi')
    if min_dpi and m['bilder_gemessen'] and m['min_ppi'] is not None and m['min_ppi'] < min_dpi:
        b.f(f'Ein Bild im Umschlag hat nur {m["min_ppi"]} ppi, verlangt sind {min_dpi}')


def pruefe(base, plattformen=None, dateien=None, vorgaben=None):
    """Liste der Ergebnisse je Plattform. Dateien: {innen, umschlag, epub} (relativ zum Buch oder absolut)."""
    cfg, daten = kontext(base)
    vorgaben = vorgaben if vorgaben is not None else lade_vorgaben()
    keys = plattformen or [str(p) for p in daten.get('plattformen') or []]
    dat = dict(daten.get('dateien') or {})
    dat.update({k: v for k, v in (dateien or {}).items() if v})
    pfade = {k: (Path(v) if Path(v).is_absolute() else Path(base) / v) for k, v in dat.items() if v}
    out = []
    for key in keys:
        if key not in vorgaben:
            out.append({'plattform': key, 'name': key, 'ergebnis': 'anpassen', 'vorgabe': {}, 'hinweise': [],
                        'fehler': [f'Keine Vorgaben für „{key}“ (möglich: {", ".join(sorted(vorgaben))})']})
            continue
        out.append(pruefe_plattform(base, key, vorgaben[key], cfg, daten, pfade))
    return out


def als_text(ergebnisse):
    lines = []
    for r in ergebnisse:
        lines.append(f'{r["name"]}: ' + {'passt': 'passt', 'anpassen': 'anpassen',
                                           'nicht_vollstaendig': 'nicht vollständig geprüft'}[r['ergebnis']])
        lines += [f'  anpassen: {t}' for t in r['fehler']] + [f'  Hinweis: {t}' for t in r['hinweise']]
    return '\n'.join(lines) or 'Keine Plattform gewählt (plugins/verlag/pruefung.yml → plattformen).'


def check(payload):
    """Prüfung des Plugins: (errors, hints). Fehler nur im Umfang edition und nur gegen geprüfte Vorgaben."""
    base = payload.get('book') or '.'
    scope = str(payload.get('scope') or 'project')
    errors, hints = [], []
    for r in pruefe(base):
        belegt = r['vorgabe'].get('status') == 'geprueft'
        for t in r['fehler']:
            (errors if scope == 'edition' and belegt else hints).append(f'{r["name"]}: anpassen: {t}')
        hints += [f'{r["name"]}: {t}' for t in r['hinweise']]
    return errors, hints


def main(argv=None):
    if argv is None and not sys.stdin.isatty() and len(sys.argv) == 1:
        try:
            payload = json.load(sys.stdin)
        except (ValueError, TypeError):
            payload = {}
        errors, hints = check(payload)
        print(json.dumps({'errors': errors, 'hints': hints}, ensure_ascii=False))
        return 0
    ap = argparse.ArgumentParser(description='Plattformprüfung für Self-Publishing (nur lesend, kein Hochladen).')
    ap.add_argument('buch')
    ap.add_argument('--plattform', action='append')
    ap.add_argument('--innen')
    ap.add_argument('--umschlag')
    ap.add_argument('--epub')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    res = pruefe(a.buch, a.plattform, {'innen': a.innen, 'umschlag': a.umschlag, 'epub': a.epub})
    print(json.dumps(res, ensure_ascii=False, indent=2) if a.json else als_text(res))
    return 0


if __name__ == '__main__':
    sys.exit(main())
