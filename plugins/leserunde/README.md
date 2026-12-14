# Plugin leserunde

[English](README.en.md) · Deutsch

Testleser-Runden mit Fragebogen und Auswertung: Rückmeldungen zu einem Checkout einsammeln, über alle Leser vergleichen und als Befunde mit Quelle „Testleser“ in die Hinweisdurchsicht geben.

## Was das Plugin mitbringt

- **Runde je Checkout:** `plugins/leserunde/runden/<checkout>.yml` mit Leser, Kapiteln, Fragen und Antworten.
- **Fragebogen:** Markdown-Formular `plugins/leserunde/runden/<checkout>-fragebogen.md` mit Fragen, Kapitelbewertung und YAML-Antwortblock.
- **Antworten einlesen:** YAML, JSON oder ausgefülltes Markdown; danach Befunde in `editorial/testleser-<checkout>.yml` mit `quelle: Testleser …`.
- **Auswertung über alle Leser:** Abbruchstellen mit Mehrheiten, Kapitelbewertungen mit Durchschnitt, häufige Stellen und Zitate (`auswertung`, auch `--json`).
- **Prüfung:** fehlende Checkouts, unbekannte Kapitel, ungültige Bewertungen, Antworten ohne Befunddatei.

## Befehle

```
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . start GW-7F3A
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . fragebogen GW-7F3A
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . antwort GW-7F3A antworten.yml
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . auswertung
python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . liste
```

`start` liest den Checkout aus `checkouts.yml`; der Checkout selbst bleibt im Kern. Zusätzliche Fragen gehen mit `--question "…"` (mehrfach möglich). `antwort` nimmt die ausgefüllte Markdown-Datei oder eine YAML-/JSON-Datei. `auswertung --json` liefert die Zahlen für eine Weiterverarbeitung.

## Antwortformat

```yaml
stop: "Kapitel 4, Mitte"
unclear: "Die Figur der Schwester"
surprise: "Der Zeitsprung am Ende"
change: "Weniger Rückblenden"
ratings:
  ch-01: 2
  ch-02: 4
quotes:
  - chapter: ch-02
    section: sec-08
    text: "Hier habe ich den Faden verloren."
```

Bewertungen gehen von 1 (sehr gut) bis 5 (schlecht). Zitate sind Beobachtungen, keine automatischen Änderungen.

## Grenzen

Kein Netz, keine externen Dienste, keine Weitergabe von Manuskripttext. Das Plugin ändert kein Manuskript und keine Freigabe; Befunde bleiben Vorschläge für die Hinweisdurchsicht. Der Checkout wird nie automatisch beendet.
