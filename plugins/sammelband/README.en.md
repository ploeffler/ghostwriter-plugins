# Collection

English · [Deutsch](README.md)

Dynamic collections for a GhostWriter library ([#1579](https://github.com/ploeffler/GhostWriter/issues/1579)): chapters and sections of several books in your own order, with your own title. The text is resolved from the source books on reading, never copied; a correction in the source book shows up without copying.

**Stage 1.** Define references, resolve them on reading, check broken references. Switching it on in the library settings, the bookshelf view and building the edition (PDF/EPUB) follow in stage 2.

## Data

One collection per file on the library's default branch: `plugins/sammelband/<slug>.yml`.

```yaml
title: Nordadria
subtitle: Gulf of Venice to Kvarner
source: latest            # latest (default) or edition (stage 2)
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

Library-wide, not per book: `level: library`, data under `plugins/sammelband/` on the default branch. The core knows the `library` plugin level (field `level` in `plugin.yml`) from the state released with v1.9.29; enabling and the user interface follow in stage 2.

## Limits

No manuscript text in the collection, only references. Only approved sections go into an edition. Missing references are errors with a location; nothing is remapped. Approvals stay with the core.
