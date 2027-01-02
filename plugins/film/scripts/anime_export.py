#!/usr/bin/env python3
"""Plugin film: Produktionspaket für claude-make-an-anime exportieren (ploeffler/GhostWriter#523, Stufe 1).

Der Adapter liest den Buchstand (nur lesend) und das Storyboard des Films und schreibt ein Paket, das das
Zielsystem mit seinem eigenen Weg aufnimmt: `init --story story.md --references references`. Danach werden
`config/` und `prompts/` in das angelegte Projekt kopiert.

Das Paket enthält nur, was aus Buch, Storyboard und ausdrücklichen Angaben belegbar ist: Manuskriptauszug,
Figuren- und Ortsblätter, Besetzung, Stilbibel, Einstellungsplan mit Aufrufschätzung, Herkunftsmanifest.
Gestaltung (Keyframe- und Einstellungs-Prompts, Stimmen, Musik) steht als sichtbar offenes Pflichtfeld;
fehlende Angaben sammelt `docs/FEHLT.md`. Nichts wird erfunden, nichts bezahlt, nichts hochgeladen.

Daten und Aufrufe (`<buch>` = Buchordner):
  anime_export.py <buch> list [--film <film-id>]                  Kapitel, Abschnitte, Figuren, Orte, Referenzen zeigen
  anime_export.py <buch> export --film <film-id> [--kapitel ch-…] [--abschnitte sec-…,…] [--ziel trailer|szene|folge]
                                [--laufzeit SEK] [--sprache de|en] [--format 16:9|9:16|1:1]
                                [--referenzen ref-img-…,…] [--wiederholungen N] [--ausgabe ORDNER] [--force]
  anime_export.py <buch> verify <paketordner>                     Paket gegen den Buchstand prüfen (veraltet?)

Rückgabewerte von `export`: 0 = geschrieben, alle Angaben belegt; 3 = geschrieben, offene Angaben in
`docs/FEHLT.md`; 2 = nichts geschrieben. `verify`: 0 = aktuell, 1 = veraltet, 2 = nicht prüfbar.

Grenzen: kein Netz, kein Anbieteraufruf, kein Upload, kein Pilot, keine Änderung am Manuskript. Referenzbilder
werden nur örtlich kopiert; Freigabe- und Lizenzlage steht im Herkunftsmanifest und in `docs/FEHLT.md`.
"""
import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

PLUGIN_VERSION = '0.2.0'
AUSGABE = Path('exports') / 'film'
FILM_DATEN = Path('plugins') / 'film'

# Zielsystem, geprüft am 02.01.2027 an der Originalquelle (nur gelesen). Der Stand gehört ins Manifest,
# damit ein späterer Abgleich sieht, gegen welches Dateischema exportiert wurde.
ZIEL = {
    'name': 'claude-make-an-anime',
    'repo': 'makevoid/claude-make-an-anime',
    'url': 'https://github.com/makevoid/claude-make-an-anime',
    'commit': 'f2a480160283b5505da41b72f8c956c81b2d2e58',
    'stand': '2026-12-15',
    'version': '0.6.0',
    'lizenz': 'MIT',
    'geprueft_am': '2027-01-02',
    'aufnahme': 'init --project <projekt> --story story.md --references references, danach config/ und prompts/ kopieren',
}

ZIELE = ('trailer', 'szene', 'folge')
FORMATE = ('16:9', '9:16', '1:1')
FRONTMATTER = re.compile(r'\A---\n(.*?)\n---\n?', re.S)

# Beschriftungen und feste Sätze der erzeugten Dokumente. Die Sprache folgt dem Buch: der Manuskriptauszug
# bleibt in der Buchsprache, die Hülle ist übersetzt.
TXT = {
    'de': {
        'plan_titel': 'Produktionsplan (Zielsystem {ziel})',
        'brief': 'Auftrag und Freigabegrenze',
        'quelle': 'Quelle',
        'ziel': 'Ziel',
        'laufzeit': 'Ziellaufzeit',
        'laufzeit_storyboard': 'Länge nach Storyboard',
        'sprache': 'Sprache',
        'format': 'Format',
        'bildrate': 'Bildrate',
        'abschnitte': 'Gewählte Abschnitte',
        'figuren': 'Figuren',
        'orte': 'Schauplätze',
        'referenzen': 'Ausdrücklich gewählte Referenzen',
        'stil': 'Stilvorgaben',
        'besetzung': 'Besetzung',
        'profile': 'Figurenprofile (wörtlich aus dem Buch)',
        'alter': 'Alter', 'kurz': 'Kurz', 'aussehen': 'Aussehen', 'merkmale': 'Merkmale',
        'sprechweise': 'Sprechweise',
        'einstellungen': 'Einstellungen',
        'aufrufe': 'Geschätzte Aufrufe',
        'budget': 'Budget und Wiederholungsgrenze',
        'pruefung': 'Prüfung und Auslieferung',
        'offen': 'Offene Angaben',
        'herkunft': 'Herkunft',
        'keine': 'keine',
        'unbekannt': 'unbekannt',
        'fehlt': 'fehlt',
        'offen_marker': 'OFFEN',
        'stimme_offen': 'OFFEN: Stimme wählen (eine Stimme je Figur, Zielsystem: ElevenLabs)',
        'prompt_offen': 'OFFEN: Prompt fehlt und ist aus dem Buchstand nicht ableitbar (docs/FEHLT.md)',
        'stil_fehlt': 'OFFEN: Stilbibel fehlt (images/stil.yml im Buch anlegen). {{STYLE}} bleibt bis dahin leer.',
        'kein_preis': 'Preis unbekannt: die Preisseite des Anbieters vor dem ersten Aufruf prüfen (nichts geschätzt)',
        'erlaubt': ('Was diese Ausgabe erlaubt: Dateien in diesem Ordner. Nichts weiter. Kein bezahlter Aufruf, kein Upload,\n'
                    'kein Pilot, keine Veröffentlichung, keine Änderung am Manuskript. Referenzfreigabe, Freigabe der externen\n'
                    'Verarbeitung, Produktions- und Kostenfreigabe und Veröffentlichung bleiben getrennte Handlungen.'),
        'zaehlweise': ('Zählweise: aus dem Storyboard, nicht aus Modellrouting. Welches Modell eine Einstellung erhält,\n'
                       'entscheidet das Zielsystem beim Lauf; die Aufrufzahl oben bleibt davon unberührt.'),
        'rechenweg': ('Rechenweg: Erstlauf plus Wiederholungen je Posten ergibt die Höchstzahl der Aufrufe; abgelehnte und\n'
                      'fehlgeschlagene Aufrufe zählen mit, solange die Abbuchung unbekannt ist (`film_tools.py budget`).\n'
                      'Die Obergrenze ist kein Auftrag: jeder Aufruf braucht die ausdrückliche Bestätigung im Chat.'),
        'obergrenze': 'Obergrenze',
        'preis': 'Preis je Aufruf',
        'wiederholungen': 'Wiederholungen',
        'erstlauf': 'Erstlauf ohne Wiederholung',
        'aufrufe_zahl': 'Aufrufe',
        'pruefschritte': ('- Vor dem ersten bezahlten Aufruf: Figurenblätter auf Gesicht, Alter, Ausstattung und Stil prüfen;\n'
                          '  Stimmen anhören; Keyframes gegen die Einstellung ansehen; Einstellungen auf Bewegung, Anschluss und\n'
                          '  Lippenbewegungen sichten. Messungen ersetzen die Sichtung nicht.'),
        'auslieferung': '- Auslieferung durch das Zielsystem: Film, Blätter, Plan. Dieses Paket enthält keinen Film.',
        'laenge': 'Länge',
        'fehlt_kopf': ('Jede Zeile nennt, was fehlt, wo es erwartet wird und was es blockiert. Nichts davon ist ergänzt\n'
                       'oder geschätzt: offene Angaben bleiben offen, bis sie im Buch stehen.'),
        'fehlt_spalten': ['Angabe', 'Wo', 'Warum nötig', 'Wer'],
        'paket_titel': 'Produktionspaket für {ziel}',
        'aufnehmen': 'Aufnehmen',
        'aufnehmen_text': ('Danach `config/` und `prompts/` in das Projekt kopieren (`config/style.md`, `config/cast.yml`,\n'
                           '`config/generations.rb`, `prompts/<lauf>/…`). `docs/PLAN.md` ist die Vorlage des Zielsystems mit\n'
                           'den belegten Angaben aus dem Buch.'),
        'belegt': 'Was belegt ist und was offen bleibt',
        'belegt_text': ('- Belegt: Manuskriptauszug, Figurenblätter, Ortsblätter, Besetzung mit Namen und Alter, Stilbibel,\n'
                        '  Einstellungsliste, Aufrufzählung, Herkunft.\n'
                        '- Offen und als offen markiert: Keyframe- und Einstellungs-Prompts, Stimmen, Musik. Die Liste steht\n'
                        '  in `docs/FEHLT.md`.'),
        'grenzen': 'Grenzen',
        'grenzen_text': ('- Das Paket enthält Manuskripttext und womöglich private Fotos. Es bleibt beim Buch: nicht\n'
                         '  veröffentlichen, nicht in ein öffentliches Repository legen, nicht ohne ausdrückliche Freigabe\n'
                         '  hochladen.\n'
                         '- Kein Anbieteraufruf, kein Pilot, keine Kosten: `export` liest nur und schreibt Dateien.\n'
                         '- Preise nennt das Zielsystem nicht; vor dem ersten Aufruf die Preisseite des Anbieters prüfen.'),
        'story_kopf': 'Manuskriptauszug aus {titel}',
        'erzeugt': 'Erzeugt am {stand} vom Plugin film {version} (ploeffler/GhostWriter#523) aus {quelle}. Zielsystem {ziel} {zielversion} ({lizenz}), geprüft am {geprueft}.',
    },
    'en': {
        'plan_titel': 'Production plan (target system {ziel})',
        'brief': 'Brief and approval scope',
        'quelle': 'Source',
        'ziel': 'Target',
        'laufzeit': 'Target runtime',
        'laufzeit_storyboard': 'Storyboard length',
        'sprache': 'Language',
        'format': 'Format',
        'bildrate': 'Frame rate',
        'abschnitte': 'Selected sections',
        'figuren': 'Characters',
        'orte': 'Locations',
        'referenzen': 'Explicitly selected references',
        'stil': 'Style',
        'besetzung': 'Cast',
        'profile': 'Character profiles (verbatim from the book)',
        'alter': 'Age', 'kurz': 'Short', 'aussehen': 'Appearance', 'merkmale': 'Traits',
        'sprechweise': 'Speech',
        'einstellungen': 'Shots',
        'aufrufe': 'Estimated calls',
        'budget': 'Budget and retry allowance',
        'pruefung': 'Review and delivery',
        'offen': 'Missing information',
        'herkunft': 'Provenance',
        'keine': 'none',
        'unbekannt': 'unknown',
        'fehlt': 'missing',
        'offen_marker': 'OPEN',
        'stimme_offen': 'OPEN: cast a voice (one per character, target system: ElevenLabs)',
        'prompt_offen': 'OPEN: prompt missing and not derivable from the book (docs/FEHLT.md)',
        'stil_fehlt': 'OPEN: style bible missing (add images/stil.yml to the book). {{STYLE}} stays empty until then.',
        'kein_preis': 'price unknown: check the provider price page before the first call (nothing estimated)',
        'erlaubt': ('What this export allows: the files in this folder. Nothing else. No paid call, no upload, no pilot,\n'
                    'no publication, no change to the manuscript. Reference clearance, clearance for external processing,\n'
                    'production and cost approval and publication stay separate acts.'),
        'zaehlweise': ('Counting is from the storyboard, not from model routing. Which model a shot receives is decided by\n'
                       'the target system at run time; the call count above does not change with it.'),
        'rechenweg': ('Arithmetic: first pass plus retries per item gives the maximum number of calls; rejected and failed\n'
                      'calls count while the actual charge is unknown (`film_tools.py budget`).\n'
                      'The ceiling is not an order: every call needs the explicit confirmation in chat.'),
        'obergrenze': 'Ceiling',
        'preis': 'Price per call',
        'wiederholungen': 'Retries',
        'erstlauf': 'First pass without retries',
        'aufrufe_zahl': 'calls',
        'pruefschritte': ('- Before the first paid call: check the character sheets for face, age, outfit and style; listen to\n'
                          '  the voices; look at the keyframes against the shot; review the shots for motion, continuity and\n'
                          '  lip-sync. Measurements do not replace the review.'),
        'auslieferung': '- Delivery by the target system: film, sheets, plan. This package contains no film.',
        'laenge': 'Length',
        'fehlt_kopf': ('Each row names what is missing, where it is expected and what it blocks. None of it is filled in or\n'
                       'estimated: open items stay open until they stand in the book.'),
        'fehlt_spalten': ['Item', 'Where', 'Why needed', 'Owner'],
        'paket_titel': 'Production package for {ziel}',
        'aufnehmen': 'Adopting it',
        'aufnehmen_text': ('Then copy `config/` and `prompts/` into the project (`config/style.md`, `config/cast.yml`,\n'
                           '`config/generations.rb`, `prompts/<run>/…`). `docs/PLAN.md` is the target system template with\n'
                           'the facts proven by the book.'),
        'belegt': 'What is proven and what stays open',
        'belegt_text': ('- Proven: manuscript excerpt, character sheets, location sheets, cast with names and age, style\n'
                        '  bible, shot list, call count, provenance.\n'
                        '- Open and marked as open: keyframe and shot prompts, voices, music. The list is in `docs/FEHLT.md`.'),
        'grenzen': 'Limits',
        'grenzen_text': ('- The package holds manuscript text and possibly private photos. It stays with the book: do not\n'
                         '  publish it, do not put it in a public repository, do not upload it without explicit approval.\n'
                         '- No provider call, no pilot, no cost: `export` only reads and writes files.\n'
                         '- The target system does not quote prices; check the provider price page before the first call.'),
        'story_kopf': 'Manuscript excerpt from {titel}',
        'erzeugt': 'Created on {stand} by plugin film {version} (ploeffler/GhostWriter#523) from {quelle}. Target system {ziel} {zielversion} ({lizenz}), checked on {geprueft}.',
    },
}


