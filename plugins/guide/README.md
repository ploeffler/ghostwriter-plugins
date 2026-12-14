# Plugin guide

[English](README.en.md) · Deutsch

Führer-Bücher als Einheiten planen: Gerüst, Steckbrief, Ortsangaben, Seekarten-Koordinaten, GPX, Übersichtskarten aus OpenStreetMap und Geocoding-Vorschläge.

## Was das Plugin mitbringt

- **Einheit:** Abschnittsgerüst mit Überblick, Anfahrt, Vor Ort und Versorgung.
- **Steckbrief:** Tabelle aus den Profilfeldern des Revier-Profils.
- **Daten:** `plugins/guide/einheiten.yml`, `plugins/guide/plaene.yml`, `plugins/guide/karten.yml` und `plugins/guide/geocoding.yml` im Buch.
- **Koordinaten:** Umrechnung zwischen Dezimalgrad und Grad/Dezimalminuten (`scripts/koordinaten.py`), Schreibweise je Profil.
- **GPX:** Wegpunkte je Kapitel als GPX 1.1, nur bestätigte Positionen, optional GeoJSON (`exports/gpx.py`).
- **Übersichtskarte:** je Kapitel aus den bestätigten Ortsfeldern, OpenStreetMap-Kacheln, Lizenznachweis auf der Karte und in `karten.yml`, keine KI-Karten (`scripts/karte.py`).
- **Geocoding:** Vorschläge aus Ortsnamen über Nominatim, immer `position.source: suggested`, erst nach Bestätigung gedruckt (`scripts/geocode.py`).
- **Prüfungen:** Ort und bestätigte Koordinate je Einheit; bestätigte Position auch bei Ortsverweisen im Text; Quelle und Lizenz je Plan, je Karte und je erzeugter Karte; kein KI-Plan; Hinweis „nicht zur Navigation“ im Impressum und auf jedem Plan; keine unbestätigten Orte auf Karten.

## Profil

`schemas/profil-revier.yml` beschreibt die Felder Ansteuerung, Liegeplätze, Wassertiefen, Versorgung, Funkkanal und Formalitäten. Das Profil wird über `plugins.guide.profile` gewählt (`revier`, `wandern`, `rad`, `stadt`); `season` ergänzt die Saison.

## Koordinaten und GPX

```
python3 .ghostwriter/plugins/guide/scripts/koordinaten.py 45.6433 13.7583
python3 scripts/plugins.py export guide/gpx <buch>
python3 scripts/plugins.py export guide/gpx <buch> --fields '{"geojson": true}'
```

Die Umrechnung rundet auf eine Dezimalminute und schreibt `45°38,6′ N 013°45,5′ E`; im Profil `revier` ist die Länge dreistellig, in den übrigen Profilen nicht. Der GPX-Export schreibt je Kapitel eine Datei nach `exports/guide/` (nie ins Manuskript), mit den Orten der Einheiten in Buchreihenfolge und nur bestätigten Positionen. Die Dateien lassen sich in Karten-Apps wie OsmAnd, Garmin BaseCamp oder QGIS öffnen.

## Übersichtskarten und Geocoding

Karten und Geocoding brauchen eine ausdrückliche Freigabe im Buch: `plugins.guide.network: true`. Dazu in einer Cloud-Umgebung die Hosts eintragen:

| Dienst | Host |
|---|---|
| Karten | `tile.openstreetmap.org` |
| Geocoding | `nominatim.openstreetmap.org` |

```
python3 .ghostwriter/plugins/guide/scripts/karte.py <buch> --probe
python3 .ghostwriter/plugins/guide/scripts/karte.py <buch> --kapitel ch-02
python3 .ghostwriter/plugins/guide/scripts/geocode.py <buch> --probe
python3 .ghostwriter/plugins/guide/scripts/geocode.py <buch> --ort pl-triest --limit 1
python3 .ghostwriter/plugins/guide/scripts/geocode.py <buch> --apply pl-triest --confirm
```

Die Karte wird aus den bestätigten Positionen der Orte im Kapitel gebaut und unter `plugins/guide/karten/` abgelegt; `plugins/guide/karten.yml` hält Quelle, Lizenz (ODbL 1.0), `ai_generated: false`, Hinweis und Orte. Auf der Karte stehen „© OpenStreetMap contributors · ODbL 1.0“ und „Nicht zur Navigation.“. Als Medium setzt der Assistent sie nach Freigabe mit `scripts/images.py add … --source own --credit "© OpenStreetMap contributors, ODbL 1.0"`.

Geocoding-Vorschläge landen in `plugins/guide/geocoding.yml` mit `position.source: suggested`. Sie werden nie gedruckt; GPX und Karte nehmen nur `confirmed`. `--apply` zeigt den Block, `--confirm` schreibt `position.source: confirmed` nach `story/places.yml`. `confirmed` setzt nur der Autor.

## Prüfen

```
python3 scripts/validate_project.py <buch>
```

Die Prüfung ändert nichts. Sie läuft bei der Projektprüfung und vor einer Auflage.
