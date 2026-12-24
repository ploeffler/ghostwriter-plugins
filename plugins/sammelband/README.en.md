# Collection

English · [Deutsch](README.md)

Dynamic collections for a GhostWriter library ([#1579](https://github.com/ploeffler/GhostWriter/issues/1579)): chapters and sections of several books in your own order, with your own title. The text is resolved from the source books on reading, never copied; a correction in the source book shows up without copying.

**Stage 2.** Building the edition needs core v2.0.0 or later. Define references, resolve them on reading, check broken references, switch it on in the library settings, see it in the bookshelf and build the edition (PDF/EPUB).

## Data

One collection per file on the library's default branch: `plugins/sammelband/<slug>.yml`.

```yaml
title: Nordadria
subtitle: Gulf of Venice to Kvarner
source: latest            # latest (default) or edition
parts:
  - book: buch/adria
    chapter: ch-01-revier-im-ueberblick
    sections: [sec-01-01-gebrauch, sec-01-02-bora]
  - book: buch/italiens-ostkueste
    chapter: ch-05-golf-von-venedig
    title: Gulf of Venice to Chioggia
```

`book` is a book branch (`buch/<slug>`) or a folder with `ghostwriter.yml`. `chapter` and `sections` take the identifier, the number (`2`, `2.1`) or the file name.

## Commands

```
python scripts/sammelband.py list    --library <library>
python scripts/sammelband.py resolve <slug> --library <library> [--text] [--json]
python scripts/sammelband.py check   --library <library> [--json]
```

- `list` shows the collections.
- `resolve` resolves order and titles; with `--text` it adds the current manuscript text without copying anything. When a section changes in the source book, the next call shows the new state.
- `check` reports broken references: missing book, chapter or section, missing section file, duplicate entry, unknown source. The same check registers with the core as `verweise`.

## Enabling

Library-wide, not per book: `level: library`, data under `plugins/sammelband/` on the default branch. Switch it on in the library settings, tab “Bibliothek”, under **Plugins der Bibliothek**; this writes `plugins.sammelband.enabled: true` to `assistant.yml`. The collection then appears in the bookshelf in its own “Sammelbände” section.

## Building an edition

```
python scripts/build_edition.py <library> --collection <slug> --edition N \
    [--source latest|edition] [--formats pdf,epub] [--date YYYY-MM-DD] [--out FOLDER]
```

`source: latest` (default) takes the current state of the source books, `source: edition` the latest edition of each source book (tag `<short-title>-auflage-N`). A fix in a source book therefore appears in the next edition. `edition.yml` in the output folder records which source states are included. Check without building: `python scripts/build_collection.py check`.

## Limits

No manuscript text in the collection, only references. Only approved sections go into an edition. Missing references are errors with a location; nothing is remapped. Approvals stay with the core.
