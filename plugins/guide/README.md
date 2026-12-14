# Plugin guide

[English](README.en.md) · Deutsch

Führer-Bücher als Einheiten planen: Gerüst, Steckbrief, Ortsangaben, Seekarten-Koordinaten und Prüfungen für Pläne und Karten.

## Was das Plugin mitbringt

- **Einheit:** Abschnittsgerüst mit Überblick, Anfahrt, Vor Ort und Versorgung.
- **Steckbrief:** Tabelle aus den Profilfeldern des Revier-Profils.
- **Daten:** `plugins/guide/einheiten.yml` und `plugins/guide/plaene.yml` im Buch.
- **Koordinaten:** Umrechnung zwischen Dezimalgrad und Grad/Dezimalminuten (`scripts/koordinaten.py`), Schreibweise je Profil.
- **GPX:** Wegpunkte je Kapitel als GPX 1.1, nur bestätigte Positionen, optional GeoJSON (`exports/gpx.py`).
- **Prüfungen:** Ort und bestätigte Koordinate je Einheit; bestätigte Position auch bei Ortsverweisen im Text; Quelle und Lizenz je Plan und je Karte; kein KI-Plan; Hinweis „nicht zur Navigation“ im Impressum und auf jedem Plan.

## Profil

`schemas/profil-revier.yml` beschreibt die Felder Ansteuerung, Liegeplätze, Wassertiefen, Versorgung, Funkkanal und Formalitäten. Das Profil wird über `plugins.guide.profile` gewählt (`revier`, `wandern`, `rad`, `stadt`); `season` ergänzt die Saison.

## Koordinaten und GPX

```
python3 .ghostwriter/plugins/guide/scripts/koordinaten.py 45.6433 13.7583
python3 scripts/plugins.py export guide/gpx <buch>
python3 scripts/plugins.py export guide/gpx <buch> --fields '{"geojson": true}'
```

Die Umrechnung rundet auf eine Dezimalminute und schreibt `45°38,6′ N 013°45,5′ E`; im Profil `revier` ist die Länge dreistellig, in den übrigen Profilen nicht. Der GPX-Export schreibt je Kapitel eine Datei nach `exports/guide/` (nie ins Manuskript), mit den Orten der Einheiten in Buchreihenfolge und nur bestätigten Positionen. Die Dateien lassen sich in Karten-Apps wie OsmAnd, Garmin BaseCamp oder QGIS öffnen.

## Prüfen

```
python3 scripts/validate_project.py <buch>
```

Die Prüfung ändert nichts. Sie läuft bei der Projektprüfung und vor einer Auflage.
