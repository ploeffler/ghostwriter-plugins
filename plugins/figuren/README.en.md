# Characters

English · [Deutsch](README.md)

Plugin **figuren** (ghostwriter-plugins#6): images for novel characters and conversations with characters. It takes over the core functions **character image** (GhostWriter#540) and **talk to a character** (#432, #430) as a plugin; without the plugin the core works as before.

- **Character image** (FB): project image style, prompt from character profile and style, image variants per character with prompt and checksum, targeted changes such as "clothing only", check for changed files and identical clothing.
- **Talk to a character**: speak with a character in chat, with knowledge limited to a place in the book; insights go into the character profile only one by one and after confirmation.
- **Family tree and relationship network** (ST, BN): characters across generations or arbitrary relationships as SVG or PNG, with uncertain details marked, filters by chapter and period, and optionally as a draft image in the front or back matter; in the web app as the **Beziehungen** tab.

## Capability levels

| Level | What works | Requirement |
|---|---|---|
| Chat only | Instructions, image style and prompts in conversation, talking to a character (profile and knowledge via the core scripts) | nothing |
| With a script environment | Save image style, build prompt, store, choose and check variants | Python with `pyyaml` |
| With network and provider key | Images through the core's media queue (fal.ai, GhostWriter#701) | Key and budget of the owner; the plugin builds no provider access of its own |

## Enable

```yaml
# ghostwriter.yml
plugins:
  figuren: {}
```

Books that already use character images (recognizable by `images/stil.yml` or `characters/*/bilder.yml`) get the plugin switched on by the update (`plugins.migrate` in the core). Commands: **Character image** (FB), **Talk to character**, **Family tree** (ST), **Relationship network** (BN).

## Data in the book

They stay where they are, in an unchanged format: `images/stil.yml` (image style, schema `schemas/image-style.schema.json`), `characters/<char-id>/bilder.yml` and `characters/<char-id>/bilder/` (schema `schemas/figure-images.schema.json`). The image style stays in the core; illustrations may use it too.

## Script

```
python figurenbild.py <book> stil [show|set '<json>'] [--serie <stil.yml>]
python figurenbild.py <book> prompt <character> [--art portraet|szene] [--kleidung T] [--ausdruck T] [--ort T] [--ausschnitt T] [--szene T]
python figurenbild.py <book> variante <character> <image> --prompt-datei <file> [--art aenderung --eingabe bild-001]
python figurenbild.py <book> waehlen <character> <image-id> --status idee|gewaehlt|referenz
python figurenbild.py <book> liste [<character>] | pruefen
python stammbaum.py <book> [--view tree|network] [--format svg|png] [--out file]
python stammbaum.py <book> --view network --chapter ch-… --from 1944 --to 1945 --text
python stammbaum.py <book> --view network --format png --image mat-nachwort --caption "Relationships"
```

## Stays in the core

The characters themselves (`characters/`, profile image), timeline and knowledge state, `characters.py interview`, illustrations and reference images, the `portraits` analysis, the views (style cards, variant comparison, conversation control card: ghostwriter-ui). Characters of a series are handled by the core script.
