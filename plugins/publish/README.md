# Veröffentlichen

[English](README.en.md) · Deutsch

Bibliotheksweites Plugin für eine GhostWriter-Bibliothek ([#1329](https://github.com/ploeffler/GhostWriter/issues/1329)): die Bibliothek an Ziele ausliefern. Jedes Ziel ist einzeln einschaltbar, hat eigene Konfiguration, eigenes Secret, eigenen Status, Probelauf und „Jetzt veröffentlichen“; ein Ziel blockiert die anderen nie.

**Stand 0.3.0.** Gebaut sind die Hülle mit den Zielen **Website/PWA** (GitHub Pages), **SFTP/FTPS/rsync** (Webspace, Q587) und **WordPress** (REST-API, Q588); die Schnittstelle für weitere Ziele steht in [`ANLEITUNG.md`](ANLEITUNG.md#neues-ziel-anlegen-q587-q588).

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

Secrets: `SITE_TOKEN` oder `SITE_DEPLOY_KEY`, Schreibrecht nur im Seiten-Repo, nur als Umgebungsvariable – nie in der Bibliothek. Für das Ziel SFTP/FTPS/rsync gelten `SFTP_KEY` (SFTP, rsync) und `SFTP_PASSWORD` (SFTP, FTPS), für das geplante Ziel WordPress `WP_APP_PASSWORD` (Q588).

**Knöpfe und Action:** Probelauf und „Jetzt veröffentlichen“ starten die Action `publish.yml` im Standard-Branch (Handstart, „Jetzt veröffentlichen“ mit Rückfrage); ohne Action oder Recht „Actions“ kopiert der Knopf den Befehl für den Chat. Die Action committet den Stand nach `plugins/publish/status.yml`.

## WordPress (Q588)

Ziel `wordpress`: veröffentlicht die freigegebenen Abschnitte per REST-API. Adresse nur HTTPS, eigener Benutzer mit
Anwendungspasswort im Secret `WP_APP_PASSWORD`. Die Gliederung Region → Buch → Kapitel → Abschnitt entsteht als
Elternseiten oder – mit `form: beitraege` – als verschachtelte Kategorien; Tiefe (`kapitel`, `abschnitt`,
`unterabschnitt`), Nummer im Titel und Ankündigungen sind einstellbar, je Buch mit Ausnahme unter `books`.

```yaml
targets:
  wordpress:
    address: https://blog.example.org
    user: redakteur
    form: seiten
    depth: kapitel
    announcements: true
```

Eigentum: nur eigener Benutzer, eigener Teilbaum und Seiten mit dem Hinweis „verwaltet von GhostWriter“; ein belegter
Slug oder eine von Hand angelegte Seite bricht mit Meldung ab. `public.content` gilt wie auf der Website (`approved`,
`draft`, `excerpt`, `listing`); `edition` und unbekannte Werte übergeht das Ziel mit Hinweis. Zurückgezogenes kommt in
den Papierkorb, nie endgültig weg. Bilder im Text werden nicht übertragen, HTML im Text gilt als Text – beides nennt
der Lauf. Ein Probelauf schreibt nichts und nennt den Papierkorb.

## Befehle

```
python scripts/plugins.py library . --json
python scripts/plugins.py library-run publish . --target website            # Probelauf
python scripts/plugins.py library-run publish . --target website --apply    # veröffentlichen
```

Der Stand je Ziel steht in `plugins/publish/status.yml` (grün, gelb, rot, grau) und auf der Karte.

## Grenzen

- Nur freigegebene Abschnitte; was nicht mehr freigegeben ist, verschwindet beim nächsten Lauf.
- Im öffentlichen Seiten-Repo liegt die gebaute Seite ohne Manuskript, ohne nicht freigegebene Inhalte und ohne Bibliotheksdaten. Auch ein fertiger Ordner (`source: folder`) gilt nur mit `site-status.json` und `publish: true`.
- Im Webspace wird nur in einem eigenen Ordner gespiegelt: gelöscht wird nur bei leerem Zielordner oder mit der Markierung `.ghostwriter-publish`; Host-Schlüssel und FTPS-Zertifikat werden immer geprüft.
- Das Plugin setzt keine Freigabe und ändert kein Manuskript.
- Keine Secret-Werte in Anzeige, Datei oder Protokoll.

Ausführlich: [`ANLEITUNG.md`](ANLEITUNG.md).
