# Veröffentlichen

[English](README.en.md) · Deutsch

Bibliotheksweites Plugin für eine GhostWriter-Bibliothek ([#1329](https://github.com/ploeffler/GhostWriter/issues/1329)): die Bibliothek an Ziele ausliefern. Jedes Ziel ist einzeln einschaltbar, hat eigene Konfiguration, eigenes Secret, eigenen Status, Probelauf und „Jetzt veröffentlichen“; ein Ziel blockiert die anderen nie.

**Stand 0.1.0.** Gebaut ist die Hülle mit dem Ziel **Website/PWA** (GitHub Pages). Ziele **SFTP/Webspace** (Q587) und **WordPress** (Q588) kommen als je eigene Datei unter `scripts/targets/` dazu; die Schnittstelle steht in [`ANLEITUNG.md`](ANLEITUNG.md#neues-ziel-anlegen-q587-q588).

## Einschalten

Bibliothek-Einstellungen → Reiter „Bibliothek“ → **Plugins der Bibliothek**: `publish` einschalten. Je Ziel erscheint eine Karte mit Feldern, Secret-Name, Status, **Probelauf** und **Jetzt veröffentlichen**.

```yaml
# assistant.yml, Standard-Branch der Bibliothek
plugins:
  publish:
    enabled: true
    config:
      targets:
        website:
          site_repo: owner/pages-site
          secret: SITE_TOKEN
          source: build
```

Secrets: `SITE_TOKEN` oder `SITE_DEPLOY_KEY`, Schreibrecht nur im Seiten-Repo, nur als Umgebungsvariable – nie in der Bibliothek.

## Befehle

```
python scripts/plugins.py library . --json
python scripts/plugins.py library-run publish . --target website            # Probelauf
python scripts/plugins.py library-run publish . --target website --apply    # veröffentlichen
```

Der Stand je Ziel steht in `plugins/publish/status.yml` (grün, gelb, rot, grau) und auf der Karte.

## Grenzen

- Nur freigegebene Abschnitte; was nicht mehr freigegeben ist, verschwindet beim nächsten Lauf.
- Im öffentlichen Seiten-Repo liegt nur die gebaute Seite, kein Buchtext und keine Bibliotheksdaten.
- Das Plugin setzt keine Freigabe und ändert kein Manuskript.
- Keine Secret-Werte in Anzeige, Datei oder Protokoll.

Ausführlich: [`ANLEITUNG.md`](ANLEITUNG.md).
