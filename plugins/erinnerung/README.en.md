# Memory (erinnerung)

English · [Deutsch](README.md)

Plugin **erinnerung** (ghostwriter-plugins#5) for biographies, family and local history. Version 0.2.0 contains **anecdotes** (capture your own experiences in the original, suggest fitting ones and work them into a section anonymised or altered; core skill `ghostwriter-anekdoten` and `scripts/anekdoten.py`, GhostWriter#643) and **material** (file, prepare, describe and mark photos, photos of photos, documents and returned proofs; core skill `ghostwriter-material` and `scripts/material.py`, GhostWriter#574). Family tree follows, colourising stays in the core.

## Capability levels

| Level | What works | Requirement |
|---|---|---|
| Chat only | Capture, suggest, work in by the guide; entries by hand following the schema | nothing |
| With a script environment | Anecdotes: `add`, `list`, `show`, `suggest`, `plan`, `use`, `check`; material: `add`, `list` | Python with `pyyaml` and `jsonschema` |
| With image preparation | Material: `prepare`, `mark` | additionally `opencv-python-headless` and `numpy` |

The plugin needs no network and no keys.

## Enabling

```yaml
# ghostwriter.yml
plugins:
  erinnerung: {}
```

Commands: **Capture anecdote** and **Anecdotes** (short AN), **Add material** (short ME; the commands keep the German names in the book's guide). The plugin replaces the core functions `anekdoten` and `material` (`replaces`); without the plugin the core works as before. Books that already have `anekdoten/` or `quellen/` get the plugin switched on by the core migration.

## Data in the book

The data stays where it was and keeps its format (`data_roots: [anekdoten/]`):

- `anekdoten/<id>.yml` in the book,
- `series/<ser-id>/anekdoten/<id>.yml` for a series (default branch, visible in every volume),
- schema `schemas/anecdote.schema.json` (in the plugin),
- `quellen/<date>-<short-name>/` with `material.yml`, `original.<extension>`, `bearbeitet.jpg`, `markiert.jpg` and the index `quellen/verzeichnis.md` (`data_roots: [quellen/]`), schema `schemas/material.schema.json` (in the plugin).

## What stays in the core

The edition warning `anecdote_warnings` (original without a consent note) and the form view `anecdotes` stay in the core and in ghostwriter-ui. **Colourising** (`colorize.py`, action `colorize.yml`, blocks for images of children and documents) and `material.enhance` (preparing a returned proof in `checkin.py`) stay in the core too, so the plugin script has no `colorize` command.

## Rules

Owners and editors only; photos of minors and documents never go to external services, nobody is recognised by face, the original stays unchanged. Anecdotes never appear in reader views, editions or exports except as the worked-in version in the text. The text in a section is a proposal and is taken over only after explicit confirmation. Details: [`ANLEITUNG.md`](ANLEITUNG.md) (German).

## Checking

```
python scripts/run_tests.py --plugin erinnerung
python scripts/check_plugins.py plugins/erinnerung
```
