"""EPUB-Prüfung für die Plattformprüfung (Q603, #655): Aufbau und, wenn vorhanden, epubcheck.

Eigene Prüfung: mimetype als erster, unkomprimierter Eintrag, META-INF/container.xml, Paketdatei (OPF) mit Titel,
Sprache und Kennung, bei EPUB 3 ein Navigationsdokument, ein Cover-Bild. Zusätzlich läuft `epubcheck`, wenn es
installiert ist; sonst bleibt es ein Hinweis, dass die vollständige Validierung fehlt.
"""
import posixpath
import shutil
import subprocess
import zipfile
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

NS = {'c': 'urn:oasis:names:tc:opendocument:xmlns:container', 'o': 'http://www.idpf.org/2007/opf',
      'dc': 'http://purl.org/dc/elements/1.1/'}


def pruefen(path):
    """(fehler, hinweise, info) einer EPUB-Datei; info = {'version', 'bytes'}."""
    errors, hints, info = [], [], {}
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        return ['Die Datei ist kein gültiges EPUB (kein ZIP-Archiv)'], hints, info
    with zf:
        names = zf.namelist()
        info['bytes'] = sum(i.file_size for i in zf.infolist())
        if not names or names[0] != 'mimetype':
            errors.append('mimetype muss der erste Eintrag im EPUB sein')
        else:
            if zf.infolist()[0].compress_type != zipfile.ZIP_STORED:
                errors.append('mimetype muss unkomprimiert gespeichert sein')
            if zf.read('mimetype').strip() != b'application/epub+zip':
                errors.append('mimetype hat nicht den Inhalt application/epub+zip')
        try:
            container = ET.fromstring(zf.read('META-INF/container.xml'))
        except (KeyError, ET.ParseError):
            errors.append('META-INF/container.xml fehlt oder ist ungültig')
            return errors, hints, info
        root = container.find('.//c:rootfile', NS)
        opf_path = root.get('full-path') if root is not None else None
        if not opf_path or opf_path not in names:
            errors.append('Die Paketdatei (OPF) aus container.xml fehlt im EPUB')
            return errors, hints, info
        try:
            opf = ET.fromstring(zf.read(opf_path))
        except ET.ParseError:
            errors.append('Die Paketdatei (OPF) ist kein gültiges XML')
            return errors, hints, info
        info['version'] = opf.get('version')
        for tag, label in (('title', 'Titel'), ('language', 'Sprache'), ('identifier', 'Kennung')):
            el = opf.find(f'.//dc:{tag}', NS)
            if el is None or not (el.text or '').strip():
                errors.append(f'In den Metadaten des EPUB fehlt {label} (dc:{tag})')
        items = opf.findall('.//o:manifest/o:item', NS)
        if (opf.get('version') or '').startswith('3') and not any('nav' in (i.get('properties') or '').split() for i in items):
            errors.append('EPUB 3 braucht ein Navigationsdokument (Eintrag mit properties="nav")')
        has_cover = any('cover-image' in (i.get('properties') or '').split() for i in items) or \
            opf.find('.//o:meta[@name="cover"]', NS) is not None
        if not has_cover:
            hints.append('Im EPUB ist kein Cover-Bild ausgewiesen (properties="cover-image")')
        base = posixpath.dirname(opf_path)
        known = set(names)
        missing = []
        for i in items:
            href = i.get('href')
            parts = urlsplit(href or '')
            if not href or parts.scheme or parts.netloc:
                continue
            target = posixpath.normpath(posixpath.join(base, unquote(parts.path)))
            if target not in known:
                missing.append(href)
        if missing:
            errors.append(f'Im EPUB fehlen Dateien aus dem Verzeichnis (manifest): {", ".join(sorted(missing)[:5])}')
    tool = shutil.which('epubcheck')
    if tool:
        try:
            r = subprocess.run([tool, str(path)], capture_output=True, text=True, timeout=300)
            if r.returncode:
                lines = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(('ERROR', 'FATAL'))]
                errors.append('epubcheck meldet Fehler: ' + ('; '.join(lines[:3]) or 'siehe Lauf von epubcheck'))
        except (OSError, subprocess.SubprocessError):
            hints.append('epubcheck konnte nicht ausgeführt werden; Aufbau nur eigenhändig geprüft')
            info['unvollstaendig'] = True
    else:
        hints.append('epubcheck ist nicht installiert; geprüft wurde nur der Aufbau, nicht die vollständige EPUB-Validierung')
        info['unvollstaendig'] = True
    return errors, hints, info
