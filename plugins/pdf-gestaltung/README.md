# Plugin pdf-gestaltung

[English](README.en.md) · Deutsch

Wiederverwendbare PDF-Gestaltungsstile für GhostWriter: Farben, Schriften, Kopf- und Fußzeilen, Hintergründe und Rahmen. Ein Stil wird als Vorgabe für die Bibliothek, eine Serie oder ein Buch gewählt; das Buch kann einzelne Werte überstimmen.

## Stile

| Stil | Charakter |
|---|---|
| `klassisch` | Serifenschrift, Fußzeile mit Linie und `– Seitenzahl –`, Kapitel im Kopf |
| `modern` | Serifenlose Schrift, Buch im Kopf, schmaler blauer Rahmen, Seitenzahl außen unten |

Die Werte folgen `schemas/pdf-style.schema.json` im Kern. Es gibt keine ausführbaren Vorlagen, keine URLs und kein TeX in den Werten.

## Auswählen

Im Buch `plugins/pdf-gestaltung/style.yml` anlegen:

```yaml
style: {plugin: pdf-gestaltung, style: klassisch, version: 0.1.0, commit: <Quellcommit>}
```

Bibliothek und Serie können dieselbe Datei unter `plugins/pdf-gestaltung/style.yml` bzw. `series/<id>/plugins/pdf-gestaltung/style.yml` führen. Reihenfolge: Plugin → Bibliothek → Serie → Buch → ausdrücklich gesetzte `typesetting`-Werte.

## Prüfen

```
python3 scripts/pdf_styles.py <buch> --format pdf
```

Der Bericht nennt Wert und Herkunft je Blattwert; der Satz übernimmt die Werte (`build_edition.py`).
