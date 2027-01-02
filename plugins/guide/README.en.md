# Plugin guide

[Deutsch](README.md) · English

Plan guide books as units: scaffold, fact sheet, place references, nautical coordinates, GPX, OpenStreetMap overview maps and geocoding suggestions.

## What the plugin provides

- **Unit:** section scaffold with overview, access, on site and supplies.
- **Fact sheet:** table from the fields of the area profile.
- **Data:** `plugins/guide/einheiten.yml`, `plugins/guide/plaene.yml`, `plugins/guide/karten.yml` and `plugins/guide/geocoding.yml` in the book.
- **Coordinates:** conversion between decimal degrees and degrees/decimal minutes (`scripts/koordinaten.py`), notation per profile.
- **GPX:** waypoints per chapter as GPX 1.1, confirmed positions only, optional GeoJSON (`exports/gpx.py`).
- **Overview map:** per chapter from the confirmed place positions, OpenStreetMap tiles, licence notice on the map and in `karten.yml`, AI images only as a sketch (`scripts/karte.py`).
- **Geocoding:** suggestions from place names via Nominatim, always `position.source: suggested`, printed only after confirmation (`scripts/geocode.py`).
- **Website (0.5.0):** “Harbour fact sheet” in the sidebar next to the reading text and the GPX files as downloads next to PDF and EPUB (`site/steckbrief.py`, `site/downloads.py`); the places are declared in `plugin.yml` under `site` (kind `site`, [#829](https://github.com/ploeffler/GhostWriter/issues/829)), the interface is documented in [Site hook-in points](https://github.com/ploeffler/GhostWriter/blob/main/docs/PLUGINS.en.md).
- **Checks:** place and confirmed coordinate per unit; confirmed position also for place references in the text; source and licence per plan, per map and per generated map; no AI image as plan or map (only as `skizze`); “not for navigation” notice in the imprint and on every plan, optionally as the book-wide declaration `plugins.guide.bildhinweis: true`; no unconfirmed places on maps. Missing or incomplete data are hints during the running check and errors before an edition.

## Profile

`schemas/profil-revier.yml` describes the fields approach, berths, water depths, supplies, radio channel and formalities. The profile is selected with `plugins.guide.profile` (`revier`, `wandern`, `rad`, `stadt`); `season` adds the season. If the notice “not for navigation” appears in every image of the book, declare it once with `plugins.guide.bildhinweis: true`; that replaces the imprint notice.

## Coordinates and GPX

```
python3 .ghostwriter/plugins/guide/scripts/koordinaten.py 45.6433 13.7583
python3 scripts/plugins.py export guide/gpx <book>
python3 scripts/plugins.py export guide/gpx <book> --fields '{"geojson": true}'
```

The conversion rounds to one decimal minute and writes `45°38,6′ N 013°45,5′ E`; profile `revier` uses a three-digit longitude, the other profiles do not. The GPX export writes one file per chapter to `exports/guide/` (never into the manuscript), with the unit places in book order and confirmed positions only. The files open in map apps such as OsmAnd, Garmin BaseCamp or QGIS.

## Overview maps and geocoding

Maps and geocoding need an explicit permission in the book: `plugins.guide.network: true`. In a cloud environment, also allow the hosts:

| Service | Host |
|---|---|
| Maps | `tile.openstreetmap.org` |
| Geocoding | `nominatim.openstreetmap.org` |

```
python3 .ghostwriter/plugins/guide/scripts/karte.py <book> --probe
python3 .ghostwriter/plugins/guide/scripts/karte.py <book> --kapitel ch-02
python3 .ghostwriter/plugins/guide/scripts/geocode.py <book> --probe
python3 .ghostwriter/plugins/guide/scripts/geocode.py <book> --ort pl-triest --limit 1
python3 .ghostwriter/plugins/guide/scripts/geocode.py <book> --apply pl-triest --confirm
```

The map is built from the confirmed positions of the places in the chapter and written to `plugins/guide/karten/`; `plugins/guide/karten.yml` records source, licence (ODbL 1.0), `ai_generated: false`, notice and places. The map shows “© OpenStreetMap contributors · ODbL 1.0” and “Not for navigation.” The assistant places it as a medium after approval with `scripts/images.py add … --source own --credit "© OpenStreetMap contributors, ODbL 1.0"`.

Geocoding suggestions land in `plugins/guide/geocoding.yml` with `position.source: suggested`. They are never printed; GPX and maps take `confirmed` only. `--apply` shows the block, `--confirm` writes `position.source: confirmed` to `story/places.yml`. Only the author sets `confirmed`.

## Check

```
python3 scripts/validate_project.py <book>
```

The check changes nothing. It runs during the project check and before an edition.


## Worked example and v1.9.13 acceptance

[`examples/revier/`](examples/revier/) is a complete synthetic coastal-guide example with chapter 2.2, a place reference, a confirmed test position and all required profile fields. These are format fixtures, not real harbour information. Confirmation applies only to the fixture; the author must confirm real book positions separately. No third-party chart is included.

Required fields from `schemas/profil-revier.yml` are now checked. Mark unknown facts explicitly as unknown rather than inventing them. During the running check and during the plugin update, missing units and invalid WGS84 values are hints; before an edition they are errors. GPX and maps exclude invalid positions. An AI image is allowed as `skizze`, but not as `karte`.

Pending live acceptance: publish `guide-v0.5.0` after approval, enable via the normal book update, create a unit and fact sheet, confirm its documented position as the author, check missing-field/unconfirmed-position/missing-license/AI-map counterexamples (hints during the running check, errors before an edition; an AI `skizze` stays allowed), open exported GPX in a mapping app, generate a map only after network consent, and inspect attribution and “Nicht zur Navigation” in the proof. With `public.site: true`, build the website: the fact sheet appears next to the section with the place reference and the GPX file under “Download”; without a prior export the download is missing, and without a confirmed position the fact sheet names no number. Peter must confirm the chat and web views. Export goes under `exports/guide/`, never into the manuscript.

Offline tests do not establish live book-update, mapping-app, chat/web or print-proof acceptance. Other profiles, personal area booklets and place cards are outside this MVP.

---
Developed with support from Claude (Anthropic)
Developed with support from Codex (OpenAI)
