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
       ansteuerung: "Unbekannt; nur belegte Angaben übernehmen."
       liegeplaetze: ["Unbekannt"]
       wassertiefen: "Unbekannt; kein Tiefennachweis."
       versorgung: "Unbekannt"
       formalitaeten: "Amtliche Angaben vor Ort prüfen."
   ```

Die Bestätigung im Beispiel ist keine Bestätigung realer Hafendaten; im eigenen Buch bestätigt nur der Autor eine belegte Position. Ein vollständiges künstliches Beispiel steht unter `examples/revier/`.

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
    art: karte            # plan (Vorgabe), karte oder skizze
    pfad: plaene/triest.svg
    quelle: OpenStreetMap
    lizenz: CC BY-SA 4.0
    ai_generated: false
    hinweis: Nicht zur Navigation.
```

Jeder Plan und jede Karte braucht Quelle und Lizenz. Ein KI-erzeugtes Bild ist nur als `skizze` zulässig (`ai_generated: true`); als `plan` oder `karte` ist es ein Fehler. Eine Skizze braucht Quelle und Lizenz nicht. Auf jedem Plan, jeder Karte und jeder Skizze steht der Hinweis „nicht zur Navigation“; im Impressum genügt `publication.rights`, eine Datei `plugins/guide/impressum.md` oder die einmalige Erklärung `plugins.guide.bildhinweis: true` (der Hinweis steht in jedem Bild).

## Übersichtskarte je Kapitel

Die Karte entsteht aus den bestätigten Positionen der Orte, die im Kapitel vorkommen (dieselbe Auswahl wie beim GPX-Export). Grundlage sind OpenStreetMap-Kacheln; jede Karte trägt „© OpenStreetMap contributors · ODbL 1.0“ und „Nicht zur Navigation.“. KI-Bilder sind nur als Skizze zulässig, nicht als Karte.

1. Netz im Buch freigeben: `plugins.guide.network: true` (siehe „Netzfreigabe“).
2. Probe: `python3 .ghostwriter/plugins/guide/scripts/karte.py <buch> --probe`
3. Karte erzeugen: `python3 .ghostwriter/plugins/guide/scripts/karte.py <buch>`; die Bilder liegen unter `plugins/guide/karten/`, der Nachweis in `plugins/guide/karten.yml` (Quelle, Lizenz, `ai_generated: false`, Hinweis, Orte). Mit `--kapitel <id>` nur ein Kapitel, mit `--breite`/`--hoehe` die Größe.
4. Karte als Medium setzen, nach Freigabe:

   ```
   python3 scripts/images.py add <abschnitt> plugins/guide/karten/karte-<kapitel>.png \
     --caption "Übersichtskarte …" --source own \
     --credit "© OpenStreetMap contributors, ODbL 1.0" --places pl-…
   ```

   Das Bild ist zunächst `draft`; die Freigabe bleibt beim Autor.

Nur bestätigte Positionen kommen auf die Karte. Kapitel ohne bestätigte Position bekommen keine Karte. `karten.yml` wird bei jedem Lauf für die erzeugten Kapitel aktualisiert; andere Einträge bleiben.

## Netzfreigabe (Karten und Geocoding)

| Dienst | Host |
|---|---|
| Karten | `tile.openstreetmap.org` |
| Geocoding | `nominatim.openstreetmap.org` |

Ohne `plugins.guide.network: true` sendet das Plugin nichts. In einer Cloud-Umgebung zusätzlich die Hosts eintragen (Claude: Projekteinstellungen → Cloud-Umgebung → Zahnrad → Allowed domains; Wildcards `*.` für Unteradressen; „Allow package managers“ angehakt lassen). GitHub-Actions-Läufe haben offenes Netz und brauchen das nicht. `--probe` prüft beide Hosts mit einem günstigen Aufruf, ohne Manuskripttext.

## Geocoding

```
python3 .ghostwriter/plugins/guide/scripts/geocode.py <buch> --probe
python3 .ghostwriter/plugins/guide/scripts/geocode.py <buch> --ort pl-triest --limit 1
```

- Vorschläge kommen von Nominatim, höchstens eine Abfrage je Sekunde; `--limit` begrenzt den Lauf (Vorgabe 25, 0 = alle). Es geht kein Manuskripttext hinaus.
- Sie landen in `plugins/guide/geocoding.yml` mit `position.source: suggested`. Sie werden nie gedruckt; GPX und Karte nehmen nur `confirmed`.
- Übernehmen: `geocode.py <buch> --apply pl-triest` zeigt den Block; mit `--confirm` schreibt es `position.source: confirmed` nach `story/places.yml`. `--force` ersetzt eine vorhandene bestätigte Position.
- `position.source: confirmed` setzt nur der Autor; der Assistent fragt vorher.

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

Sie meldet fehlende Einheiten, fehlende Pflichtfelder des Revier-Profils, ungültige WGS84-Werte und fehlende oder unbestätigte Koordinaten (auch bei Ortsverweisen im Text), fehlende Quellen und Lizenzen bei Plänen, Karten und erzeugten Karten (`karten.yml`), KI-Bilder als Plan oder Karte, unbestätigte Orte auf Karten und den fehlenden Navigationshinweis. In der laufenden Prüfung und beim Einspielen in ein Bestandsbuch sind diese Befunde Hinweise, damit das Update nicht scheitert; vor einer Auflage sind sie Fehler. Ein KI-Bild als `skizze` ist zulässig. Geocoding-Vorschläge erscheinen immer als Hinweis. Sie ändert nichts.

## Grenzen

Kein Netz ohne Freigabe (`plugins.guide.network: true`), KI-Bilder nur als Skizze (keine KI-Karten), keine Navigation. Karten sind Übersichten aus OpenStreetMap-Daten (ODbL 1.0), keine Seekarten; die OpenStreetMap-Kacheln werden sparsam abgerufen. Koordinaten, GPX-Dateien, Karten und Pläne sind Angaben für ein Buch, nicht für die Steuerung eines Boots. Die GPX-Dateien enthalten Wegpunkte, keine Routen oder Tracks und keine Abbiegehinweise.

---
Entwickelt mit Unterstützung von Claude (Anthropic)
Entwickelt mit Unterstützung von Codex (OpenAI)
