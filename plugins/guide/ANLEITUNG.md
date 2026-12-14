# Guide

Dieses Plugin plant Führer-Bücher als Einheiten. Es bringt das Gerüst, den Steckbrief und die Prüfungen für Pläne und Karten mit. Der Kern bleibt allgemein; die Führer-Regeln stehen hier.

## Einheit anlegen

1. Wähle im Buch `plugins/guide/einheiten.yml` und lege eine Einheit an:

   ```yaml
   einheiten:
     - titel: Triest
       ort: pl-triest
       koordinate: "45°38,6′ N 013°45,5′ E"
       koordinate_bestaetigt: true
   ```

2. Lege den Ort in `story/places.yml` an. Nur eine bestätigte Position (`position.source: confirmed`) wird gedruckt.
3. Nutze die Vorlage `einheit` für den Abschnitt: Überblick, Anfahrt, Vor Ort, Versorgung.
4. Fülle den Steckbrief aus der Vorlage `steckbrief`; er nimmt die Profilfelder aus `schemas/profil-revier.yml` auf.

## Koordinaten

Das Plugin rechnet Dezimalgrad in die Schreibweise des Führers um und zurück:

```
python3 .ghostwriter/plugins/guide/scripts/koordinaten.py 45.6433 13.7583
→ 45°38,6′ N 013°45,5′ E
python3 .ghostwriter/plugins/guide/scripts/koordinaten.py --reverse "45°38,6′ N 013°45,5′ E"
→ 45.643333 13.758333
```

Gerundet wird auf eine Dezimalminute; an der Minutengrenze trägt die Rundung ins Grad (45.99999 → 46°00,0′). Süd und West stehen als S/W, intern mit negativem Vorzeichen. Die Schreibweise je Profil: `revier` dreistellige Länge wie auf Seekarten (`013°45,5′ E`), `wandern`, `rad` und `stadt` ohne führende Nullen (`13°45,5′ E`). Mit `--profile` wird das Profil gewählt, mit `--decimals` die Nachkommastellen der Minute (Vorgabe 1).

## Pläne und Karten

Lege Pläne und Karten unter `plugins/guide/plaene.yml` ab:

```yaml
plaene:
  - titel: Karte Triest
    art: karte            # plan (Vorgabe) oder karte
    pfad: plaene/triest.svg
    quelle: OpenStreetMap
    lizenz: CC BY-SA 4.0
    ai_generated: false
    hinweis: Nicht zur Navigation.
```

Jeder Plan und jede Karte braucht Quelle und Lizenz. `ai_generated: true` ist ein Fehler. Auf jedem Plan und im Impressum steht der Hinweis „nicht zur Navigation“; im Impressum genügt `publication.rights` oder eine Datei `plugins/guide/impressum.md`.

## GPX für Karten-Apps

```
python3 scripts/plugins.py export guide/gpx <buch>
python3 scripts/plugins.py export guide/gpx <buch> --fields '{"geojson": true}'
```

Der Export schreibt je Kapitel eine GPX-1.1-Datei nach `exports/guide/`, nie ins Manuskript. Die Wegpunkte sind die Orte der Einheiten in der Reihenfolge des Buchs; nur bestätigte Positionen (`position.source: confirmed`) kommen mit. Mit `geojson: true` entsteht zusätzlich eine GeoJSON-Datei je Kapitel. Die Dateien lassen sich in Karten-Apps wie OsmAnd, Garmin BaseCamp oder QGIS öffnen.

## Prüfen

Die Prüfung läuft bei der Projektprüfung und vor einer Auflage:

```
python3 scripts/validate_project.py <buch>
```

Sie meldet fehlende oder unbestätigte Koordinaten (auch bei Ortsverweisen im Text), fehlende Quellen und Lizenzen bei Plänen und Karten, KI-Pläne und den fehlenden Navigationshinweis. Sie ändert nichts.

## Grenzen

Kein Netz, keine KI-Karten, keine Navigation. Koordinaten, GPX-Dateien und Pläne sind Angaben für ein Buch, nicht für die Steuerung eines Boots. Die GPX-Dateien enthalten Wegpunkte, keine Routen oder Tracks und keine Abbiegehinweise.