class ExportError(Exception):
    """Eingabe unbrauchbar: es wird nichts geschrieben."""


# ---------- Lesen ----------

def read_yaml(path, default=None):
    path = Path(path)
    if not path.is_file():
        return default
    try:
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
    except yaml.YAMLError as exc:
        raise ExportError(f'{path} ist kein gültiges YAML: {exc}')
    return default if data is None else data


def read_text(path):
    return Path(path).read_text(encoding='utf-8')


def split_frontmatter(text):
    m = FRONTMATTER.match(text)
    if not m:
        return {}, text
    try:
        head = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        head = {}
    return (head if isinstance(head, dict) else {}), text[m.end():]


def manuscript(text):
    """Manuskript eines Abschnitts: alles nach „## Manuskript“ (wie scripts/sections.py im Kern)."""
    marker = '\n## Manuskript\n'
    return text.split(marker, 1)[1].strip() if marker in text else ''


def sha256_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(65536), b''):
            h.update(block)
    return h.hexdigest()


def load_book(book):
    book = Path(book)
    if not (book / 'ghostwriter.yml').is_file():
        raise ExportError(f'{book} ist kein Buchordner (ghostwriter.yml fehlt)')
    cfg = read_yaml(book / 'ghostwriter.yml') or {}
    project = cfg.get('project') or {}
    chapters = []
    for ch in ((cfg.get('structure') or {}).get('chapters') or []):
        if not isinstance(ch, dict) or not ch.get('id'):
            continue
        sections = [s for s in (ch.get('sections') or []) if isinstance(s, dict) and s.get('id')]
        chapters.append({'id': ch['id'], 'title': ch.get('title') or '', 'path': ch.get('path') or '', 'sections': sections})
    if not chapters:
        chapters = _chapters_from_disk(book)
    sprache = str(project.get('language') or '').strip().lower()
    return {
        'pfad': book,
        'titel': project.get('title') or '',
        'sprache': sprache if sprache in TXT else 'de',
        'sprache_roh': project.get('language') or '',
        'chapters': chapters,
    }


def _chapters_from_disk(book):
    """Rückfall, wenn ghostwriter.yml keine Gliederung trägt: Kapitelordner mit Abschnittsdateien lesen."""
    chapters = []
    for folder in sorted((Path(book) / 'chapters').glob('*')):
        if not folder.is_dir():
            continue
        sections = []
        for f in sorted((folder / 'sections').glob('*.md')):
            head, _ = split_frontmatter(read_text(f))
            if head.get('id'):
                sections.append({'id': head['id'], 'title': head.get('title') or '', 'path': str(f.relative_to(book))})
        chapters.append({'id': folder.name, 'title': folder.name, 'path': str(folder.relative_to(book)), 'sections': sections})
    return chapters


def all_sections(book):
    for ch in book['chapters']:
        for s in ch['sections']:
            yield ch, s


def section_path(book, entry):
    rel = entry.get('path')
    if rel and (book['pfad'] / rel).is_file():
        return book['pfad'] / rel
    for folder in (book['pfad'] / 'chapters').glob('*/sections'):
        for f in folder.glob('*.md'):
            head, _ = split_frontmatter(read_text(f))
            if head.get('id') == entry.get('id'):
                return f
    return None


def pick_sections(book, kapitel, abschnitte):
    """Auswahl auflösen: Abschnitte einzeln (ID oder Nummer) oder alle eines Kapitels, in Buchreihenfolge."""
    wanted_sections = {a.strip() for a in (abschnitte or '').split(',') if a.strip()}
    wanted_chapters = {k.strip() for k in (kapitel or []) if k.strip()}
    if not wanted_sections and not wanted_chapters:
        raise ExportError('Keine Auswahl: --kapitel <ch-…> oder --abschnitte <sec-…,…> angeben (`list` zeigt die Auswahl)')
    unbekannt = wanted_chapters - {ch['id'] for ch in book['chapters']}
    if unbekannt:
        raise ExportError(f'Unbekannte Kapitel: {", ".join(sorted(unbekannt))}')
    chosen, gefunden = [], set()
    for ch, entry in all_sections(book):
        path = section_path(book, entry)
        number = str((split_frontmatter(read_text(path))[0] or {}).get('number') or '') if path else ''
        if ch['id'] in wanted_chapters or entry['id'] in wanted_sections or number in wanted_sections:
            gefunden.add(entry['id'])
            if number:
                gefunden.add(number)
            if entry['id'] not in [c[1]['id'] for c in chosen]:
                chosen.append((ch, entry))
    unbekannt = wanted_sections - gefunden
    if unbekannt:
        raise ExportError(f'Unbekannte Abschnitte: {", ".join(sorted(unbekannt))} (`list` zeigt die Auswahl)')
    if not chosen:
        raise ExportError('Die Auswahl enthält keinen Abschnitt')
    return chosen


def load_sections(book, chosen):
    out = []
    for ch, entry in chosen:
        path = section_path(book, entry)
        head, text = split_frontmatter(read_text(path)) if path else ({}, '')
        body = manuscript(text)
        out.append({
            'id': entry['id'],
            'nummer': str(head.get('number') or ''),
            'titel': head.get('title') or entry.get('title') or '',
            'pfad': str(path.relative_to(book['pfad'])) if path else None,
            'sha256': sha256_file(path) if path else None,
            'figuren': list(head.get('characters') or []),
            'freigegeben': bool(((head.get('approvals') or {}).get('section'))),
            'veraltet': (head.get('stale') or {}).get('reason'),
            'kapitel': ch['id'],
            'kapitel_titel': ch['title'],
            'manuskript': body,
            'leer': not body,
        })
    return out


def load_characters(book, ids):
    out = []
    for cid in ids:
        path = book['pfad'] / 'characters' / f'{cid}.md'
        head = {}
        if path.is_file():
            head, _ = split_frontmatter(read_text(path))
        out.append({
            'id': cid,
            'name': head.get('name') or '',
            'rolle': head.get('role') or '',
            'alter': str(head.get('age') or ''),
            'kurz': head.get('short') or '',
            'erscheinung': head.get('appearance') or '',
            'bildbeschreibung': head.get('visual') or '',
            'merkmale': list(head.get('traits') or []),
            'sprechweise': head.get('voice') or '',
            'portrait': head.get('portrait') or '',
            'profil': str(path.relative_to(book['pfad'])) if path.is_file() else None,
            'sha256': sha256_file(path) if path.is_file() else None,
        })
    return out


