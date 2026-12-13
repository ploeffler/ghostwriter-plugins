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

## Pläne und Karten

Lege Pläne unter `plugins/guide/plaene.yml` ab:

```yaml
plaene:
  - titel: Karte Triest
    pfad: plaene/triest.svg
    quelle: OpenStreetMap
    lizenz: CC BY-SA 4.0
    ai_generated: false
    hinweis: Nicht zur Navigation.
```

Jeder Plan braucht Quelle und Lizenz. `ai_generated: true` ist ein Fehler. Auf jedem Plan und im Impressum steht der Hinweis „nicht zur Navigation“; im Impressum genügt `publication.rights` oder eine Datei `plugins/guide/impressum.md`.

## Prüfen

Die Prüfung läuft bei der Projektprüfung und vor einer Auflage:

```
python3 scripts/validate_project.py <buch>
```

Sie meldet fehlende oder unbestätigte Koordinaten, fehlende Quellen und Lizenzen, KI-Pläne und den fehlenden Navigationshinweis. Sie ändert nichts.

## Grenzen

Kein Netz, keine KI-Karten, keine Navigation. Koordinaten und Pläne sind Angaben für ein Buch, nicht für die Steuerung eines Boots.
