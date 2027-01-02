# Plugin guide

[English](README.en.md) · Deutsch

Führer-Bücher als Einheiten planen: Gerüst, Steckbrief, Ortsangaben, Seekarten-Koordinaten, GPX, Übersichtskarten aus OpenStreetMap und Geocoding-Vorschläge.

## Was das Plugin mitbringt

- **Einheit:** Abschnittsgerüst mit Überblick, Anfahrt, Vor Ort und Versorgung.
- **Steckbrief:** Tabelle aus den Profilfeldern des Revier-Profils.
- **Daten:** `plugins/guide/einheiten.yml`, `plugins/guide/plaene.yml`, `plugins/guide/karten.yml` und `plugins/guide/geocoding.yml` im Buch.
- **Koordinaten:** Umrechnung zwischen Dezimalgrad und Grad/Dezimalminuten (`scripts/koordinaten.py`), Schreibweise je Profil.
- **GPX:** Wegpunkte je Kapitel als GPX 1.1, nur bestätigte Positionen, optional GeoJSON (`exports/gpx.py`).
- **Übersichtskarte:** je Kapitel aus den bestätigten Ortsfeldern, OpenStreetMap-Kacheln, Lizenznachweis auf der Karte und in `karten.yml`, KI-Bilder nur als Skizze (`scripts/karte.py`).
- **Geocoding:** Vorschläge aus Ortsnamen über Nominatim, immer `position.source: suggested`, erst nach Bestätigung gedruckt (`scripts/geocode.py`).
- **Website (0.5.0):** Seitenleiste „Hafen-Steckbrief“ neben dem Lesetext und die GPX-Dateien als Download neben PDF und EPUB (`site/steckbrief.py`, `site/downloads.py`); die Stellen erklärt `plugin.yml` unter `site` (Art `site`, [#829](https://github.com/ploeffler/GhostWriter/issues/829)), die Schnittstelle steht in [Einklinkstellen auf der Website](https://github.com/ploeffler/GhostWriter/blob/main/docs/PLUGINS.md).
- **Prüfungen:** Ort und bestätigte Koordinate je Einheit; bestätigte Position auch bei Ortsverweisen im Text; Quelle und Lizenz je Plan, je Karte und je erzeugter Karte; kein KI-Bild als Plan oder Karte (nur als `skizze`); Hinweis „nicht zur Navigation“ im Impressum und auf jedem Plan, wahlweise als einmalige Erklärung `plugins.guide.bildhinweis: true`; keine unbestätigten Orte auf Karten. Fehlende oder unvollständige Angaben sind in der laufenden Prüfung Hinweise und vor einer Auflage Fehler.

## Profil

`schemas/profil-revier.yml` beschreibt die Felder Ansteuerung, Liegeplätze, Wassertiefen, Versorgung, Funkkanal und Formalitäten. Das Profil wird über `plugins.guide.profile` gewählt (`revier`, `wandern`, `rad`, `stadt`); `season` ergänzt die Saison. Steht der Hinweis „nicht zur Navigation“ in jedem Bild des Buchs, erklärt das `plugins.guide.bildhinweis: true` einmal für das Buch; damit entfällt der Impressums-Hinweis.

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


## Ausgefülltes Beispiel und Abnahme für v1.9.13

[`examples/revier/`](examples/revier/) enthält ein ausgefülltes, künstliches Revier-Beispiel mit Kapitel 2.2, Ortsverweis, bestätigter Testposition und allen Pflichtfeldern. Es belegt das Datenformat, keine tatsächlichen Hafenangaben. Die Bestätigung gilt ausschließlich innerhalb dieser Testdaten; sie ersetzt keine Bestätigung des Autors im eigenen Buch. Es gibt keinen Plan und damit keine fremden Kartenrechte.

Im Programm-Repository, nach Einsetzen des lokalen Pluginpfads:

```sh
python3 scripts/plugins.py export guide/gpx <buch>
python3 scripts/validate_project.py <buch>
```

Für ein vorhandenes Revier-Buch sind die in `schemas/profil-revier.yml` als erforderlich markierten Angaben jetzt tatsächlich Pflicht; unbekannte Tatsachen ausdrücklich als unbekannt kennzeichnen, keine Werte erfinden. In der laufenden Prüfung und beim Einspielen sind fehlende Einheiten und ungültige WGS84-Werte Hinweise, vor einer Auflage Fehler; GPX und Karte lassen ungültige Positionen aus. Ein KI-Bild ist als `skizze` zulässig, als `karte` ein Fehler.

Vor Veröffentlichung am Testbuch prüfen (noch keine bestätigte Live-Abnahme):

1. Nach Freigabe und Tag `guide-v0.5.0` Plugin über den normalen Updateweg einschalten; im Chat und in der Web-App Beschreibung und Einheit öffnen.
2. Kapitel 2.2 mit Gerüst und Steckbrief anlegen, belegte Daten übernehmen; Ortsposition nur vom Autor bestätigen lassen.
3. Pflichtangabe entfernen, Position unbestätigt setzen, Lizenz entfernen und KI-Bild als `karte` eintragen: in der laufenden Prüfung Hinweise, vor einer Auflage Fehler; KI-Bild als `skizze` bleibt zulässig; danach gültigen Stand wiederherstellen.
4. GPX je Kapitel exportieren, Reihenfolge und Koordinaten in einer Karten-App ansehen. Export schreibt nur `exports/guide/`, nicht das Manuskript.
5. Karte erst nach eigener Netzfreigabe erstellen; Quellenzeile und „Nicht zur Navigation“ auf Karte und Probedruck prüfen. Peter bestätigt Chat-/Web-Ansicht.
6. Mit `public.site: true` die Website bauen: Der Steckbrief steht neben dem Abschnitt mit dem Ortsverweis, die GPX-Datei unter „Herunterladen“. Ohne vorherigen Export fehlt der Download, ohne bestätigte Position nennt der Steckbrief keine Zahl.

Automatische Tests prüfen Daten und Ausgaben offline. Karten-App, öffentlicher Plugin-Tag, echtes Buchupdate, Chat-/Web-Ansicht und Probedruck bleiben gesonderte Abnahmeschritte. Andere Profile, Gebietshefte und Ortskärtchen gehören nicht zu diesem MVP.

---
Entwickelt mit Unterstützung von Claude (Anthropic)
Entwickelt mit Unterstützung von Codex (OpenAI)
