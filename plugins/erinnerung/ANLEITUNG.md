## Wofür

Eigene Erlebnisse des Autors **im Original** festhalten, passende Anekdoten für einen Abschnitt vorschlagen und sie anonymisiert oder abgewandelt in den Text einbauen, mit Wahrheitsgehalt und Einverständnis. Gedacht für Biografien, Familien- und Ortsgeschichte. Das Plugin ersetzt die Kernfunktion „Anekdoten“ (`replaces: [anekdoten]`); die Daten bleiben, wo sie waren, und ändern ihr Format nicht.

Seit Version 0.2.0 gehört auch **Material einbringen** (Befehl ME) dazu, siehe unten „Material einbringen“. Das Plugin ersetzt dann auch die Kernfunktion `material`; Colorieren bleibt im Kern.

Das Skript liegt im Buch unter `.ghostwriter/plugins/erinnerung/scripts/anekdoten.py` (Befehle `add`, `list`, `show`, `suggest`, `plan`, `use`, `check`), das Schema unter `.ghostwriter/plugins/erinnerung/schemas/anecdote.schema.json`. Aufruf im Buchordner: `python3 .ghostwriter/plugins/erinnerung/scripts/anekdoten.py . <befehl> …`. Daten: `anekdoten/<id>.yml` im Buch, `series/<ser-id>/anekdoten/<id>.yml` für eine Reihe (nur auf dem Standard-Branch, für alle Bände sichtbar). Ohne Skriptumgebung (nur Chat) die Schritte von Hand führen und die Einträge nach dem Schema in die Dateien schreiben.

## Auslöser

- Befehl **Anekdote erfassen** bzw. **Anekdoten** (Kürzel AN); **Material einbringen** (Kürzel ME) siehe unten.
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

## Material einbringen

Befehl **Material einbringen** bzw. **Add material** (Kürzel ME). Ein hochgeladenes Foto, Foto vom Foto, Dokument (Urkunde, Brief) oder eine Rückgabe zum Buch startet den Ablauf auch ohne Befehl. Das Skript liegt unter `.ghostwriter/plugins/erinnerung/scripts/material.py` (Befehle `add`, `prepare`, `mark`, `list`), das Schema `material.schema.json` im Plugin. Daten: `quellen/<datum>-<kurzname>/` mit `material.yml`, unverändert wie bisher (`data_roots: [quellen/]`).

### Regeln für Material

- **Das Original bleibt unverändert** unter `quellen/<datum>-<kurzname>/original.<endung>`; ein vorhandener Ordner wird nie überschrieben.
- **Niemanden am Gesicht erkennen**, nie aus Ähnlichkeit schließen. Zuordnungen nur aus Angaben von Autor oder Zeitzeugen, Unbekannte als Frage.
- **Nie Fotos mit Minderjährigen und nie amtliche Dokumente an externe Dienste** (`external_allowed`). Kein KI-Hochrechnen, keine Gesichtsverbesserung, keine Retusche.
- Beschreibung nur aus Sichtbarem und Erzähltem; Fehlendes gehört unter `offen`.
- Speichern mit `validate` und einem Commit auf dem Arbeits-Branch; nichts ins Buch übernehmen ohne ausdrückliche Bestätigung. Manuskriptseiten nur selbst lesen, nie an externe Bilddienste.
- Nur Eigentümer und Bearbeiter.

### Ablauf

1. **Art bestimmen** (`foto`, `foto-vom-foto`, `dokument`, `rueckgabe`) und fragen, ob Kinder oder Jugendliche zu sehen sind (`--minors`; im Zweifel ja).
2. **Ablegen:** `python3 .ghostwriter/plugins/erinnerung/scripts/material.py . add <datei> --art … --name <kurzname> [--date JJJJ-MM-TT] [--minors]`.
3. **Beschreiben:** nur Sichtbares und Erzähltes in `beschreibung`, Fehlendes in `offen`.
4. **Aufbereiten:** `material.py . prepare <ordner>` (braucht OpenCV): Blatt erkennen und gerade richten, zuschneiden, Ausleuchtung angleichen, CLAHE, leichtes Entrauschen → `bearbeitet.jpg`. Schwarz-Weiß bleibt Schwarz-Weiß.
5. **Nummerieren und markieren:** Personen von links nach rechts nummerieren (Rahmen im aufbereiteten Bild), `sicher` = ja | vermutlich | unbekannt mit `quelle`; `material.py . mark <ordner> --items <datei>` → `markiert.jpg`.
6. **Abschreiben und abgleichen** (Dokumente, Rückgaben): Abschrift je Block mit Abgleich gegen das Buch (bestätigt, neu, Widerspruch); Figurenblätter, offene Fragen und Chronologie nachziehen.
7. **Fürs Buch vormerken:** Kapitel, sachliche Bildunterschrift, Rechte-Hinweis in `buch` der `material.yml`; `material.py . list --write` aktualisiert `quellen/verzeichnis.md`.
8. **Speichern und Abschluss:** `validate`, Commit, dann im Chat sagen, was abgelegt wurde, wer markiert oder unbekannt ist, was neu oder widersprüchlich ist; `markiert.jpg` zeigen.

**Colorieren** (nur Fotos) bleibt im Kern: `python3 scripts/material.py . colorize <ordner> …` mit denselben Sperren; Voraussetzung ist ein aufbereitetes Foto (`bearbeitet.jpg`) aus Schritt 4. Ein Plugin-Aufruf von `colorize` gibt es nicht. Die Aufbereitung für Rückgaben beim Einchecken (`checkin.py`) bleibt ebenfalls im Kern (`material.enhance`).

## Abschluss

Kurz sagen, was festgehalten, vorgeschlagen oder eingebaut wurde (Kennung, Fassung, Wahrheitsgehalt, Einverständnis), und was noch offen ist (Bestätigung, Ersetzungen).
