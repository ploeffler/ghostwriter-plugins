# Figuren

[English](README.en.md) · Deutsch

Plugin **figuren** (ghostwriter-plugins#6): Bilder für Romanfiguren und Gespräche mit Figuren. Es übernimmt die Kernfunktionen **Figurenbild** (GhostWriter#540) und **Figurengespräch** (#432, #430) als Plugin; ohne das Plugin arbeitet der Kern wie bisher.

- **Figurenbild** (FB): Bildstil des Projekts, Prompt aus Figurenprofil und Stil, Bildvarianten je Figur mit Prompt und Prüfsumme, gezielte Änderungen wie „nur Kleidung“, Prüfung auf veränderte Dateien und gleiche Kleidung.
- **Figurengespräch**: im Chat mit einer Figur sprechen, mit Wissensstand bis zu einer Stelle im Buch; Fundstücke und Erkenntnisse kommen nur einzeln und nach Bestätigung ins Figurenprofil, die Ausbeute am Ende sichert das Gespräch und übernimmt nur Angekreuztes.
- **Stammbaum und Beziehungsnetz** (ST, BN): Figuren über Generationen bzw. beliebige Beziehungen als SVG oder PNG, mit Kennzeichnung unsicherer Angaben, Filtern nach Kapitel und Zeitraum und auf Wunsch als Entwurfsbild im Vor- oder Nachsatz; in der Web-App als Reiter **Beziehungen**.

## Fähigkeitsstufen

| Stufe | Was geht | Voraussetzung |
|---|---|---|
| Nur Chat | Anleitung, Bildstil und Prompts im Gespräch, Figurengespräch (Profil und Wissensstand über die Kernskripte) | nichts |
| Mit Skriptumgebung | Bildstil speichern, Prompt bauen, Varianten ablegen, wählen, prüfen | Python mit `pyyaml` |
| Mit Netz und Anbieterschlüssel | Bilder über die Medien-Warteschlange des Kerns (fal.ai, GhostWriter#701) | Schlüssel und Budget des Eigentümers; das Plugin baut keinen eigenen Anbieterzugang |

## Einschalten

```yaml
# ghostwriter.yml
plugins:
  figuren: {}
```

Bücher, die Figurenbild schon nutzen (erkennbar an `images/stil.yml` oder `characters/*/bilder.yml`), bekommen das Plugin beim Update eingeschaltet (`plugins.migrate` im Kern). Befehle: **Figurenbild** (FB), **Figurengespräch**, **Stammbaum** (ST), **Beziehungsnetz** (BN).

## Daten im Buch

Bleiben, wo sie sind, im unveränderten Format: `images/stil.yml` (Bildstil, Schema `schemas/image-style.schema.json`), `characters/<char-id>/bilder.yml` und `characters/<char-id>/bilder/` (Schema `schemas/figure-images.schema.json`). Der Bildstil bleibt im Kern; auch Illustrationen können ihn nutzen.

## Skript

```
python figurenbild.py <buch> stil [show|set '<json>'] [--serie <stil.yml>]
python figurenbild.py <buch> prompt <figur> [--art portraet|szene] [--kleidung T] [--ausdruck T] [--ort T] [--ausschnitt T] [--szene T]
python figurenbild.py <buch> variante <figur> <bilddatei> --prompt-datei <datei> [--art aenderung --eingabe bild-001]
python figurenbild.py <buch> waehlen <figur> <bild-id> --status idee|gewaehlt|referenz
python figurenbild.py <buch> liste [<figur>] | pruefen
python stammbaum.py <buch> [--view tree|network] [--format svg|png] [--out datei]
python stammbaum.py <buch> --view network --chapter ch-… --from 1944 --to 1945 --text
python stammbaum.py <buch> --view network --format png --image mat-nachwort --caption "Beziehungen"
```

## Bleibt im Kern

Figuren selbst (`characters/`, Profilbild), Zeitleiste und Wissensstand, `characters.py interview`, Illustrationen und Referenzbilder, die Analyseart `portraits`, die Ansichten (Stilkarten, Variantenvergleich, Steuerkarte des Gesprächs: ghostwriter-ui). Figuren einer Serie bearbeitet das Kernskript.
