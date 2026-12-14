# leserunde plugin

[Deutsch](README.md) · English

Test-reader rounds with a questionnaire and evaluation: collect feedback for a checkout, compare it across all readers, and turn it into findings sourced as “test reader” for the core review.

## What the plugin provides

- **One round per checkout:** `plugins/leserunde/runden/<checkout>.yml` with reader, chapters, questions and answers.
- **Questionnaire:** Markdown form `plugins/leserunde/runden/<checkout>-fragebogen.md` with questions, chapter ratings and a YAML answer block.
- **Import answers:** YAML, JSON or the filled-in Markdown; writes findings to `editorial/testleser-<checkout>.yml` with `quelle: Testleser …`.
- **Evaluation across readers:** stopping points with majorities, chapter ratings with averages, recurring places and quotes (`auswertung`, also `--json`).
- **Checks:** missing checkouts, unknown chapters, invalid ratings, answers without a findings file.

## Commands

```
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . start GW-7F3A
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . fragebogen GW-7F3A
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . antwort GW-7F3A antworten.yml
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . auswertung
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . liste
```

`start` reads the checkout from `checkouts.yml`; the checkout itself stays in the core. Add extra questions with `--question "…"` (repeatable). `antwort` accepts the filled-in Markdown file or a YAML/JSON file. `auswertung --json` returns the numbers for further processing.

## Answer format

```yaml
stop: "chapter 4, middle"
unclear: "the sister's character"
surprise: "the time jump at the end"
change: "fewer flashbacks"
ratings:
  ch-01: 2
  ch-02: 4
quotes:
  - chapter: ch-02
    section: sec-08
    text: "I lost the thread here."
```

Ratings run from 1 (very good) to 5 (poor). Quotes are observations, not automatic changes.

## Limits

No network, no external services, no manuscript text leaves the book. The plugin changes neither the manuscript nor approvals; findings stay suggestions for the core review. The checkout is never ended automatically.
