## Wofür

Eigene Erlebnisse des Autors **im Original** festhalten, passende Anekdoten für einen Abschnitt vorschlagen und sie anonymisiert oder abgewandelt in den Text einbauen, mit Wahrheitsgehalt und Einverständnis. Gedacht für Biografien, Familien- und Ortsgeschichte. Das Plugin ersetzt die Kernfunktion „Anekdoten“ (`replaces: [anekdoten]`); die Daten bleiben, wo sie waren, und ändern ihr Format nicht.

Das Skript liegt im Buch unter `.ghostwriter/plugins/erinnerung/scripts/anekdoten.py` (Befehle `add`, `list`, `show`, `suggest`, `plan`, `use`, `check`), das Schema unter `.ghostwriter/plugins/erinnerung/schemas/anecdote.schema.json`. Aufruf im Buchordner: `python3 .ghostwriter/plugins/erinnerung/scripts/anekdoten.py . <befehl> …`. Daten: `anekdoten/<id>.yml` im Buch, `series/<ser-id>/anekdoten/<id>.yml` für eine Reihe (nur auf dem Standard-Branch, für alle Bände sichtbar). Ohne Skriptumgebung (nur Chat) die Schritte von Hand führen und die Einträge nach dem Schema in die Dateien schreiben.

## Auslöser

- Befehl **Anekdote erfassen** bzw. **Anekdoten** (Kürzel AN).
- Der Autor erzählt ein eigenes Erlebnis, das ins Buch könnte, oder lädt Text bzw. die Abschrift einer Sprachnotiz dafür hoch.
- Ein `[PLATZHALTER-ANEKDOTE: …]` im Abschnitt, bei Abschnittsplanung, Ghostwriting oder Ideensammlung: freie Anekdoten anbieten (`suggest`).

## Regeln, die immer gelten

- **Nur Eigentümer und Bearbeiter.** Leser bekommen weder Liste noch Schreibaktionen (Rollen aus `team` in `ghostwriter.yml`).
- **Anekdoten kommen nie in Leser-Ansichten, Auflagen oder Exporte**, nur als eingebaute Fassung im Text. Auf Git-Ebene sind die Dateien für jeden mit Lesezugriff auf das Repository lesbar.
- **Erfassen im Original.** Der Text bleibt, wie der Autor ihn erzählt hat; nur strukturieren und nach Fehlendem fragen (Titel, Personen mit Rolle, Ort, Zeit, Themen). Nichts beschönigen, nichts hinzuerfinden. Das Original wird nie überschrieben.
- **Anonymisieren erst beim Einbauen.** Eine Auswahlkarte fragt je Verwendung: Fassung (anonymisiert, abgewandelt, original), Wahrheitsgehalt (wörtlich, frei erzählt, nur als Anlass), Ersetzungen (Original → im Buch, Vorschlag aus den Figuren und Orten des Buchs) und Einverständnis (anonymisiert, liegt vor, nicht nötig mit Begründung). Originalnamen gehen nie in den Buchtext.
- **Der Text im Abschnitt ist ein Vorschlag.** Übernommen wird nur nach ausdrücklicher Bestätigung; erst dann `use` und ein Commit zusammen mit dem Abschnitt. Entwurf ist keine Freigabe.
- **Doppelt verwendet** (in einer Reihe auch in einem anderen Band): den Benutzer fragen, nichts stillschweigend doppelt einbauen.
- **Kein Erinnern erfinden:** Bekanntes beim vorhandenen Namen nennen („gibt es schon als …“), Verworfenes nur mit Hinweis wieder aufgreifen.
- Erwachsene Figuren in sexuellen Szenen, kein Pathos, nichts aus anderen Büchern: die Grundregeln für Buchtext aus `START.md` gelten.
- **Kein ganzes Buch im Chat.** Aus dem Abschnitt nur lesen, was zum Vorschlag nötig ist.

## Ablauf

### 1. Erfassen

Der Autor erzählt im Chat oder lädt Text hoch. Den Eintrag anlegen:

```
python3 .ghostwriter/plugins/erinnerung/scripts/anekdoten.py . add --titel T --text TEXT [--kurzfassung K] [--person "Name:Rolle"] [--ort O] [--zeit Z] [--thema T] [--quelle Q] [--series <ser-id>]
```

Ein Commit auf dem Arbeits-Branch (Reihe: Standard-Branch, wie Serien-Aktionen).

### 2. Vorschlagen

`suggest --section <id>` bzw. `--text "…[PLATZHALTER-ANEKDOTE: …]"` (lesend) nennt freie Einträge; verwendete fehlen, vorgemerkte erscheinen nur für ihren Abschnitt. Vormerken: `plan <id> --section <id>` (`--clear` hebt es auf). `list [--state frei|eingeplant|verwendet]` und `show <id>` zeigen die Sammlung.

### 3. Einbauen

Auswahlkarte nach den Regeln oben, dann den Text als Vorschlag zeigen. Nach ausdrücklicher Bestätigung:

```
python3 .ghostwriter/plugins/erinnerung/scripts/anekdoten.py . use <id> --section <id> --fassung … --wahrheit … --einverstaendnis … [--ersetzung "Original=Im Buch"] [--notiz T]
```

### 4. Vor Auflage und Probedruck

`check` nennt Verwendungen der Fassung „original“ ohne Einverständnisvermerk. Die Warnung „⚠ Anekdote: …“ vor der Auflage zeigt der Kern selbst (blockiert nicht); vorher trotzdem einmal ansprechen. Bei Sachbuch und Biografie gehört der Wahrheitsgehalt zur Qualitätssicherung.

## Abschluss

Kurz sagen, was festgehalten, vorgeschlagen oder eingebaut wurde (Kennung, Fassung, Wahrheitsgehalt, Einverständnis), und was noch offen ist (Bestätigung, Ersetzungen).
