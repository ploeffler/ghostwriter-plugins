# Sammelband

[English](README.en.md) · Deutsch

Dynamische Sammelbände für eine GhostWriter-Bibliothek ([#1579](https://github.com/ploeffler/GhostWriter/issues/1579)): Kapitel und Abschnitte mehrerer Bücher in eigener Reihenfolge, mit eigenem Titel. Die Texte werden beim Lesen aus den Quellbüchern aufgelöst, nie kopiert; eine Korrektur im Quellbuch erscheint ohne Kopieren.

**Stand: Stufe 2.** Der Bau der Auflage braucht den Kern ab v2.0.0. Verweise anlegen, beim Lesen auflösen, kaputte Verweise prüfen, in den Bibliothek-Einstellungen einschalten, im Bücherregal sehen und die Auflage (PDF/EPUB) bauen.

## Daten

Ein Sammelband je Datei auf dem Standard-Branch der Bibliothek: `plugins/sammelband/<slug>.yml`.

```yaml
title: Nordadria
subtitle: Golf von Venedig bis Kvarner
source: latest            # latest (Vorgabe) oder edition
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

Bibliotheksweit, nicht je Buch: `level: library`, Daten unter `plugins/sammelband/` auf dem Standard-Branch. In den Bibliothek-Einstellungen, Reiter „Bibliothek“, unter **Plugins der Bibliothek** einschalten; das schreibt `plugins.sammelband.enabled: true` in `assistant.yml`. Danach steht der Sammelband im Bücherregal in einem eigenen Abschnitt „Sammelbände“.

## Auflage bauen

```
python scripts/build_edition.py <bibliothek> --collection <slug> --edition N \
    [--source latest|edition] [--formats pdf,epub] [--date JJJJ-MM-TT] [--out ORDNER]
```

`source: latest` (Vorgabe) nimmt den aktuellen Stand der Quellbücher, `source: edition` die neueste Auflage je Quellbuch (Tag `<kurztitel>-auflage-N`). Eine Korrektur im Quellbuch erscheint so in der nächsten Auflage. `edition.yml` im Ausgabeordner hält fest, welche Quellstände enthalten sind. Prüfen ohne Bau: `python scripts/build_collection.py check`.

## Grenzen

Kein Manuskripttext im Sammelband, nur Verweise. Nur freigegebene Abschnitte kommen in eine Auflage. Fehlende Verweise sind Fehler mit Fundstelle; nichts wird umgehängt. Freigaben bleiben beim Kern.