def book_characters(book):
    """Alle Figurenprofile des Buchs (characters/<id>.md) mit Name, für den Abgleich mit dem Storyboard."""
    out = []
    folder = Path(book['pfad']) / 'characters'
    for f in sorted(folder.glob('*.md')) if folder.is_dir() else []:
        head, _ = split_frontmatter(read_text(f))
        if head.get('id'):
            out.append({'id': head['id'], 'name': head.get('name') or ''})
    return out


def film_characters(book, film, sections):
    """Besetzung: Figuren der Abschnitte plus Figuren des Storyboards, über den Namen zugeordnet."""
    ids = []
    for s in sections:
        for cid in s['figuren']:
            if cid not in ids:
                ids.append(cid)
    bekannt = {c['name']: c['id'] for c in book_characters(book) if c['name']}
    ohne_profil = []
    for c in film['characters']:
        name = (c.get('name') or '').strip()
        if not name:
            continue
        cid = bekannt.get(name)
        if cid and cid not in ids:
            ids.append(cid)
        elif not cid:
            ohne_profil.append(name)
    return ids, ohne_profil


def load_places(book, section_ids):
    """Schauplätze zu den gewählten Abschnitten (story/places.yml); ohne Auswahl alle."""
    data = read_yaml(book['pfad'] / 'story' / 'places.yml', {}) or {}
    out = []
    for p in (data.get('places') or []):
        if not isinstance(p, dict) or not p.get('id'):
            continue
        alle = [s for s in (p.get('sections') or [])]
        used = alle if section_ids is None else [s for s in alle if s in section_ids]
        if used or section_ids is None:
            out.append({'id': p['id'], 'name': p.get('name') or '', 'art': p.get('kind') or '',
                        'kurz': p.get('short') or '', 'abschnitte': used})
    return out


def load_style(book):
    path = book['pfad'] / 'images' / 'stil.yml'
    data = read_yaml(path, None)
    return {'pfad': str(path.relative_to(book['pfad'])) if path.is_file() else None,
            'sha256': sha256_file(path) if path.is_file() else None,
            'daten': data if isinstance(data, dict) else None}


def load_references(book, ids):
    out = []
    for rid in ids:
        yml = book['pfad'] / 'reference-images' / f'{rid}.yml'
        if not yml.is_file():
            raise ExportError(f'Referenzbild {rid} fehlt ({yml.relative_to(book["pfad"])})')
        data = read_yaml(yml, {}) or {}
        bild = None
        for ext in ('.png', '.jpg', '.jpeg', '.webp'):
            cand = book['pfad'] / 'reference-images' / f'{rid}{ext}'
            if cand.is_file():
                bild = cand
                break
        if bild is None:
            raise ExportError(f'Referenzbild {rid}: Bilddatei fehlt unter reference-images/')
        links = [f'{l.get("kind")}:{l.get("id")}' for l in (data.get('links') or []) if isinstance(l, dict)]
        personen = [l.split(':', 1)[1] for l in links if l.startswith('person:')]
        out.append({
            'id': rid,
            'datei': str(bild.relative_to(book['pfad'])),
            'sha256': sha256_file(bild),
            'bild': bild,
            'endung': bild.suffix.lower(),
            'bildunterschrift': data.get('caption') or '',
            'beschreibung': data.get('description') or '',
            'rollen': list(data.get('roles') or []),
            'status': data.get('status') or '',
            'herkunft': data.get('origin') or '',
            'lizenz': data.get('license') or '',
            'einverstaendnis': data.get('consent') or '',
            'figuren': personen,
            'links': links,
        })
    return out


def load_film(book, film_id):
    if not film_id or '/' in film_id or film_id.startswith('.'):
        raise ExportError(f'Ungültige Film-ID: {film_id!r}')
    folder = book['pfad'] / FILM_DATEN / film_id
    path = folder / 'film.yml'
    if not path.is_file():
        raise ExportError(f'Kein Storyboard: {path.relative_to(book["pfad"])} fehlt (zuerst `film_tools.py init` nutzen)')
    film = read_yaml(path, {}) or {}
    if not isinstance(film, dict):
        raise ExportError(f'{path} ist kein Storyboard')
    budget = read_yaml(folder / 'budget.yml', {}) or {}
    return {
        'id': film.get('id') or film_id,
        'titel': film.get('title') or '',
        'fps': film.get('fps') or 24,
        'format': ((film.get('format') or {}).get('ratio') if isinstance(film.get('format'), dict) else None) or None,
        'characters': [c for c in (film.get('characters') or []) if isinstance(c, dict)],
        'shots': [s for s in (film.get('shots') or []) if isinstance(s, dict)],
        'dialog': [d for d in (film.get('dialogue') or []) if isinstance(d, dict)],
        'musik': film.get('music') or {},
        'quelle': str(path.relative_to(book['pfad'])),
        'sha256': sha256_file(path),
        'budget': budget if isinstance(budget, dict) else {},
        'budget_sha256': sha256_file(folder / 'budget.yml') if (folder / 'budget.yml').is_file() else None,
    }


SCHEMA = re.compile(r'^[a-z][a-z0-9+.-]*://', re.I)
SCP_FORM = re.compile(r'^[^:@/\s]+@(?P<host>[^:/\s]+):(?P<pfad>.+)$')


def repository_slug(url):
    """Nur „owner/repo“ aus einer Remote-Adresse („https://x-access-token:TOKEN@github.com/o/r.git“ → „o/r“).

    Geklonte Ordner tragen im Remote oft Zugangsdaten; die gehören in kein Manifest, in keine Ausgabe und in
    keinen Commit. Erkannt werden https, ssh, git, die scp-Form und lokale Pfade (dort: keine Angabe).
    """
    if not url or not str(url).strip():
        return None
    text = str(url).strip()
    m = SCP_FORM.match(text)
    if m:
        text = f'{m.group("host")}/{m.group("pfad")}'
    elif SCHEMA.match(text):
        text = SCHEMA.sub('', text, count=1)
    elif text.startswith(('/', './', '../', '~')) or ':' not in text.split('/', 1)[0]:
        return None                      # lokaler Pfad: keine Owner/Repo-Angabe erfinden
    text = text.split('#', 1)[0].split('?', 1)[0]
    kopf, _, rest = text.partition('/')
    if '@' in kopf:
        kopf = kopf.rsplit('@', 1)[1]    # Benutzer, Passwort und Token fallen weg
    teile = [t for t in f'{kopf}/{rest}'.split('/') if t]
    if len(teile) >= 3:
        teile = teile[1:]                # Host weg: es bleibt owner/repo
    if not teile:
        return None
    slug = '/'.join(teile[:2])
    return slug[:-4] if slug.endswith('.git') else slug


