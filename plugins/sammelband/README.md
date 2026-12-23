# Sammelband

[English](README.en.md) · Deutsch

Dynamische Sammelbände für eine GhostWriter-Bibliothek ([#1579](https://github.com/ploeffler/GhostWriter/issues/1579)): Kapitel und Abschnitte mehrerer Bücher in eigener Reihenfolge, mit eigenem Titel. Die Texte werden beim Lesen aus den Quellbüchern aufgelöst, nie kopiert; eine Korrektur im Quellbuch erscheint ohne Kopieren.

**Stand: Stufe 1.** Verweise anlegen, beim Lesen auflösen, kaputte Verweise prüfen. Einschalten in den Bibliothek-Einstellungen, Ansicht im Bücherregal und Bau der Auflage (PDF/EPUB) folgen in Stufe 2.

## Daten

Ein Sammelband je Datei auf dem Standard-Branch der Bibliothek: `plugins/sammelband/<slug>.yml`.

```yaml
title: Nordadria
subtitle: Golf von Venedig bis Kvarner
source: latest            # latest (Vorgabe) oder edition (Stufe 2)
parts:
  - book: buch/adria
    chapter: ch-01-revier-im-ueberblick
    sections: [sec-01-01-gebrauch, sec-01-02-bora]
  - book: buch/italiens-ostkueste
    chapter: ch-05-golf-von-venedig
    title: Golf von Venedig bis Chioggia
```

`book` ist ein Buch-Branch (`buch/<slug>`) oder ein Ordner mit `ghostwriter.yml`. `chapter` und `sections` nennen Kennung, Nummer (`2`, `2.1`) oder Dateinamen.

## Befehle

```
python scripts/sammelband.py list    --library <bibliothek>
python scripts/sammelband.py resolve <slug> --library <bibliothek> [--text] [--json]
python scripts/sammelband.py check   --library <bibliothek> [--json]
```

- `list` zeigt die Sammelbände.
- `resolve` löst Reihenfolge und Titel auf; mit `--text` kommt der aktuelle Manuskripttext dazu, ohne dass etwas kopiert wird. Ändert sich der Abschnitt im Quellbuch, zeigt der nächste Aufruf den neuen Stand.
- `check` meldet kaputte Verweise: Buch, Kapitel oder Abschnitt fehlt, Abschnittsdatei fehlt, Eintrag doppelt, unbekannte Quelle. Dieselbe Prüfung meldet sich beim Kern als `verweise` an.

## Einschalten

Bibliotheksweit, nicht je Buch: `level: library`, Daten unter `plugins/sammelband/` auf dem Standard-Branch. Der Kern kennt die Plugin-Ebene `library` (Feld `level` in `plugin.yml`) ab dem Stand, der mit v1.9.29 erscheint; Einschalten und Oberfläche folgen mit Stufe 2.

## Grenzen

Kein Manuskripttext im Sammelband, nur Verweise. Nur freigegebene Abschnitte kommen in eine Auflage. Fehlende Verweise sind Fehler mit Fundstelle; nichts wird umgehängt. Freigaben bleiben beim Kern.
