# Plugin pdf-gestaltung

[Deutsch](README.md) · English

Reusable PDF design styles for GhostWriter: colours, fonts, headers and footers, backgrounds and frames. A style is chosen as a preset for the library, a series or a book; the book can override single values.

## Styles

| Style | Character |
|---|---|
| `klassisch` | Serif type, footer with rule and `– page –`, chapter in the header |
| `modern` | Sans-serif type, book title in the header, slim blue frame, page number outer bottom |

The values follow `schemas/pdf-style.schema.json` in the core. There are no executable templates, no URLs and no TeX inside the values.

## Select

Create `plugins/pdf-gestaltung/style.yml` in the book:

```yaml
style: {plugin: pdf-gestaltung, style: klassisch, version: 0.1.0, commit: <source commit>}
```

Library and series may keep the same file under `plugins/pdf-gestaltung/style.yml` and `series/<id>/plugins/pdf-gestaltung/style.yml`. Order: plugin → library → series → book → explicitly set `typesetting` values.

## Check

```
python3 scripts/pdf_styles.py <book> --format pdf
```

The report names value and origin per sheet value; the typesetting applies the values (`build_edition.py`).
