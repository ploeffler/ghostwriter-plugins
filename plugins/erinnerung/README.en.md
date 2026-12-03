# Memory (erinnerung)

English · [Deutsch](README.md)

Plugin **erinnerung** (ghostwriter-plugins#5) for biographies, family and local history. Version 0.1.0 contains **anecdotes**: capture your own experiences in the original, suggest fitting ones and work them into a section anonymised or altered. The core skill `ghostwriter-anekdoten` and the core script `scripts/anekdoten.py` (GhostWriter#643) moved here. Material, family tree and colourising follow later or stay in the core.

## Capability levels

| Level | What works | Requirement |
|---|---|---|
| Chat only | Capture, suggest, work in by the guide; entries by hand following the schema | nothing |
| With a script environment | `add`, `list`, `show`, `suggest`, `plan`, `use`, `check` | Python with `pyyaml` and `jsonschema` |

The plugin needs no network and no keys.

## Enabling

```yaml
# ghostwriter.yml
plugins:
  erinnerung: {}
```

Commands: **Capture anecdote** and **Anecdotes** (short AN; the commands keep the German names in the book's guide). The plugin replaces the core function `anekdoten` (`replaces`); without the plugin the core works as before. Books that already have `anekdoten/` get the plugin switched on by the core migration.

## Data in the book

The data stays where it was and keeps its format (`data_roots: [anekdoten/]`):

- `anekdoten/<id>.yml` in the book,
- `series/<ser-id>/anekdoten/<id>.yml` for a series (default branch, visible in every volume),
- schema `schemas/anecdote.schema.json` (in the plugin).

## What stays in the core

The edition warning `anecdote_warnings` (original without a consent note) and the form view `anecdotes` stay in the core and in ghostwriter-ui.

## Rules

Owners and editors only; anecdotes never appear in reader views, editions or exports except as the worked-in version in the text. The text in a section is a proposal and is taken over only after explicit confirmation. Details: [`ANLEITUNG.md`](ANLEITUNG.md) (German).

## Checking

```
python scripts/run_tests.py --plugin erinnerung
python scripts/check_plugins.py plugins/erinnerung
```
