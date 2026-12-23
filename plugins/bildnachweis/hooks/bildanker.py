#!/usr/bin/env python3
"""Satz-Hook before_typesetting: Sprungziele an den Bildern (#29).

Pandoc löst Verweise auf Überschriften und Divs über Dateigrenzen hinweg auf, nicht auf Bilder. Der Hook legt
deshalb um jedes Bild mit `#img-…` ein Div mit derselben Kennung und nimmt die Kennung vom Bild. Damit springen
die Verweise im Bildnachweis in PDF, EPUB und DOCX zum Bild; im EPUB entsteht der Dateiname des Kapitels.
Das erste Vorkommen eines Bildes ist das Ziel, weitere Vorkommen behalten kein Sprungziel.
"""
import json
import re
import sys

IMAGE = re.compile(r'^!\[(?P<alt>[^\]]*)\]\((?P<src>[^)]*)\)\{(?P<attrs>[^}]*)\}$')
ID = re.compile(r'(?<!\S)#(img-[a-z0-9][a-z0-9-]*)(?!\S)')
DIV_OPEN = re.compile(r'^:{3,}\s*\{#(img-[a-z0-9][a-z0-9-]*)\}\s*$')
LIST_LINE = re.compile(r'^(- \[[^\]]*\]\(#(img-[a-z0-9][a-z0-9-]*)\))(.*)$')
LIST_HEAD = re.compile(r'\.(?:bildnachweis|abbildungsverzeichnis)\b')


def page_refs(markdown, language):
    """Seitenzahlen im PDF: das Sprungziel ist ein LaTeX-Label (`\\phantomsection\\label{img-…}`)."""
    label = 'S.' if language != 'en' else 'p.'
    lines, inside = [], False
    for line in markdown.split('\n'):
        if line.startswith('# '):
            inside = bool(LIST_HEAD.search(line))
        match = LIST_LINE.match(line) if inside else None
        if match and '\\pageref' not in line:
            line = f'{match.group(1)}{match.group(3)}, {label} `\\pageref{{{match.group(2)}}}`{{=latex}}'
        lines.append(line)
    return '\n'.join(lines)


def anchors(markdown, output='text', language='de'):
    markdown = wrap_images(markdown)
    return page_refs(markdown, language) if output == 'latex' else markdown


def wrap_images(markdown):
    lines = markdown.split('\n')
    out, seen, index = [], set(), 0
    while index < len(lines):
        line = lines[index]
        match = IMAGE.match(line.strip())
        if not match:
            out.append(line)
            index += 1
            continue
        attrs = match.group('attrs')
        found = ID.search(attrs)
        if not found:
            out.append(line)
            index += 1
            continue
        iid = found.group(1)
        rest = ' '.join(ID.sub(' ', attrs).split())
        image = f'![{match.group("alt")}]({match.group("src")})' + (f'{{{rest}}}' if rest else '')
        if out and DIV_OPEN.match(out[-1].strip()):
            out.append(image)
        elif iid in seen:
            out.append(image)
        else:
            seen.add(iid)
            out += [f'::: {{#{iid}}}', image, ':::']
        index += 1
    return '\n'.join(out)


def main():
    try:
        payload = json.load(sys.stdin)
    except (ValueError, TypeError):
        payload = {}
    markdown = payload.get('markdown')
    if isinstance(markdown, str):
        sys.stdout.write(anchors(markdown, str(payload.get('output') or 'text'), str(payload.get('language') or 'de')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
