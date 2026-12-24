## Wofür

Ein Sammelband stellt Kapitel und Abschnitte mehrerer Bücher der Bibliothek in eigener Reihenfolge zusammen, ohne den Text zu kopieren. Der Sammelband hat einen eigenen Titel und ein eigenes Vor- und Nachwort; die Texte bleiben im Quellbuch, eine Korrektur dort erscheint beim nächsten Lesen.

Stufe 2 (Bau der Auflage mit dem Kern ab v2.0.0): Verweise anlegen, beim Lesen auflösen, kaputte Verweise melden, in den Bibliothek-Einstellungen einschalten, im Bücherregal sehen und die Auflage bauen. Der Text bleibt immer im Quellbuch.

## Wo die Daten liegen

Bibliotheksebene, Standard-Branch: `plugins/sammelband/<slug>.yml`, ein Sammelband je Datei (Beispiel: `examples/nordadria.yml`).

```yaml
title: Nordadria
subtitle: Golf von Venedig bis Kvarner
isbn: ""                  # eigene Auflage
source: latest            # latest (Vorgabe) oder edition
parts:                    # Reihenfolge = Reihenfolge im Sammelband
  - book: buch/adria
    chapter: ch-01-revier-im-ueberblick
    sections: [sec-01-01-gebrauch, sec-01-02-bora]   # fehlt: ganzes Kapitel
  - book: buch/italiens-ostkueste
    chapter: ch-05-golf-von-venedig
    title: Golf von Venedig bis Chioggia              # eigener Titel, sonst der Kapiteltitel
```

`book` ist ein Buch-Branch (`buch/<slug>`) oder ein Ordner mit `ghostwriter.yml`. `chapter` und `sections` nennen Kennung, Nummer (`2`, `2.1`) oder den Dateinamen des Kapitels bzw. Abschnitts.

## Ablauf

1. Bestehende Sammelbände anzeigen: `python scripts/sammelband.py list --library <bibliothek>`.
2. Sammelband auflösen: `python scripts/sammelband.py resolve <slug> --library <bibliothek> [--text]`. `--text` gibt den aktuellen Manuskripttext in der Reihenfolge des Sammelbands aus; es wird nichts in die Bibliothek geschrieben.
3. Kaputte Verweise prüfen: `python scripts/sammelband.py check --library <bibliothek>` oder die Kernprüfung (dieses Plugin meldet sich als Prüfung `verweise`).
4. Nur auf ausdrücklichen Wunsch einen Sammelband anlegen oder ändern; danach `check` laufen lassen und das Ergebnis nennen.
5. Auflage bauen (Kern ab v2.0.0): `python scripts/build_edition.py <bibliothek> --collection <slug> --edition N [--source latest|edition] [--formats pdf,epub]`. Der Kern prüft vorher dasselbe wie `check`; ohne eingeschaltetes Plugin baut er nichts.

## Einschalten

In den Bibliothek-Einstellungen, Reiter „Bibliothek“, unter **Plugins der Bibliothek** den Schalter für `sammelband` setzen. Das schreibt `plugins.sammelband.enabled: true` in `assistant.yml` auf dem Standard-Branch; das Plugin gilt damit für die ganze Bibliothek, nicht je Buch. Danach steht der Sammelband im Bücherregal in einem eigenen Abschnitt „Sammelbände“ mit Teilen, Quellstand und den bisherigen Auflagen.

## Grenzen

- Nie Manuskripttext in den Sammelband kopieren; der Text kommt immer aus dem Quellbuch.
- Nur freigegebene Abschnitte kommen in eine Auflage, wie beim Kern.
- Ein fehlendes Buch, Kapitel oder Abschnitt ist ein Fehler mit Fundstelle, keine stille Lücke; nichts wird automatisch umgehängt.
- Freigaben und Veröffentlichungen bleiben beim Kern; dieses Plugin setzt keine Freigabe.