def git_state(book):
    """Herkunft aus Git. Der eigene Ausgabeordner zählt nicht als Änderung, sonst wäre jedes Paket sofort schmutzig."""
    def run(*args):
        try:
            out = subprocess.run(['git', '-C', str(book['pfad']), *args], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return None
        return out.stdout.strip() if out.returncode == 0 else None
    return {
        'commit': run('rev-parse', 'HEAD'),
        'branch': run('rev-parse', '--abbrev-ref', 'HEAD'),
        'repository': repository_slug(run('config', '--get', 'remote.origin.url')),
        # Git fasst einen ganz neuen Ordner als `?? exports/` zusammen: deshalb der oberste Ordner.
        'schmutzig': any(not zeile[3:].lstrip('"').startswith(AUSGABE.parts[0])
                         for zeile in (run('status', '--porcelain') or '').splitlines() if zeile.strip()),
    }


# ---------- Ableiten ----------

def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def cast_id(char_id):
    """Besetzungs-ID im Zielsystem: Figuren-ID ohne Präfix char-."""
    return char_id[5:] if char_id.startswith('char-') else char_id


def shot_frames(shot, fps):
    dur = num(shot.get('duration'))
    return int(round(dur * fps)) if dur and dur > 0 else None


def shot_is_colour(shot):
    return bool(shot.get('color')) and not shot.get('start_image')


def estimate(film, characters, places, references, sections):
    """Aufrufe und Sekunden aus dem Plan zählen. Keine Preise: die stehen nur in der Preisseite des Anbieters."""
    shots = [s for s in film['shots'] if s.get('id')]
    video = [s for s in shots if not shot_is_colour(s)]
    keyframes = list(video)
    endframes = [s for s in video if s.get('end_image')]
    sekunden = sum((num(s.get('native_seconds')) or num(s.get('duration')) or 0.0) for s in video)
    linien = len([d for d in film['dialog'] if d.get('text')])
    score_sekunden = sum((num(s.get('duration')) or 0.0) for s in shots)
    return {
        'figurenblaetter': len(characters),
        'ortsblaetter': len(places),
        'bildbearbeitungen': len(references),
        'keyframes': len(keyframes),
        'schlussbilder': len(endframes),
        'videoaufnahmen': len(video),
        'videosekunden': round(sekunden, 2),
        'dialogzeilen': linien,
        'pruefzeilen': linien,
        'score_stuecke': 1 if shots else 0,
        'score_sekunden': round(score_sekunden, 2),
        'abschnitte': len(sections),
        'einstellungen': len(shots),
    }


MEDIUM = {'foto': ('Foto', 'photo'), 'comic': ('Comic', 'comic'), 'illustration': ('Illustration', 'illustration'),
          'aquarell': ('Aquarell', 'watercolour'), 'frei': ('freie Gestaltung', 'free treatment')}


def stil_absatz(style, lang):
    """Stilbibel als ein Absatz aus images/stil.yml — wörtlich aus dem Buch, nichts ergänzt."""
    data = style.get('daten') or {}
    de = lang == 'de'
    teile = []
    freitext = str(data.get('freitext') or '').strip()
    if freitext:
        teile.append(freitext if freitext.endswith('.') else freitext + '.')
    medium = MEDIUM.get(str(data.get('medium') or '').strip())
    kurz = [medium[0 if de else 1] if medium else str(data.get('medium') or ''),
            str(data.get('realismus') or ''), str(data.get('farbigkeit') or '')]
    kurz = [k.strip() for k in kurz if k.strip()]
    if kurz:
        teile.append(', '.join(kurz) + '.')
    for key, label in (('licht', ('Licht', 'Light')), ('ausschnitt', ('Ausschnitt', 'Framing')),
                       ('hintergrund', ('Hintergrund', 'Background'))):
        wert = str(data.get(key) or '').strip()
        if wert:
            teile.append(f'{label[0 if de else 1]}: {wert}.')
    merkmale = [str(v).strip() for v in (data.get('merkmale') or []) if str(v).strip()]
    if merkmale:
        teile.append(('Merkmale: ' if de else 'Traits: ') + ', '.join(merkmale) + '.')
    ausschluesse = [str(v).strip() for v in (data.get('ausschluesse') or []) if str(v).strip()]
    if ausschluesse:
        teile.append(('Nicht im Bild: ' if de else 'Not in the image: ') + ', '.join(ausschluesse) + '.')
    return ' '.join(teile)


def figurenblatt(char, lang, stil_text):
    """Figurenblatt-Prompt aus dem Profil. Fehlende Felder stehen als offener Marker im Prompt."""
    fehlt = TXT[lang]['offen_marker']
    zeilen = ['Character design sheet. {{STYLE}}', '']
    kopf = f'The character: {char["name"] or char["id"]}'
    if char['rolle']:
        kopf += f' ({char["rolle"]})'
    zeilen.append(kopf + '.')
    zeilen.append(f'Age: {char["alter"] or "[" + fehlt + ": age]"}')
    if char['kurz']:
        zeilen.append(f'Short: {char["kurz"]}')
    zeilen.append(f'Appearance: {char["erscheinung"] or "[" + fehlt + ": appearance]"}')
    if char['bildbeschreibung']:
        zeilen.append(f'Visual: {char["bildbeschreibung"]}')
    if char['merkmale']:
        zeilen.append('Traits: ' + ', '.join(str(m) for m in char['merkmale']))
    zeilen += [
        '',
        'Layout on a plain light-grey background: full-body front, three-quarter, profile and back views in a row, '
        'plus one large front-view head close-up and three expressions. Same outfit in every view, consistent scale, '
        'whole silhouette inside the frame with margins.',
        'No text, labels, name tags, colour swatches, numbers, logos or watermarks; no extra characters.',
    ]
    if stil_text:
        zeilen.append('')
        zeilen.append(f'(Style bible, from the book: {stil_text})')
    return '\n'.join(zeilen) + '\n'


def ortsblatt(place, lang, stil_text):
    fehlt = TXT[lang]['offen_marker']
    zeilen = ['Location painting. {{STYLE}}', '']
    kopf = f'The location: {place["name"] or place["id"]}'
    if place['art']:
        kopf += f' ({place["art"]})'
    zeilen.append(kopf + '.')
    zeilen.append(f'One wide view, no people: {place["kurz"] or "[" + fehlt + ": description]"}')
    zeilen += [
        '',
        'Plain unmarked surfaces: no text, no labels, no posters, no signs, no watermark, no people.',
    ]
    if stil_text:
        zeilen.append('')
        zeilen.append(f'(Style bible, from the book: {stil_text})')
    return '\n'.join(zeilen) + '\n'


def refs_for_character(references, char_id):
    return [r for r in references if char_id in r['figuren']]


def cast_yaml(cast, references, lang):
    zeilen = [
        '# Besetzung aus dem Buchprofil (Plugin film, ploeffler/GhostWriter#523).',
        '# Je Figur eine Stimme im Zielsystem eintragen: voice, stability, similarity_boost.',
        '# ref verweist auf den Identitätslauf aus config/generations.rb.',
    ]
    for char in cast:
        refs = refs_for_character(references, char['id'])
        zeilen.append(f'{cast_id(char["id"])}:')
        zeilen.append(f'  name: {json.dumps(char["name"] or char["id"], ensure_ascii=False)}')
        zeilen.append(f'  voice: {json.dumps(TXT[lang]["stimme_offen"], ensure_ascii=False)}')
        zeilen.append(f'  ref: {sheet_run(char["id"])}')
        if refs:
            zeilen.append('  photos:')
            for r in refs:
                zeilen.append(f'    - {json.dumps(reference_target(r, char["id"]), ensure_ascii=False)}')
    return '\n'.join(zeilen) + '\n'


def sheet_run(char_id_value):
    return f'{cast_id(char_id_value)}-ref-v1'


def place_run(place_id):
    return f'{place_id[3:] if place_id.startswith("pl-") else place_id}-loc-v1'


def reference_target(ref, char_id_value):
    return f'references/{cast_id(char_id_value)}/{ref["id"]}{ref["endung"]}'


def reference_targets(ref, cast_ids):
    """Alle Kopien einer Referenz: je beteiligter Besetzungsfigur ein Ordner, sonst ein gemeinsamer Pfad.

    Ein Bild kann mehreren Personen zugeordnet sein (#417). Jede Figur braucht ihren Pfad im Paket,
    sonst zeigt `cast.yml` für die zweite Figur ins Leere."""
    betroffen = [c for c in (cast_ids or []) if c in ref['figuren']]
    if not betroffen:
        return [f'references/{ref["id"]}{ref["endung"]}']
    return [reference_target(ref, c) for c in betroffen]


def scene_run(film):
    name = re.sub(r'[^a-z0-9-]+', '-', str(film['id']).lower()).strip('-') or 'szene'
    return f'{name}-s01'


def generations_rb(film, cast, places, references, frames, lang):
    zeilen = [
        f'# Erzeugt vom Plugin film (ghostwriter-plugins, ploeffler/GhostWriter#523) aus {film["quelle"]}.',
        '# Läufe: Identitätsläufe (Blätter) zuerst, dann die Szene. `photos:` nur für ausdrücklich gewählte Referenzen.',
    ]
    for char in cast:
        refs = refs_for_character(references, char['id'])
        zeilen.append(f'# {char["name"] or char["id"]}: {len(refs)} Referenz(en) aus dem Buch')
        if refs:
            pfade = ', '.join(json.dumps(reference_target(r, char['id']), ensure_ascii=False) for r in refs)
            zeilen.append(f'  {json.dumps(sheet_run(char["id"]), ensure_ascii=False)} => {{ steps: [Steps::RefBase], photos: [{pfade}] }},')
        else:
            zeilen.append(f'  {json.dumps(sheet_run(char["id"]), ensure_ascii=False)} => {{ steps: [Steps::RefBase] }},')
    for place in places:
        zeilen.append(f'  {json.dumps(place_run(place["id"]), ensure_ascii=False)} => {{ steps: [Steps::RefBase] }},')
    if frames:
        zeilen.append(f'  {json.dumps(scene_run(film), ensure_ascii=False)} => {{')
        zeilen.append('    steps: [Steps::Dialogue, Steps::Music, Steps::Mix, Steps::Keyframes, Steps::Shots, Steps::Overlay],')
        zeilen.append(f'    **scene({frames})')
        zeilen.append('  }')
    else:
        zeilen.append(f'# {TXT[lang]["offen_marker"]}: Szenenlänge unbekannt (keine Einstellungen mit Dauer im Storyboard)')
    body = '\n'.join(zeilen) + '\n'
    head = '{\n'
    tail = '}\n'
    inner = body.split('\n')
    # Die Läufe stehen in einem Ruby-Hash: öffnende und schließende Klammer selbst setzen.
    return head + '\n'.join(inner) + tail


def keyframes_yaml(film, cast, places, lang):
    refs_by_shot = {}
    for shot in film['shots']:
        if not shot.get('id'):
            continue
        wer = []
        for name in (shot.get('characters') or []):
            match = next((c for c in cast if c['name'] == name), None)
            if match:
                wer.append(sheet_run(match['id']))
        ort = next((p for p in places if p['name'] == shot.get('location')), None)
        if ort:
            wer.append(place_run(ort['id']))
        refs_by_shot[shot['id']] = wer
    zeilen = [
        f'# Keyframes zu {film["quelle"]}, Grundgerüst aus dem Storyboard (Plugin film, #523).',
        '# refs nennen die Blätter, aus denen der Keyframe bearbeitet wird; base: false heißt: kein fertiges Bild.',
        f'# {TXT[lang]["offen_marker"]}: die Prompts fehlen und sind Gestaltung. Sie stehen in docs/PLAN.md zur Abnahme.',
    ]
    offen = []
    for shot in film['shots']:
        sid = shot.get('id')
        if not sid or shot_is_colour(shot):
            continue
        refs = refs_by_shot.get(sid) or []
        zeilen.append(f'{sid}:')
        zeilen.append('  base: false')
        if refs:
            zeilen.append('  refs: [' + ', '.join(refs) + ']')
        zeilen.append(f'  prompt: {json.dumps(TXT[lang]["prompt_offen"], ensure_ascii=False)}')
        offen.append(sid)
        if shot.get('end_image'):
            zeilen.append(f'{sid}-ende:')
            zeilen.append(f'  base: {sid}')
            zeilen.append(f'  prompt: {json.dumps(TXT[lang]["prompt_offen"], ensure_ascii=False)}')
            offen.append(f'{sid}-ende')
    if len(offen) == 1:
        zeilen.append(f'# offen: {offen[0]}')
    elif offen:
        zeilen.append('# offen: ' + ', '.join(offen))
    return '\n'.join(zeilen) + '\n'


def shots_yaml(film, lang):
    fps = num(film['fps']) or 24
    zeilen = [
        f'# Einstellungen zu {film["quelle"]}, aus dem Storyboard abgeleitet (Plugin film, #523).',
        f'# frames = duration × {fps:g} fps; seconds = native_seconds der Aufnahme, retime bei Überlänge.',
        f'# {TXT[lang]["offen_marker"]}: die Prompts fehlen und sind Gestaltung (docs/PLAN.md).',
        '# audio: je Dialogzeile die Besetzungs-ID eintragen, sobald die Stimmen stehen.',
    ]
    for shot in film['shots']:
        sid = shot.get('id')
        if not sid:
            continue
        zeilen.append(f'- name: {sid}')
        if shot_is_colour(shot):
            farbe = shot.get('color') or '#000000'
            zeilen.append(f'  color: {json.dumps(str(farbe), ensure_ascii=False)}')
            frames = shot_frames(shot, fps)
            zeilen.append(f'  frames: {frames or 0}')
            continue
        zeilen.append(f'  image: {sid}')
        if shot.get('end_image'):
            zeilen.append(f'  end_image: {sid}-ende')
        frames = shot_frames(shot, fps)
        zeilen.append(f'  frames: {frames if frames else 0}')
        native = num(shot.get('native_seconds'))
        dur = num(shot.get('duration'))
        if native:
            zeilen.append(f'  seconds: {native:g}')
            if dur and native > dur + 1e-9:
                zeilen.append('  retime: true')
        zeilen.append(f'  prompt: {json.dumps(TXT[lang]["prompt_offen"], ensure_ascii=False)}')
        zeilen.append('  camera:')
        zeilen.append(f'    move: {json.dumps(str(shot.get("camera") or ""), ensure_ascii=False)}')
        if shot.get('stays'):
            zeilen.append(f'    # bleibt unverändert: {shot["stays"]}')
        if shot.get('moves'):
            zeilen.append(f'    # bewegt sich: {shot["moves"]}')
    return '\n'.join(zeilen) + '\n'


def dialogue_yaml(film, cast, lang):
    zeilen = [
        '# Dialogzeilen aus dem Storyboard (Plugin film, #523). at in Sekunden der Szene.',
        '# vo: true = hörbar, bewegt aber keinen Mund (Off-Ton).',
    ]
    namen = {c['name']: cast_id(c['id']) for c in cast if c['name']}
    if not film['dialog']:
        zeilen.append(f'# {TXT[lang]["offen_marker"]}: keine Dialogzeilen im Storyboard (film.yml → dialogue)')
        return '\n'.join(zeilen) + '\n[]\n'
    for n, line in enumerate(film['dialog'], 1):
        name = line.get('name') or f'zeile-{n:02d}'
        fig = namen.get(line.get('character') or '', line.get('character') or '')
        zeilen.append(f'- name: {name}')
        zeilen.append(f'  character: {fig or ""}')
        at = num(line.get('at'))
        zeilen.append(f'  at: {at if at is not None else 0}')
        if line.get('vo'):
            zeilen.append('  vo: true')
        zeilen.append(f'  text: {json.dumps(str(line.get("text") or ""), ensure_ascii=False)}')
    return '\n'.join(zeilen) + '\n'


def herkunft_manifest(book, film, sections, characters, places, style, references, auftrag, aufrufe,
                      dateien, git, stand):
    return {
        'zielsystem': dict(ZIEL),
        'buch': {
            'titel': book['titel'],
            'sprache': book['sprache_roh'] or book['sprache'],
            'repository': git['repository'],
            'branch': git['branch'],
            'commit': git['commit'],
            'nicht_gespeichert': git['schmutzig'],
        },
        'film': {'id': film['id'], 'titel': film['titel'], 'storyboard': film['quelle'],
                 'storyboard_sha256': film['sha256'], 'budget_sha256': film['budget_sha256'],
                 'fps': film['fps'], 'format': film['format']},
        'auftrag': auftrag,
        'abschnitte': [{'id': s['id'], 'nummer': s['nummer'], 'titel': s['titel'], 'pfad': s['pfad'],
                        'sha256': s['sha256'], 'freigegeben': s['freigegeben'], 'veraltet': s['veraltet'],
                        'manuskript_leer': s['leer']} for s in sections],
        'figuren': [{'id': c['id'], 'name': c['name'], 'rolle': c['rolle'], 'alter': c['alter'],
                     'profil': c['profil'], 'sha256': c['sha256']} for c in characters],
        'schauplaetze': [{'id': p['id'], 'name': p['name'], 'art': p['art'], 'abschnitte': p['abschnitte']}
                         for p in places],
        'stil': {'datei': style['pfad'], 'sha256': style['sha256']},
        'referenzen': [{'id': r['id'], 'datei': r['datei'], 'sha256': r['sha256'], 'rollen': r['rollen'],
                        'status': r['status'], 'herkunft': r['herkunft'], 'lizenz': r['lizenz'],
                        'einverstaendnis': r['einverstaendnis'], 'figuren': r['figuren'],
                        'kopien': reference_targets(r, [c['id'] for c in characters])}
                       for r in references],
        'aufrufe': aufrufe,
        'erzeugt': {'am': stand, 'werkzeug': 'plugins/film/scripts/anime_export.py', 'plugin_version': PLUGIN_VERSION},
        'dateien': dateien,
    }


def luecken(book, film, sections, characters, places, style, references, auftrag, aufrufe, git,
            figuren_ohne_profil=()):
    """Was fehlt, bevor ein bezahlter Lauf sinnvoll ist. Jede Zeile nennt Quelle und Wirkung."""
    fehlt = []
    for s in sections:
        if s['leer']:
            fehlt.append({'angabe': f'Manuskript {s["id"]}', 'wo': s['pfad'] or 'Abschnittsdatei',
                          'warum': 'Ohne Manuskript kein Auszug für story.md', 'wer': 'Autor'})
        if not s['freigegeben']:
            fehlt.append({'angabe': f'Abschnittsfreigabe {s["id"]}', 'wo': s['pfad'] or 'Abschnittsdatei',
                          'warum': 'Der Auszug stammt aus ungeprüftem Text; Veröffentlichung braucht die Freigabe',
                          'wer': 'Autor'})
        if s['veraltet']:
            fehlt.append({'angabe': f'Veraltet-Vermerk {s["id"]}', 'wo': s['pfad'] or '',
                          'warum': f'Der Abschnitt gilt als überholt: {s["veraltet"]}', 'wer': 'Autor'})
    if not style['daten']:
        fehlt.append({'angabe': 'Stilbibel', 'wo': 'images/stil.yml',
                      'warum': 'Ohne Stilvorgabe bleibt {{STYLE}} leer, alle Prompts wirken beliebig', 'wer': 'Autor'})
    for c in characters:
        if not c['profil']:
            fehlt.append({'angabe': f'Figurenprofil {c["id"]}', 'wo': f'characters/{c["id"]}.md',
                          'warum': 'Ohne Profil kein Figurenblatt; Fakten werden nicht erfunden', 'wer': 'Autor'})
            continue
        if not c['alter']:
            fehlt.append({'angabe': f'Alter {c["id"]}', 'wo': c['profil'],
                          'warum': 'Der Erwachsenenstatus ist ohne Alter nicht belegt (Regel des Plugins)', 'wer': 'Autor'})
        if not (c['erscheinung'] or c['bildbeschreibung']):
            fehlt.append({'angabe': f'Aussehen {c["id"]}', 'wo': c['profil'],
                          'warum': 'Ohne appearance/visual bleibt das Figurenblatt offen', 'wer': 'Autor'})
    for name in figuren_ohne_profil:
        fehlt.append({'angabe': f'Figurenprofil zu „{name}“', 'wo': 'characters/',
                      'warum': 'Das Storyboard nennt die Figur, im Buch fehlt ihr Profil: kein Figurenblatt, keine Fakten',
                      'wer': 'Autor'})
    for p in places:
        if not p['kurz']:
            fehlt.append({'angabe': f'Schauplatzbeschreibung {p["id"]}', 'wo': 'story/places.yml',
                          'warum': 'Ohne Beschreibung bleibt das Ortsblatt offen', 'wer': 'Autor'})
    if not places:
        fehlt.append({'angabe': 'Schauplätze', 'wo': 'story/places.yml',
                      'warum': 'Kein Ort der gewählten Abschnitte bekannt: Ortsblätter fehlen', 'wer': 'Autor'})
    if not references:
        fehlt.append({'angabe': 'Referenzen', 'wo': 'reference-images/',
                      'warum': 'Ohne ausdrücklich gewählte Referenz entstehen Figuren nur aus Text', 'wer': 'Autor'})
    for r in references:
        if r['status'] != 'approved':
            fehlt.append({'angabe': f'Referenzstatus {r["id"]}', 'wo': f'reference-images/{r["id"]}.yml',
                          'warum': 'Nur freigegebene Referenzen dürfen in eine Verarbeitung', 'wer': 'Autor'})
        if not r['lizenz']:
            fehlt.append({'angabe': f'Lizenz {r["id"]}', 'wo': f'reference-images/{r["id"]}.yml',
                          'warum': 'Herkunft und Lizenz sind Voraussetzung für eine spätere Veröffentlichung', 'wer': 'Autor'})
        if r['figuren'] and not r['einverstaendnis']:
            fehlt.append({'angabe': f'Einverständnis {r["id"]}', 'wo': f'reference-images/{r["id"]}.yml',
                          'warum': 'Foto einer Person ohne Einverständnis wird nicht hochgeladen', 'wer': 'Autor'})
    if not film['shots']:
        fehlt.append({'angabe': 'Einstellungen', 'wo': film['quelle'],
                      'warum': 'Ohne Storyboard-Einstellungen kein Plan und keine Aufrufschätzung', 'wer': 'Autor'})
    for s in film['shots']:
        if not num(s.get('duration')):
            fehlt.append({'angabe': f'Einstellung {s.get("id")}', 'wo': film['quelle'],
                          'warum': 'Ohne duration keine Frames und keine Szenenlänge', 'wer': 'Autor'})
    for c in film['characters']:
        if c.get('adult') is not True:
            fehlt.append({'angabe': f'Erwachsenenstatus {c.get("name")}', 'wo': film['quelle'],
                          'warum': 'Figuren sind in jeder Szene eindeutig erwachsen (adult: true)', 'wer': 'Autor'})
    stimmen = [c['id'] for c in characters]
    if stimmen:
        fehlt.append({'angabe': 'Stimmen', 'wo': 'config/cast.yml',
                      'warum': 'Eine Stimme je Figur ist Gestaltung und steht offen', 'wer': 'Assistent mit Autor'})
    if not film['dialog']:
        fehlt.append({'angabe': 'Dialogzeilen', 'wo': f'{film["quelle"]} → dialogue',
                      'warum': 'Ohne Zeilen keine Sprachaufnahmen und keine Lippenbewegungen', 'wer': 'Autor'})
    if aufrufe['einstellungen']:
        fehlt.append({'angabe': 'Keyframe- und Einstellungs-Prompts', 'wo': 'prompts/',
                      'warum': 'Prompts sind Gestaltung; sie stehen als offene Felder im Paket', 'wer': 'Assistent mit Autor'})
    if auftrag['laufzeit_s'] is None:
        fehlt.append({'angabe': 'Ziellaufzeit', 'wo': 'Auftrag (--laufzeit)',
                      'warum': 'Ohne Ziel keine Prüfung der Länge; die Storyboard-Länge steht im Plan', 'wer': 'Autor'})
    if num(film['budget'].get('limit_usd')) is None:
        fehlt.append({'angabe': 'Budget-Obergrenze', 'wo': f'{FILM_DATEN}/{film["id"]}/budget.yml',
                      'warum': 'Ohne Obergrenze kein bezahlter Lauf; die Obergrenze ist kein Auftrag', 'wer': 'Autor'})
    if auftrag['wiederholungen'] is None:
        fehlt.append({'angabe': 'Wiederholungsgrenze', 'wo': 'Auftrag (--wiederholungen) oder budget.yml → reserve_calls',
                      'warum': 'Ohne Grenze keine belastbare Aufrufschätzung', 'wer': 'Autor'})
    if not num(film['budget'].get('price_usd')):
        fehlt.append({'angabe': 'Preis je Aufruf', 'wo': 'budget.yml → price_usd oder Preisseite des Anbieters',
                      'warum': 'Preise stehen nicht im Buch; nichts wird geschätzt', 'wer': 'Autor'})
    if (film['musik'] or {}).get('rights') in (None, '', 'ungeklärt'):
        fehlt.append({'angabe': 'Musiknutzungsrechte', 'wo': f'{film["quelle"]} → music.rights',
                      'warum': 'Musik ohne geklärte Rechte darf nicht veröffentlicht werden', 'wer': 'Autor'})
    if git['commit'] is None:
        fehlt.append({'angabe': 'Herkunft (Git)', 'wo': 'Buchordner',
                      'warum': 'Ohne Commit keine nachvollziehbare Herkunft und keine Veraltet-Erkennung', 'wer': 'Assistent'})
    if git['schmutzig']:
        fehlt.append({'angabe': 'Nicht gespeicherte Änderungen', 'wo': 'Buchordner',
                      'warum': 'Der Auszug entspricht keinem Commit; vor dem Export speichern', 'wer': 'Autor'})
    return fehlt


# ---------- Dokumente ----------

def dauer(value):
    return f'{value:.2f}'.rstrip('0').rstrip('.') if value is not None else '—'


def zelle(value):
    """Tabellenzelle: Zeilenumbrüche und Pipes entschärfen, damit die Tabelle lesbar bleibt."""
    return ' '.join(str(value if value is not None else '').split()).replace('|', r'\|')


def aufrufe_frames(film):
    fps = num(film['fps']) or 24
    return sum((shot_frames(s, fps) or 0) for s in film['shots'] if s.get('id'))


def storyboard_sekunden(film):
    return round(sum((num(s.get('duration')) or 0.0) for s in film['shots'] if s.get('id')), 2)


def story_doc(book, film, sections, lang):
    t = TXT[lang]
    zeilen = [f'# {t["story_kopf"].format(titel=film["titel"] or book["titel"] or film["id"])}', '']
    for s in sections:
        zeilen += [f'## {s["nummer"]} {s["titel"]}'.strip(), '']
        if s['manuskript']:
            zeilen += [s['manuskript'], '']
        else:
            zeilen += [f'[{t["offen_marker"]}: {t["fehlt"]} — {s["id"]}]', '']
    return '\n'.join(zeilen).rstrip('\n') + '\n'


def brief_doc(book, film, sections, characters, places, references, auftrag, gaps, lang):
    t = TXT[lang]
    frames = aufrufe_frames(film)
    fps = float(film['fps'])
    zeilen = [
        f'# {t["brief"]}: {film["titel"] or film["id"]}', '',
        f'- {t["ziel"]}: {auftrag["ziel"]}',
        f'- {t["laufzeit"]}: {dauer(auftrag["laufzeit_s"])}{" s" if auftrag["laufzeit_s"] else ""}',
        f'- {t["laufzeit_storyboard"]}: {dauer(auftrag["storyboard_s"])} s ({frames} Frames bei {fps:g} fps)',
        f'- {t["sprache"]}: {auftrag["sprache"]}, {t["format"]}: {auftrag["format"]}',
        f'- {t["quelle"]}: {film["quelle"]}', '',
        t['erlaubt'], '',
        f'## {t["abschnitte"]}',
    ]
    zeilen += [f'- {s["nummer"]} {s["titel"]} ({s["id"]}), {s["pfad"] or t["fehlt"]}' for s in sections]
    zeilen += ['', f'## {t["figuren"]}']
    zeilen += [f'- {c["name"] or c["id"]} ({c["id"]}, {c["alter"] or t["fehlt"]})' for c in characters] or [f'- {t["keine"]}']
    zeilen += ['', f'## {t["orte"]}']
    zeilen += [f'- {p["name"] or p["id"]} ({p["id"]})' for p in places] or [f'- {t["keine"]}']
    zeilen += ['', f'## {t["referenzen"]}']
    zeilen += [f'- {r["id"]} ({r["status"] or t["unbekannt"]}, {r["herkunft"] or t["unbekannt"]}, '
               f'{r["lizenz"] or t["fehlt"]}, {", ".join(r["figuren"]) or t["keine"]})' for r in references] \
        or [f'- {t["keine"]}']
    zeilen += ['', f'## {t["offen"]}', f'{len(gaps)} — `docs/FEHLT.md`']
    return '\n'.join(zeilen) + '\n'


def plan_doc(book, film, sections, characters, places, references, auftrag, aufrufe, gaps, lang, stand, style):
    t = TXT[lang]
    frames = aufrufe_frames(film)
    fps = float(film['fps'])
    budget = film['budget']
    stil = stil_absatz(style, lang) if style['daten'] else ''
    limit, price = num(budget.get('limit_usd')), num(budget.get('price_usd'))
    reserve = num(budget.get('reserve_calls'))
    erstlauf = sum(aufrufe[k] for k in ('figurenblaetter', 'ortsblaetter', 'keyframes', 'schlussbilder',
                                        'videoaufnahmen', 'dialogzeilen', 'score_stuecke'))
    zeilen = [
        f'# {t["plan_titel"].format(ziel=ZIEL["name"])}: {film["titel"] or film["id"]}', '',
        t['erzeugt'].format(stand=stand, version=PLUGIN_VERSION, quelle=film['quelle'], ziel=ZIEL['name'],
                            zielversion=ZIEL['version'], lizenz=ZIEL['lizenz'], geprueft=ZIEL['geprueft_am']), '',
        f'## {t["brief"]}',
        f'- {t["ziel"]}: {auftrag["ziel"]}',
        f'- {t["laufzeit"]}: {dauer(auftrag["laufzeit_s"])}{" s" if auftrag["laufzeit_s"] else ""}',
        f'- {t["laufzeit_storyboard"]}: {dauer(auftrag["storyboard_s"])} s ({frames} Frames bei {fps:g} fps)',
        f'- {t["sprache"]}: {auftrag["sprache"]}, {t["format"]}: {auftrag["format"]}, {t["bildrate"]}: {fps:g}',
        f'- {t["abschnitte"]}: ' + ', '.join(f'{s["id"]} ({s["nummer"]})' for s in sections), '',
        t['erlaubt'], '',
        f'## {t["stil"]}',
    ]
    zeilen += [stil, '', f'Quelle: `config/style.md` (`{style["pfad"] or "images/stil.yml fehlt"}`)'] if stil \
        else [t['stil_fehlt'], '']
    zeilen += ['', f'## {t["besetzung"]}', '',
               '| Cast-ID | Figur | Rolle | Alter | Referenzen | Identitätslauf |',
               '| --- | --- | --- | --- | --- | --- |']
    for c in characters:
        refs = refs_for_character(references, c['id'])
        zeilen.append('| ' + ' | '.join([
            zelle(cast_id(c['id'])), zelle(c['name'] or c['id']), zelle(c['rolle'] or '—'),
            zelle(c['alter'] or t['fehlt']), zelle(', '.join(r['id'] for r in refs) or t['keine']),
            zelle(sheet_run(c['id']))]) + ' |')
    if not characters:
        zeilen.append('| — | ' + t['keine'] + ' | — | — | — | — |')
    zeilen += ['', f'### {t["profile"]}', '']
    for c in characters:
        teile = [f'- **{c["name"] or c["id"]}** (`{c["id"]}`, {c["profil"] or t["fehlt"]})']
        for key, label in (('alter', 'alter'), ('kurz', 'kurz'), ('erscheinung', 'aussehen'),
                           ('merkmale', 'merkmale'), ('sprechweise', 'sprechweise')):
            wert = c[key]
            if isinstance(wert, list):
                wert = ', '.join(str(w) for w in wert)
            if str(wert or '').strip():
                teile.append(f'  - {t[label]}: {wert}')
        zeilen += teile
    if not characters:
        zeilen.append(f'- {t["keine"]}')
    zeilen += ['', f'## {t["orte"]}', '', '| ID | Name | Art | Beschreibung | Blatt |',
               '| --- | --- | --- | --- | --- |']
    for p in places:
        zeilen.append('| ' + ' | '.join([zelle(p['id']), zelle(p['name']), zelle(p['art'] or '—'),
                                         zelle(p['kurz'] or t['fehlt']), zelle(place_run(p['id']))]) + ' |')
    if not places:
        zeilen.append('| — | ' + t['keine'] + ' | — | — | — |')
    zeilen += ['', f'## {t["einstellungen"]}', '',
               '| Einstellung | Dauer (s) | Frames | Figuren | Ort | Kamera | Aktion | bleibt | bewegt | Bilder |',
               '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for s in film['shots']:
        if not s.get('id'):
            continue
        if shot_is_colour(s):
            bilder = 'Farbe'
        elif not s.get('start_image'):
            bilder = f'{t["fehlt"]} (Start)'
        else:
            bilder = 'Start' + (' + Schluss' if s.get('end_image') else '')
        zeilen.append('| ' + ' | '.join([
            zelle(s.get('id')), zelle(dauer(num(s.get('duration')))), zelle(shot_frames(s, fps) or '—'),
            zelle(', '.join(s.get('characters') or []) or '—'), zelle(s.get('location') or '—'),
            zelle(s.get('camera') or '—'), zelle(s.get('action') or '—'), zelle(s.get('stays') or '—'),
            zelle(s.get('moves') or '—'), zelle(bilder)]) + ' |')
    if not film['shots']:
        zeilen.append('| — | — | — | — | — | — | ' + t['keine'] + ' | — | — | — |')
    zeilen += ['', f'## {t["aufrufe"]}', '', f'| Posten | {t["aufrufe_zahl"]} |', '| --- | --- |',
               f'| Figurenblätter (Text zu Bild, je Figur ein Lauf) | {aufrufe["figurenblaetter"]} |',
               f'| Ortsblätter (Text zu Bild, je Ort ein Lauf) | {aufrufe["ortsblaetter"]} |',
               f'| Bildbearbeitungen mit Referenz (je Referenz ein Lauf) | {aufrufe["bildbearbeitungen"]} |',
               f'| Keyframes (je Einstellung ein Lauf) | {aufrufe["keyframes"]} |',
               f'| Schlussbilder (aus dem Keyframe) | {aufrufe["schlussbilder"]} |',
               f'| Videoaufnahmen (je Einstellung ein Aufruf) | {aufrufe["videoaufnahmen"]} |',
               f'| erzeugte Videosekunden | {dauer(aufrufe["videosekunden"])} |',
               f'| Dialogzeilen (Stimmen) | {aufrufe["dialogzeilen"]} |',
               f'| Prüfzeilen (Transkription) | {aufrufe["pruefzeilen"]} |',
               f'| Score (Stück / Sekunden) | {aufrufe["score_stuecke"]} / {dauer(aufrufe["score_sekunden"])} |',
               '', t['kein_preis'] + '.', t['zaehlweise'], '',
               f'## {t["budget"]}',
               f'- {t["obergrenze"]}: {dauer(limit) + " USD" if limit is not None else t["fehlt"]}',
               f'- {t["preis"]}: {dauer(price) + " USD" if price is not None else t["unbekannt"]}',
               f'- {t["wiederholungen"]}: '
               + f'{auftrag["wiederholungen"] if auftrag["wiederholungen"] is not None else t["fehlt"]}'
               + (f' (`budget.yml`: {reserve:g})' if reserve is not None else ''),
               f'- {t["erstlauf"]}: {erstlauf} {t["aufrufe_zahl"]}', '',
               t['rechenweg'], '',
               f'## {t["pruefung"]}',
               f'- {t["laenge"]}: {frames} Frames bei {fps:g} fps, Storyboard {dauer(auftrag["storyboard_s"])} s'
               + (f', Ziellaufzeit {dauer(auftrag["laufzeit_s"])} s' if auftrag['laufzeit_s'] else ''),
               t['pruefschritte'], t['auslieferung'], '',
               f'## {t["offen"]}', f'{len(gaps)} — `docs/FEHLT.md`', '',
               f'## {t["herkunft"]}', '- `herkunft.yml`']
    return '\n'.join(zeilen) + '\n'


def fehlt_doc(gaps, lang):
    t = TXT[lang]
    zeilen = [f'# {t["offen"]}', '', t['fehlt_kopf'], '',
              '| ' + ' | '.join(t['fehlt_spalten']) + ' |', '| --- | --- | --- | --- |']
    for g in gaps:
        zeilen.append('| ' + ' | '.join(zelle(g[k]) for k in ('angabe', 'wo', 'warum', 'wer')) + ' |')
    if not gaps:
        zeilen.append('| ' + t['keine'] + ' | — | — | — |')
    return '\n'.join(zeilen) + '\n'


def readme_doc(film, lang):
    t = TXT[lang]
    zeilen = [
        f'# {t["paket_titel"].format(ziel=ZIEL["name"])}: {film["titel"] or film["id"]}', '',
        f'{ZIEL["repo"]} ({ZIEL["lizenz"]}), Version {ZIEL["version"]}, geprüft am {ZIEL["geprueft_am"]} '
        f'(Commit {ZIEL["commit"][:8]}).', '',
        f'## {t["aufnehmen"]}', '',
        '```sh',
        'ruby scripts/mv.rb init --project /absolutes/projekt --story story.md --references references',
        'ruby scripts/mv.rb --project /absolutes/projekt setup',
        'ruby scripts/mv.rb --project /absolutes/projekt doctor',
        '```', '',
        t['aufnehmen_text'], '',
        f'## {t["belegt"]}', '', t['belegt_text'], '',
        f'## {t["grenzen"]}', '', t['grenzen_text'], '',
    ]
    return '\n'.join(zeilen) + '\n'


def style_md(style, lang):
    text = stil_absatz(style, lang) if style['daten'] else ''
    return (text + '\n') if text else (TXT[lang]['stil_fehlt'] + '\n')


# ---------- Paket schreiben ----------

def build_package(book, args):
    """Paket bauen: (Dateien {relativer Pfad: Inhalt}, Lücken, Manifest). Schreibt noch nichts."""
    film = load_film(book, args.film)
    chosen = pick_sections(book, args.kapitel, args.abschnitte)
    sections = load_sections(book, chosen)
    lang = book['sprache']
    auftrag = {
        'ziel': args.ziel or 'szene',
        'laufzeit_s': num(args.laufzeit),
        'sprache': args.sprache or book['sprache_roh'] or book['sprache'],
        'format': args.format or film['format'] or '16:9',
        'wiederholungen': args.wiederholungen,
        'storyboard_s': storyboard_sekunden(film),
        'auswahl': {'kapitel': list(args.kapitel or []), 'abschnitte': [s['id'] for s in sections]},
    }
    figuren_ids, ohne_profil = film_characters(book, film, sections)
    characters = load_characters(book, figuren_ids)
    figuren_ohne_profil = ohne_profil
    places = load_places(book, {s['id'] for s in sections})
    references = load_references(book, [r.strip() for r in (args.referenzen or '').split(',') if r.strip()])
    style = load_style(book)
    aufrufe = estimate(film, characters, places, references, sections)
    git = git_state(book)
    gaps = luecken(book, film, sections, characters, places, style, references, auftrag, aufrufe, git,
                   figuren_ohne_profil)
    stand = args.stand or datetime.date.today().isoformat()
    stil_text = stil_absatz(style, lang)

    dateien = {}
    dateien['README.md'] = readme_doc(film, lang)
    dateien['story.md'] = story_doc(book, film, sections, lang)
    dateien['config/style.md'] = style_md(style, lang)
    dateien['config/cast.yml'] = cast_yaml(characters, references, lang)
    dateien['config/generations.rb'] = generations_rb(film, characters, places, references, aufrufe_frames(film), lang)
    for char in characters:
        dateien[f'prompts/{sheet_run(char["id"])}/01_ref_base.txt'] = figurenblatt(char, lang, stil_text)
    for place in places:
        dateien[f'prompts/{place_run(place["id"])}/01_ref_base.txt'] = ortsblatt(place, lang, stil_text)
    szene = scene_run(film)
    dateien[f'prompts/{szene}/02_keyframes.yml'] = keyframes_yaml(film, characters, places, lang)
    dateien[f'prompts/{szene}/03_dialogue.yml'] = dialogue_yaml(film, characters, lang)
    dateien[f'prompts/{szene}/04_shots.yml'] = shots_yaml(film, lang)
    dateien['docs/BRIEF.md'] = brief_doc(book, film, sections, characters, places, references, auftrag, gaps, lang)
    dateien['docs/PLAN.md'] = plan_doc(book, film, sections, characters, places, references, auftrag, aufrufe,
                                       gaps, lang, stand, style)
    dateien['docs/FEHLT.md'] = fehlt_doc(gaps, lang)
    for ref in references:
        inhalt = ref['bild'].read_bytes()
        for ziel in reference_targets(ref, [c['id'] for c in characters]):
            dateien[ziel] = inhalt

    manifest = herkunft_manifest(book, film, sections, characters, places, style, references, auftrag, aufrufe,
                                 {}, git, stand)
    return dateien, gaps, manifest


def sicherer_pfad(outdir, rel):
    """Pfad innerhalb des Ausgabeordners oder None (kein `..`, nicht absolut, kein Ausbruch über Symbole)."""
    teile = Path(str(rel))
    if teile.is_absolute() or not teile.parts or '..' in teile.parts:
        return None
    ziel = (outdir / teile).resolve()
    if outdir.resolve() not in ziel.parents:
        return None
    return ziel


def aufraeumen(outdir, alt, behalten):
    """Beim Überschreiben die eigenen alten Paketdateien entfernen, die nicht mehr erzeugt werden.

    Gelöscht wird nur, was das vorhandene `herkunft.yml` als eigene Datei führt und seit dem Export
    unverändert ist. Alles andere bleibt liegen und wird gemeldet: von Hand geändert, nicht im Manifest,
    oder außerhalb des Ausgabeordners."""
    meldungen = []
    alt_dateien = {str(k): v for k, v in ((alt.get('dateien') or {}) if isinstance(alt, dict) else {}).items()}
    for rel, soll in alt_dateien.items():
        if rel in behalten:
            continue
        pfad = sicherer_pfad(outdir, rel)
        if pfad is None:
            meldungen.append(f'{rel}: Pfad außerhalb des Ausgabeordners, nicht gelöscht')
            continue
        if not pfad.is_file():
            continue
        if soll and sha256_file(pfad) != soll:
            meldungen.append(f'{rel}: seit dem Export von Hand geändert, bleibt liegen')
            continue
        pfad.unlink()
        meldungen.append(f'{rel}: entfernt (nicht mehr Teil des Pakets)')
        for ordner in list(pfad.parents):
            if ordner == outdir.resolve() or not ordner.is_dir() or any(ordner.iterdir()):
                continue
            ordner.rmdir()          # leere Ordner (etwa references/<figur>/) verschwinden mit
    for pfad in sorted(outdir.rglob('*')):
        if not pfad.is_file():
            continue
        rel = pfad.relative_to(outdir).as_posix()
        if rel != 'herkunft.yml' and rel not in alt_dateien:
            meldungen.append(f'{rel}: nicht im Manifest, bleibt liegen')
    return meldungen


def write_package(outdir, dateien, manifest, force=False):
    """Paket schreiben. Gibt (Ordner, Meldungen) zurück; räumt bei `force` nur eigene, unveränderte Altdateien ab."""
    outdir = Path(outdir)
    meldungen = []
    vorhanden = outdir.exists() and any(outdir.iterdir())
    if vorhanden and not force:
        raise ExportError(f'{outdir} ist nicht leer; mit --force überschreiben')
    if force and vorhanden:
        meldungen = aufraeumen(outdir, read_yaml(outdir / 'herkunft.yml', {}) or {}, set(dateien) | {'herkunft.yml'})
    hashes = {}
    for rel, inhalt in dateien.items():
        pfad = outdir / rel
        pfad.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(inhalt, bytes):
            pfad.write_bytes(inhalt)
            hashes[rel] = sha256_file(pfad)
        else:
            pfad.write_text(inhalt, encoding='utf-8')
            hashes[rel] = sha256_text(inhalt)
    manifest['dateien'] = hashes
    text = '# Herkunft des Produktionspakets (Plugin film, ploeffler/GhostWriter#523).\n' + \
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False, width=120)
    (outdir / 'herkunft.yml').write_text(text, encoding='utf-8')
    return outdir, meldungen


# ---------- Prüfen ----------

def verify_package(book, paket):
    """Paket gegen den Buchstand prüfen: geänderte Abschnitte, Figuren, Referenzen, Stil, Storyboard, Paketdateien."""
    paket = Path(paket)
    manifest_pfad = paket / 'herkunft.yml'
    if not manifest_pfad.is_file():
        raise ExportError(f'{manifest_pfad} fehlt: kein Produktionspaket')
    manifest = read_yaml(manifest_pfad, {}) or {}
    if not isinstance(manifest, dict):
        raise ExportError(f'{manifest_pfad} ist kein Herkunftsmanifest')
    befunde = []

    def pruefe(kind, ident, pfad, soll):
        if not pfad or not (Path(book['pfad']) / pfad).is_file():
            befunde.append((kind, ident, 'fehlt im Buch'))
        elif soll and sha256_file(Path(book['pfad']) / pfad) != soll:
            befunde.append((kind, ident, 'geändert seit dem Export'))

    for s in manifest.get('abschnitte') or []:
        pruefe('Abschnitt', s.get('id'), s.get('pfad'), s.get('sha256'))
    for c in manifest.get('figuren') or []:
        pruefe('Figur', c.get('id'), c.get('profil'), c.get('sha256'))
    stil = manifest.get('stil') or {}
    if stil.get('datei'):
        pruefe('Stil', stil['datei'], stil['datei'], stil.get('sha256'))
    for r in manifest.get('referenzen') or []:
        pruefe('Referenz', r.get('id'), r.get('datei'), r.get('sha256'))
    film = manifest.get('film') or {}
    pruefe('Storyboard', film.get('id'), film.get('storyboard'), film.get('storyboard_sha256'))
    if film.get('budget_sha256') and film.get('storyboard'):
        pruefe('Budget', film.get('id'), str(Path(film['storyboard']).parent / 'budget.yml'),
               film.get('budget_sha256'))
    for rel, soll in (manifest.get('dateien') or {}).items():
        pfad = paket / rel
        if not pfad.is_file():
            befunde.append(('Paketdatei', rel, 'fehlt im Paket'))
        elif soll and sha256_file(pfad) != soll:
            befunde.append(('Paketdatei', rel, 'im Paket geändert'))
    buch = manifest.get('buch') or {}
    git = git_state(book)
    stand = {'export_commit': buch.get('commit'), 'buch_commit': git['commit'],
             'weiter': bool(buch.get('commit') and git['commit'] and buch['commit'] != git['commit']),
             'zielsystem': manifest.get('zielsystem') or {}}
    return befunde, stand


def bericht_verify(befunde, stand):
    zeilen = []
    ziel = stand['zielsystem'] or {}
    if ziel.get('commit') and ziel.get('commit') != ZIEL['commit']:
        zeilen.append(f'Hinweis: Zielsystem-Stand im Paket {str(ziel["commit"])[:8]}, bekannt ist '
                      f'{ZIEL["commit"][:8]} ({ZIEL["version"]}): Paket gegen ein älteres Schema erzeugt.')
    if stand['weiter']:
        zeilen.append(f'Buchstand weiter: Paket aus {str(stand["export_commit"])[:8]}, Buch jetzt '
                      f'{str(stand["buch_commit"])[:8]}')
    if not befunde:
        zeilen.append('Paket aktuell: keine Abweichung zum Buchstand.')
        return zeilen
    zeilen.append(f'Paket veraltet: {len(befunde)} Abweichungen')
    for kind, ident, was in befunde:
        zeilen.append(f'- {kind} {ident}: {was}')
    return zeilen


# ---------- Aufruf ----------

def cmd_list(book_pfad, args):
    book = load_book(book_pfad)
    print(f'Buch: {book["titel"] or "(ohne Titel)"} · Sprache {book["sprache_roh"] or book["sprache"]}')
    for ch in book['chapters']:
        print(f'\n{ch["id"]}  {ch["title"]}')
        for s in ch['sections']:
            path = section_path(book, s)
            head = split_frontmatter(read_text(path))[0] if path else {}
            frei = 'freigegeben' if ((head.get('approvals') or {}).get('section')) else 'nicht freigegeben'
            print(f'  {head.get("number") or "?"}  {s["id"]}  {s.get("title") or head.get("title") or ""}'
                  f'  ({frei}; Figuren: {", ".join(head.get("characters") or []) or "—"})')
    places = load_places(book, None)
    if places:
        print('\nSchauplätze:')
        for p in places:
            print(f'  {p["id"]}  {p["name"]}')
    refs = sorted((book['pfad'] / 'reference-images').glob('ref-img-*.yml'))
    if refs:
        print('\nReferenzen (nur ausdrücklich gewählte kommen ins Paket):')
        for f in refs:
            d = read_yaml(f, {}) or {}
            personen = [f'{l.get("kind")}:{l.get("id")}' for l in (d.get('links') or []) if isinstance(l, dict)]
            print(f'  {f.stem}  {d.get("status") or "?"}  {d.get("caption") or ""}  {", ".join(personen)}')
    if args.film:
        film = load_film(book, args.film)
        print(f'\nFilm {film["id"]}: {film["titel"]} · {len(film["shots"])} Einstellungen · '
              f'{storyboard_sekunden(film):g} s bei {float(film["fps"]):g} fps · Storyboard {film["quelle"]}')
    return 0


def cmd_export(book_pfad, args):
    book = load_book(book_pfad)
    dateien, gaps, manifest = build_package(book, args)
    ziel_ordner = Path(args.ausgabe) if args.ausgabe else Path(book_pfad) / AUSGABE / f'anime-{args.film}'
    _, meldungen = write_package(ziel_ordner, dateien, manifest, force=args.force)
    print(f'Paket geschrieben: {ziel_ordner}')
    for zeile in meldungen:
        print(f'  Hinweis: {zeile}')
    print(f'Dateien: {len(dateien) + 1} · Abschnitte: {len(manifest["abschnitte"])} · '
          f'Figuren: {len(manifest["figuren"])} · Orte: {len(manifest["schauplaetze"])} · '
          f'Referenzen: {len(manifest["referenzen"])}')
    a = manifest['aufrufe']
    print(f'Aufrufe im Erstlauf: Blätter {a["figurenblaetter"] + a["ortsblaetter"]}, Keyframes {a["keyframes"]}, '
          f'Video {a["videoaufnahmen"]} ({a["videosekunden"]} s), Dialog {a["dialogzeilen"]}, '
          f'Score {a["score_stuecke"]}')
    print(f'Herkunft: {manifest["buch"]["branch"] or "?"} {str(manifest["buch"]["commit"] or "?")[:8]}')
    if gaps:
        print(f'\n{len(gaps)} offene Angaben, im Paket in docs/FEHLT.md (nichts erfunden):')
        for g in gaps[:12]:
            print(f'  - {g["angabe"]}: {g["warum"]}')
        if len(gaps) > 12:
            print(f'  … {len(gaps) - 12} weitere')
        return 3
    print('Alle Angaben belegt. Kein bezahlter Aufruf, kein Upload: das Paket liegt nur als Datei vor.')
    return 0


def cmd_verify(book_pfad, paket):
    befunde, stand = verify_package(load_book(book_pfad), paket)
    for zeile in bericht_verify(befunde, stand):
        print(zeile)
    return 1 if befunde else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('buch')
    sub = ap.add_subparsers(dest='befehl', required=True)

    p_list = sub.add_parser('list', help='Kapitel, Abschnitte, Schauplätze, Referenzen zeigen')
    p_list.add_argument('--film')

    p_exp = sub.add_parser('export', help='Produktionspaket schreiben')
    p_exp.add_argument('--film', required=True)
    p_exp.add_argument('--kapitel', action='append', default=[])
    p_exp.add_argument('--abschnitte', default='')
    p_exp.add_argument('--ziel', choices=ZIELE)
    p_exp.add_argument('--laufzeit', help='Ziellaufzeit in Sekunden')
    p_exp.add_argument('--sprache', help='Sprache des Films (Vorgabe: Buchsprache)')
    p_exp.add_argument('--format', choices=FORMATE)
    p_exp.add_argument('--referenzen', default='', help='ausdrücklich gewählte Referenzbilder, mit Komma getrennt')
    p_exp.add_argument('--wiederholungen', type=int, help='Wiederholungsgrenze je Posten')
    p_exp.add_argument('--ausgabe', help='Zielordner (Vorgabe: exports/film/anime-<film> im Buch)')
    p_exp.add_argument('--stand', help='Datum im Manifest (Vorgabe: heute)')
    p_exp.add_argument('--force', action='store_true', help='nicht leeren Zielordner überschreiben')

    p_ver = sub.add_parser('verify', help='Paket gegen den Buchstand prüfen')
    p_ver.add_argument('paket')

    args = ap.parse_args(argv)
    try:
        if args.befehl == 'list':
            return cmd_list(args.buch, args)
        if args.befehl == 'export':
            return cmd_export(args.buch, args)
        return cmd_verify(args.buch, args.paket)
    except ExportError as exc:
        print(f'Fehler: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
