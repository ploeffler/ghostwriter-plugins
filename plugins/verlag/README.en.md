# Plugin verlag (publisher and agent package)

Package for publishers and agents from the approved book: expose, synopsis, reading sample, cover letter per recipient,
author bio and an optional list of recipients contacted. The assistant drafts, the author signs off; nothing is sent
and nothing is invented. Origin: [GhostWriter#651](https://github.com/ploeffler/GhostWriter/issues/651).

Switch on in the book: `plugins: {verlag: {…}}` in `ghostwriter.yml`. Workflow, settings and commands (German): [ANLEITUNG.md](ANLEITUNG.md).

Output: Markdown drafts (Docs, DOCX, PDF via the chat's document tools); the reading sample as a job for the core's
excerpt in book typesetting. Platform check for KDP, Tolino Media, BoD and epubli: [pruefungen/README.md](pruefungen/README.md). Version 0.2.0; core version 1.9.29 or later.

Check: `python scripts/run_tests.py --plugin verlag`.
