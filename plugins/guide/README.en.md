# Plugin guide

[Deutsch](README.md) · English

Plan guide books as units: scaffold, fact sheet, place references, nautical coordinates and checks for plans and maps.

## What the plugin provides

- **Unit:** section scaffold with overview, access, on site and supplies.
- **Fact sheet:** table from the fields of the area profile.
- **Data:** `plugins/guide/einheiten.yml` and `plugins/guide/plaene.yml` in the book.
- **Checks:** place and confirmed coordinate per unit; source and licence per plan; no AI-generated plan; “not for navigation” notice in the imprint and on every plan.

## Profile

`schemas/profil-revier.yml` describes the fields approach, berths, water depths, supplies, radio channel and formalities. The profile is selected with `plugins.guide.profile` (`revier`, `wandern`, `rad`, `stadt`); `season` adds the season.

## Check

```
python3 scripts/validate_project.py <book>
```

The check changes nothing. It runs during the project check and before an edition.
