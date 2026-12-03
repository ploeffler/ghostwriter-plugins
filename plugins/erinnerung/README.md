# Erinnerung

[English](README.en.md) · Deutsch

Plugin **erinnerung** (ghostwriter-plugins#5) für Biografien, Familien- und Ortsgeschichte. Version 0.1.0 enthält **Anekdoten**: eigene Erlebnisse im Original festhalten, passende vorschlagen und anonymisiert oder abgewandelt in einen Abschnitt einbauen. Der Skill `ghostwriter-anekdoten` und das Skript `scripts/anekdoten.py` des Kerns (GhostWriter#643) sind hier aufgegangen. Material, Stammbaum und Colorieren folgen später oder bleiben im Kern.

## Fähigkeitsstufen

| Stufe | Was geht | Voraussetzung |
|---|---|---|
| Nur Chat | Erfassen, Vorschlagen, Einbauen nach Anleitung; Einträge von Hand nach dem Schema | nichts |
| Mit Skriptumgebung | `add`, `list`, `show`, `suggest`, `plan`, `use`, `check` | Python mit `pyyaml` und `jsonschema` |

Das Plugin braucht kein Netz und keine Schlüssel.

## Einschalten

```yaml
# ghostwriter.yml
plugins:
  erinnerung: {}
```

Befehle: **Anekdote erfassen** und **Anekdoten** (Kürzel AN). Das Plugin ersetzt die Kernfunktion `anekdoten` (`replaces`); ohne das Plugin arbeitet der Kern wie bisher. Bücher, die schon `anekdoten/` haben, bekommen das Plugin über die Migration des Kerns eingeschaltet.

## Daten im Buch

Die Daten bleiben an ihrem Platz und ändern ihr Format nicht (`data_roots: [anekdoten/]`):

- `anekdoten/<id>.yml` im Buch,
- `series/<ser-id>/anekdoten/<id>.yml` für eine Reihe (Standard-Branch, in allen Bänden sichtbar),
- Schema `schemas/anecdote.schema.json` (im Plugin).

## Was im Kern bleibt

Die Auflagenwarnung `anecdote_warnings` (Original ohne Einverständnisvermerk) und die Formularansicht `anecdotes` bleiben im Kern bzw. in ghostwriter-ui.

## Regeln

Nur Eigentümer und Bearbeiter; Anekdoten erscheinen nie in Leser-Ansichten, Auflagen oder Exporten außer als eingebaute Fassung im Text. Der Text im Abschnitt ist ein Vorschlag und wird nur nach ausdrücklicher Bestätigung übernommen. Details: [`ANLEITUNG.md`](ANLEITUNG.md).

## Prüfen

```
python scripts/run_tests.py --plugin erinnerung
python scripts/check_plugins.py plugins/erinnerung
```
