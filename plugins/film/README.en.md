# Film

English · [Deutsch](README.md)

Plugin **film** (ghostwriter-plugins#3): create a teaser or short film from a GhostWriter book. The former skill `buchteaser` from ghostwriter-skills has been merged into it.

Flow: storyboard → define single shots → pre-produce characters, poses, stages and props → generate or import clips → check → cut → archive in the book repository.

## Capability levels

| Level | What works | Requirement |
|---|---|---|
| Chat only | Instructions, storyboard, image needs, prompts, checklists, pre-flight as a confirmed checklist; with manually generated clips | nothing |
| With a script environment | Storyboard check, budget and remaining credit, resumption, cut plan, jitter check, shot-to-shot comparison | Python (jitter check and comparison: `numpy`, `pillow`; `ffmpeg` splits videos) |
| With network and provider key | Clips through the core's media queue (fal.ai, GhostWriter#701) | Key and budget of the owner; the plugin builds no provider access of its own |

Plus the **export for animated trailers and film adaptations** (stage 1, [#523](https://github.com/ploeffler/GhostWriter/issues/523)): a production package for [claude-make-an-anime](https://github.com/makevoid/claude-make-an-anime) (MIT) built from selected sections — story, character and location sheets, explicitly selected references, style bible, cast, shot list with call estimate and a provenance manifest. No provider call, no upload, no pilot; whatever is missing stays open in the package's `docs/FEHLT.md`.

## Enable

```yaml
# ghostwriter.yml
plugins:
  film:
    format: "16:9"
    fps: 24
    budget_usd: 1.0     # default, not an order
```

Commands: **Film** (FI), **Book teaser** (BT, same flow with teaser defaults).

## Data in the book

`plugins/film/<film-id>/`: `film.yml` (storyboard), `budget.yml`, `anfragen.yml` (requests), `vorpruefung.yml` (pre-flight), `anschluesse.yml` (connections), `schnittplan.json` (cut plan), plus handover, learning log and prompt templates. Media (images, clips, export) stay in the book's media folders or `marketing/film/`.

## Scripts

```
python scripts/film_tools.py init <book> <film>
python scripts/film_tools.py check|status|budget|cutplan <book> <film>
python scripts/film_tools.py gate <book> <film> <shot> --confirmed
python scripts/film_qa.py jitter <frames-folder|video> [--region name=x0,y0,x1,y1]
python scripts/film_qa.py compare <last-frame> <first-frame> <output.png>
python scripts/anime_export.py <book> list --film <film>
python scripts/anime_export.py <book> export --film <film> --abschnitte sec-… --ziel trailer --laufzeit 30
python scripts/anime_export.py <book> verify exports/film/anime-<film>
```

In a book the scripts live under `.ghostwriter/plugins/film/scripts/`. Details and the whole flow are in [`ANLEITUNG.md`](ANLEITUNG.md) (German).

## Limits

- No paid generation without the owner's budget approval; the upper limit is not an order.
- No whole book in the chat; characters are clearly adult in every scene.
- Example packages from book repositories stay private.
- Measurements (jitter check, comparison) are approximations and do not replace viewing.
- The anime export starts no production: it only writes files to `exports/film/`. Reference clearance, cost approval and publication stay separate acts, and a package holding manuscript text does not belong in a public repository.
