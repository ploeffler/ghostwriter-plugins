# Erinnerung

[English](README.en.md) · Deutsch

Plugin **erinnerung** (ghostwriter-plugins#5) für Biografien, Familien- und Ortsgeschichte. Version 0.2.0 enthält **Anekdoten** (eigene Erlebnisse im Original festhalten, passende vorschlagen und anonymisiert oder abgewandelt einbauen; Skill `ghostwriter-anekdoten` und `scripts/anekdoten.py` des Kerns, GhostWriter#643) und **Material** (Fotos, Fotos von Fotos, Dokumente und Rückgaben ablegen, aufbereiten, beschreiben und markieren; Skill `ghostwriter-material` und `scripts/material.py` des Kerns, GhostWriter#574). Stammbaum folgt, Colorieren bleibt im Kern.

## Fähigkeitsstufen

| Stufe | Was geht | Voraussetzung |
|---|---|---|
| Nur Chat | Erfassen, Vorschlagen, Einbauen nach Anleitung; Einträge von Hand nach dem Schema | nichts |
| Mit Skriptumgebung | Anekdoten: `add`, `list`, `show`, `suggest`, `plan`, `use`, `check`; Material: `add`, `list` | Python mit `pyyaml` und `jsonschema` |
| Mit Bildaufbereitung | Material: `prepare`, `mark` | zusätzlich `opencv-python-headless` und `numpy` |

Das Plugin braucht kein Netz und keine Schlüssel.

## Einschalten

```yaml
# ghostwriter.yml
plugins:
  erinnerung: {}
```

Befehle: **Anekdote erfassen** und **Anekdoten** (Kürzel AN), **Material einbringen** (Kürzel ME). Das Plugin ersetzt die Kernfunktionen `anekdoten` und `material` (`replaces`); ohne das Plugin arbeitet der Kern wie bisher. Bücher, die schon `anekdoten/` oder `quellen/` haben, bekommen das Plugin über die Migration des Kerns eingeschaltet.

## Daten im Buch

Die Daten bleiben an ihrem Platz und ändern ihr Format nicht (`data_roots: [anekdoten/]`):

- `anekdoten/<id>.yml` im Buch,
- `series/<ser-id>/anekdoten/<id>.yml` für eine Reihe (Standard-Branch, in allen Bänden sichtbar),
- Schema `schemas/anecdote.schema.json` (im Plugin),
- `quellen/<datum>-<kurzname>/` mit `material.yml`, `original.<endung>`, `bearbeitet.jpg`, `markiert.jpg` und dem Verzeichnis `quellen/verzeichnis.md` (`data_roots: [quellen/]`), Schema `schemas/material.schema.json` (im Plugin).

## Was im Kern bleibt

Die Auflagenwarnung `anecdote_warnings` (Original ohne Einverständnisvermerk) und die Formularansicht `anecdotes` bleiben im Kern bzw. in ghostwriter-ui. Ebenso bleiben **Colorieren** (`colorize.py`, Action `colorize.yml`, Sperren für Kinderbilder und Dokumente) und `material.enhance` (Aufbereitung der Rückgabe in `checkin.py`) im Kern; das Skript des Plugins hat daher keinen Befehl `colorize`.

## Regeln

Nur Eigentümer und Bearbeiter; Fotos mit Minderjährigen und Dokumente gehen nie an externe Dienste, niemand wird am Gesicht erkannt, das Original bleibt unverändert. Anekdoten erscheinen nie in Leser-Ansichten, Auflagen oder Exporten außer als eingebaute Fassung im Text. Der Text im Abschnitt ist ein Vorschlag und wird nur nach ausdrücklicher Bestätigung übernommen. Details: [`ANLEITUNG.md`](ANLEITUNG.md).

## Prüfen

```
python scripts/run_tests.py --plugin erinnerung
python scripts/check_plugins.py plugins/erinnerung
```
