# PDF-Gestaltung

Dieses Plugin liefert zwei fertige PDF-Stile. Du wählst einen Stil einmal und änderst ihn im Buch nur, wo es nötig ist.

## Stil wählen

1. Öffne im Buch `plugins/pdf-gestaltung/style.yml` (lege die Datei an, wenn sie fehlt).
2. Trage den Pin ein: `style: {plugin: pdf-gestaltung, style: klassisch, version: 0.1.0, commit: …}`. Den Quellcommit nennt der Plugin-Bericht.
3. Prüfe mit `python3 scripts/pdf_styles.py <buch> --format pdf`, welche Werte gelten und woher sie kommen.
4. Baue den Probedruck: `python3 scripts/build_edition.py <buch> --formats pdf,pdf_print --proof`.

## Bibliothek oder Serie als Vorgabe

Lege dieselbe `style.yml` unter `plugins/pdf-gestaltung/style.yml` in der Bibliothek oder unter `series/<id>/plugins/pdf-gestaltung/style.yml` ab. Das Buch erbt die Werte und überstimmt nur, was es ausdrücklich setzt.

## Was der Satz übernimmt

Schrift, Schriftgröße, Überschriften, Zeilenabstand, Ränder, Absatzart, Kapitelstart, Seitenzahlen, Kopfzeile, Fußzeile (Linie, Seitenformat, reservierter Codeplatz), Farben, Hintergrund (Farbe oder Bild, Seitenauswahl, Deckkraft) und Rahmen. Bildschirmhintergründe gehen ohne ausdrückliche Druckvariante nicht ins Druck-PDF.
