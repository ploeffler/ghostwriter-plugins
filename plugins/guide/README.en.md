# Plugin guide

[Deutsch](README.md) · English

Plan guide books as units: scaffold, fact sheet, place references, nautical coordinates and checks for plans and maps.

## What the plugin provides

- **Unit:** section scaffold with overview, access, on site and supplies.
- **Fact sheet:** table from the fields of the area profile.
- **Data:** `plugins/guide/einheiten.yml` and `plugins/guide/plaene.yml` in the book.
- **Coordinates:** conversion between decimal degrees and degrees/decimal minutes (`scripts/koordinaten.py`), notation per profile.
- **GPX:** waypoints per chapter as GPX 1.1, confirmed positions only, optional GeoJSON (`exports/gpx.py`).
- **Checks:** place and confirmed coordinate per unit; confirmed position also for place references in the text; source and licence per plan and per map; no AI-generated plan; “not for navigation” notice in the imprint and on every plan.

## Profile

`schemas/profil-revier.yml` describes the fields approach, berths, water depths, supplies, radio channel and formalities. The profile is selected with `plugins.guide.profile` (`revier`, `wandern`, `rad`, `stadt`); `season` adds the season.

## Coordinates and GPX

```
python3 .ghostwriter/plugins/guide/scripts/koordinaten.py 45.6433 13.7583
python3 scripts/plugins.py export guide/gpx <book>
python3 scripts/plugins.py export guide/gpx <book> --fields '{"geojson": true}'
```

The conversion rounds to one decimal minute and writes `45°38,6′ N 013°45,5′ E`; profile `revier` uses a three-digit longitude, the other profiles do not. The GPX export writes one file per chapter to `exports/guide/` (never into the manuscript), with the unit places in book order and confirmed positions only. The files open in map apps such as OsmAnd, Garmin BaseCamp or QGIS.

## Check

```
python3 scripts/validate_project.py <book>
```

The check changes nothing. It runs during the project check and before an edition.
