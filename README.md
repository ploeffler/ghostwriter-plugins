# GhostWriter-Plugins

[English](README.en.md) · Deutsch

Optionale Erweiterungen für [GhostWriter](https://github.com/ploeffler/GhostWriter). Jedes Plugin liegt in einem eigenen Ordner `plugins/<name>/` und hat eigene Versionen (Tag je Plugin, z. B. `film-v0.3.0`). Bücher bekommen eingeschaltete Plugins über den täglichen Update-Lauf.

Das Format (`plugin.yml`, Hüllen je Chat-Programm) steht im Kern: [Plugins](https://github.com/ploeffler/GhostWriter/blob/main/docs/PLUGINS.md), Schema `schemas/plugin.schema.json` ([#2](https://github.com/ploeffler/ghostwriter-plugins/issues/2)). Beispiel: [`plugins/hello/`](plugins/hello/). Plugins: [`fal`](plugins/fal/) (Arbeitsregeln für Medien mit fal.ai, [#804](https://github.com/ploeffler/GhostWriter/issues/804)), [`film`](plugins/film/) (Teaser und Kurzfilm, [#3](https://github.com/ploeffler/ghostwriter-plugins/issues/3)), [`figuren`](plugins/figuren/) (Figurenbild und Figurengespräch, [#6](https://github.com/ploeffler/ghostwriter-plugins/issues/6)), [`erinnerung`](plugins/erinnerung/) (Anekdoten und Material, [#5](https://github.com/ploeffler/ghostwriter-plugins/issues/5)), [`leserunde`](plugins/leserunde/) (Testleser-Fragebogen und Auswertung, [#7](https://github.com/ploeffler/ghostwriter-plugins/issues/7)), [`guide`](plugins/guide/) (Führer-Bücher als Einheiten, [#1](https://github.com/ploeffler/ghostwriter-plugins/issues/1)), [`sammelband`](plugins/sammelband/) (Sammelbände aus Kapiteln mehrerer Bücher, [#1579](https://github.com/ploeffler/GhostWriter/issues/1579)), [`publish`](plugins/publish/) (Bibliothek an Ziele veröffentlichen, zuerst Website/PWA, [#1329](https://github.com/ploeffler/GhostWriter/issues/1329)), [`bildnachweis`](plugins/bildnachweis/) (Urheber der Bilder und Abbildungsverzeichnis, [#29](https://github.com/ploeffler/ghostwriter-plugins/issues/29)), [`index`](plugins/index/) (Verzeichnisse am Buchende mit Textverweisen, [#30](https://github.com/ploeffler/ghostwriter-plugins/issues/30)), [`autor-werk`](plugins/autor-werk/) (Über den Autor, weitere Bücher, Rezensionsbitte und Link im Nachspann, [#28](https://github.com/ploeffler/ghostwriter-plugins/issues/28)), [`hoerbuch`](plugins/hoerbuch/) (Kapitel vorlesen lassen: Lesetext, Vertonung, WAV/MP3, Metadaten, [#1007](https://github.com/ploeffler/GhostWriter/issues/1007)), [`verlag`](plugins/verlag/) (Exposé, Synopsis, Leseprobe, Anschreiben und Vita für Verlag und Agentur, [#651](https://github.com/ploeffler/GhostWriter/issues/651)), `hello` (Beispiel).

## Merge und Release

Pull Requests prüft `validate`. Ist ein PR grün, setzt der Autor das Label `merge-bereit`; der Merge-Wächter (`.github/workflows/merge-watch.yml`) übernimmt ihn dann als Merge-Commit. Er prüft dieselben Bedingungen wie im Hauptrepo: kein Entwurf, gegen `main`, `validate` am aktuellen Kopf grün, kein offener Änderungswunsch, Kopf-Commit ruht fünf Minuten; je Lauf höchstens ein Merge. Die Logik steht einmal im Hauptrepo (`scripts/merge_watch.py`, [#1593](https://github.com/ploeffler/GhostWriter/issues/1593)); dieses Repository ruft sie auf, weil ein Lauf im Hauptrepo mit dessen Token nicht hierher schreiben darf.

Die Dauerfreigabe ist versionsgebunden: Sie gilt, solange die Programmversion des Hauptrepos die Grenze in der Repository-Variable `AUTO_MERGE_BIS` nicht überschreitet (Settings → Secrets and variables → Actions → Variables). Fehlt die Variable, gilt der Rückfall im Programm; der Lauf nennt Grenze und Quelle. GW-CODEBOSS setzt sie vor jedem Start.

Release-Reihenfolge (nur nach Freigabe von Peter):

1. Die PRs sind grün und tragen `merge-bereit`; der Wächter mergt, bei Konflikt von Hand.
2. `main` ist grün: der Wächter startet `validate` nach dem Merge selbst; sonst Actions → „validate“ → „Run workflow“.
3. Tag setzen (nächster Abschnitt): erst mit `dry_run`, dann ohne.
4. Erst danach erreicht der Tag die Bücher über den täglichen Update-Lauf.

Merges, Tags und Releases macht niemand ohne ausdrückliche Freigabe; der Wächter setzt nur die Dauerfreigabe um.

## Version freigeben (Tag setzen)

Der Update-Lauf im Buch liest die Version eines Plugins über seinen Tag `<name>-v<version>` (z. B. `film-v0.1.0`). Nach dem Merge einer neuen Version den Tag setzen: Actions → „Plugin-Tag setzen“ → Plugin-Name eingeben, erst mit `dry_run` (zeigt Tag und Stand), dann ohne (die Version kommt aus `plugins/<name>/plugin.yml`; ein vorhandener Tag wird nie verschoben).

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
