# Plattformprüfung (Q603, #655)

Prüft ein Buch und die gebauten Dateien einer Auflage gegen die Vorgaben von **Amazon KDP, Tolino Media, BoD und epubli**.
Ergebnis je Plattform: **passt** oder **anpassen** mit Grund. Es wird nichts hochgeladen, nichts im Buch geändert, kein Netz benutzt.

## Eingaben

`plugins/verlag/pruefung.yml` im Buch:

```yaml
plattformen: [kdp, bod]        # kdp | tolino | bod | epubli
ausgaben: [druck, ebook]       # Vorgabe: beide
dateien:                       # gebaute Dateien der Auflage (Pfad im Buch oder absolut)
  innen: build/buch-druck.pdf
  umschlag: build/buch-umschlag.pdf
  epub: build/buch.epub
stichworte: [Reise, Adria]
kategorien: [Reisen]           # oder je Plattform: {kdp: [...]}
```

Dazu liest die Prüfung `ghostwriter.yml`: `project` (Titel, Autor, Beschreibung), `typesetting.page_size`, `print`, `publication` (ISBN).

## Was geprüft wird

- **Seitenformat, Seitenzahl:** Format des Buchs gegen die erlaubten Maße; Seitenmaß und Seitenzahl des Druck-PDF (mit oder ohne Beschnitt).
- **Beschnitt und Umschlag mit Rücken:** Sollmaß = 2 × Seite + Rücken + 2 × Beschnitt; Rücken aus Seitenzahl × Papierstärke, `print.paper_mm_per_page` oder `print.spine_mm` (BoD und epubli: nur aus dem Rechner des Anbieters, Pflicht).
- **Schriften:** nicht eingebettete Schriften im PDF (Poppler `pdffonts`).
- **Bildauflösung:** kleinste Auflösung der Bilder (Poppler `pdfimages`).
- **EPUB:** Aufbau (mimetype, container, Paketdatei, Titel, Sprache, Kennung, Navigation) und, wenn installiert, `epubcheck`.
- **Metadaten:** Titel, Autor, Beschreibung (Länge), ISBN (Prüfziffer, Pflicht), Stichworte, Kategorien.

Drittes Ergebnis **nicht vollständig geprüft**: Fehlt ein Werkzeug (Poppler, epubcheck), eine Datei oder eine Vorgabe, steht das als Hinweis und das Ergebnis ist nie „passt“ (JSON: `nicht_vollstaendig`). Der Beschnitt wird je Plattform erwartet: KDP oben, unten und außen, BoD und epubli an allen vier Rändern (`beschnitt_seiten` in der Vorgabe).

## Aufruf

```
python plugins/verlag/pruefungen/plattform.py <buch> [--plattform kdp] [--innen f.pdf] [--umschlag f.pdf] [--epub f.epub] [--json]
```

Als Prüfung des Plugins (`checks`) liefert dasselbe Skript `{errors, hints}`. **Fehler gibt es nur im Umfang `edition` und nur gegen Vorgaben mit
`status: geprueft`**; alles andere sind Hinweise. Maßgeblich bleibt die Seite der Plattform.

# Platform check (Q603, #655)

Checks a book and the built files of an edition against the specs of **Amazon KDP, Tolino Media, BoD and epubli**. Result per platform:
**passt** (fits) or **anpassen** (adjust) with the reason. Nothing is uploaded, changed or fetched. Settings live in `plugins/verlag/pruefung.yml`
(`plattformen`, `dateien`, `stichworte`, `kategorien`, see above). Specs are data in `../vorgaben/<platform>.yml`, each with sources and a check
date; errors are only raised for specs with `status: geprueft` in edition scope, everything else is a hint. A missing tool (Poppler, epubcheck) or file is
reported as "not checked", never as "passt".
