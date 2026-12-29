# Auftrags-Queue

[English](README.en.md) · Deutsch

Buchaufträge als GitHub-Issues einreihen, als erzeugte Tabelle anzeigen und Übergaben festhalten. Das Plugin ist eine Bedienoberfläche auf der vorhandenen Hintergrund-Warteschlange (`scripts/jobs.py`), keine zweite Queue.

**Stand: Stufe 1** (ploeffler/GhostWriter#835, Q589). Ein Auftrag wird als `request-NNN.yml` eingereiht und von der Sitzung übernommen. Es läuft **kein Agent auf GitHub**; Stufe 2 und 3 sind nicht freigegeben. Ohne eingeschaltetes Plugin bleibt alles wie bisher.

## Was es kann

- **Labels** für die Queue: `gw-queue`, `gw-auftrag`, `gw:bereit`, `gw:in-arbeit`, `gw:uebergabe`, `gw:wartet-budget`.
- **Issue-Vorlage** `gw-auftrag.yml` mit Buch, Einheit, Art (Prüflauf, Analyse, Entwurf), Aufgabe, Akzeptanzkriterien, Startbedingung und Parallel.
- **Brücke Issue → Auftragsdatei** über `jobs.py enqueue --type agent`; idempotent je Issue-Nummer, Startbedingungen des Kerns werden übernommen.
- **Erzeugte Queue-Tabelle** aus den Aufträgen eines Buchs, als Body des `gw-queue`-Issues.
- **Übergabe-Kommentar** je Auftrag mit Branch, PR, Prüfungen, Verbrauch, offenen Punkten und nächstem Schritt.

## Einschalten und einrichten

```yaml
# ghostwriter.yml
plugins:
  queue:
    network: true
    queue_issue: 42
```

```
python plugins/queue/scripts/queue_tools.py einrichten . --apply
```

Danach ein offenes Issue mit `gw-queue` anlegen, seine Nummer als `queue_issue` eintragen und Aufträge über die Vorlage erstellen. `gw:bereit` setzt nur der Eigentümer oder eine freigabeberechtigte Person.

## Befehle

```
queue_tools.py einrichten <buch> [--force] [--apply]
queue_tools.py labels <buch> [--apply]
queue_tools.py einreihen <buch> --issue <datei> | --issue-number <nr>
queue_tools.py tabelle <buch> [--json] [--apply]
queue_tools.py uebergabe <buch> <auftrag> [--branch …] [--pr …] [--pruefung …] [--issue <nr> --apply]
```

Einzelheiten, Feldzuordnung und Regeln: [ANLEITUNG.md](ANLEITUNG.md).

## Grenzen

Kein Agent auf GitHub, kein Merge, keine Freigabe und keine Review-Stimme aus dem Plugin. Budget, Kosten, Startbedingungen und das Abschließen bleiben beim Kern. Netzaufrufe (`--apply`, `--issue-number`) brauchen `plugins.queue.network: true`. Kein Manuskripttext in Issues.
