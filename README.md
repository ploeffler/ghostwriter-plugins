# GhostWriter-Plugins

[English](README.en.md) · Deutsch

Optionale Erweiterungen für [GhostWriter](https://github.com/ploeffler/GhostWriter). Jedes Plugin liegt in einem eigenen Ordner `plugins/<name>/` und hat eigene Versionen (Tag je Plugin, z. B. `film-v0.3.0`). Bücher bekommen eingeschaltete Plugins über den täglichen Update-Lauf.

Das Format (`plugin.yml`, Hüllen je Chat-Programm) steht im Kern: [Plugins](https://github.com/ploeffler/GhostWriter/blob/main/docs/PLUGINS.md), Schema `schemas/plugin.schema.json` ([#2](https://github.com/ploeffler/ghostwriter-plugins/issues/2)). Beispiel: [`plugins/hello/`](plugins/hello/). Plugins: [`fal`](plugins/fal/) (Arbeitsregeln für Medien mit fal.ai, [#804](https://github.com/ploeffler/GhostWriter/issues/804)), [`film`](plugins/film/) (Teaser und Kurzfilm, [#3](https://github.com/ploeffler/ghostwriter-plugins/issues/3)), [`figuren`](plugins/figuren/) (Figurenbild und Figurengespräch, [#6](https://github.com/ploeffler/ghostwriter-plugins/issues/6)), [`erinnerung`](plugins/erinnerung/) (Anekdoten und Material, [#5](https://github.com/ploeffler/ghostwriter-plugins/issues/5)), [`leserunde`](plugins/leserunde/) (Testleser-Fragebogen und Auswertung, [#7](https://github.com/ploeffler/ghostwriter-plugins/issues/7)), [`guide`](plugins/guide/) (Führer-Bücher als Einheiten, [#1](https://github.com/ploeffler/ghostwriter-plugins/issues/1)), `hello` (Beispiel).

## Version freigeben (Tag setzen)

Der Update-Lauf im Buch liest die Version eines Plugins über seinen Tag `<name>-v<version>` (z. B. `film-v0.1.0`). Nach dem Merge einer neuen Version den Tag setzen: Actions → „Plugin-Tag setzen“ → Plugin-Name eingeben (die Version kommt aus `plugins/<name>/plugin.yml`; ein vorhandener Tag wird nie verschoben).

## Prüfen

Wie im Hauptrepo: lokal nur die Tests des geänderten Plugins, die übrigen Prüfungen macht `validate` auf GitHub.

```
python scripts/run_tests.py --plugin film     # Tests eines Plugins
python scripts/run_tests.py --shared          # Tests der gemeinsamen Skripte
python scripts/run_tests.py                   # alles, parallel je Modul
git diff --name-only origin/main > /tmp/changed.txt && python scripts/select_tests.py --files /tmp/changed.txt
```

`validate` lässt im Pull Request nur die Tests der geänderten Plugins laufen. Gemeinsame Skripte, Workflows und `requirements.txt` lösen die volle Suite aus, reine Textänderungen gar keine Tests. Auf `main` laufen die Tests nicht noch einmal, wenn der Pull Request denselben Stand schon vollständig und grün geprüft hat.

Commit-Nachrichten und Doku auf Deutsch.

## Format prüfen

`python scripts/check_plugins.py` prüft alle Plugins nach dem Format des Kerns (Kern per `GHOSTWRITER_CORE` oder als Nachbarordner `../GhostWriter`); `python scripts/build_wrappers.py plugins/hello` zeigt die erzeugte Hülle. Das Format selbst steht nur im Kern.
