# Anleitung: Veröffentlichen (`publish`)

Voraussetzung: GhostWriter mit den Zielen nach #1329 (v2.2.0) – `targets` in der `plugin.yml` und der Befehl `plugins.py library-run`.

Bibliotheksweites Plugin: liefert die Bibliothek an Ziele aus. Jedes Ziel hat eigene Konfiguration, eigenes Secret,
eigenen Status, Probelauf und „Jetzt veröffentlichen“. Ein Ziel blockiert die anderen nie.

## Wofür

- **Website/PWA** (dieses Ziel ist gebaut): die freigegebenen Abschnitte als Seite in ein öffentliches Seiten-Repo
  schieben. Dort liegt die fertige Seite ohne Manuskript, ohne nicht freigegebene Inhalte und ohne Bibliotheksdaten.
- **SFTP/Webspace** und **WordPress** folgen als eigene Zieldateien (Q587, Q588), ohne dieses Ziel zu ändern.

Grundsätze:

- Nur freigegebene Inhalte. Was nicht mehr freigegeben ist, verschwindet beim nächsten Lauf.
- Secrets nur dem Namen nach in der Bibliothek; die Werte stehen in der Umgebung (Sandbox oder Actions).
  Ein Secret-Wert gehört nie in eine Datei, eine Anzeige oder ein Protokoll.
- Ein Lauf schreibt nur `plugins/publish/status.yml`; Manuskript, Freigaben und Profil bleiben unberührt.

## Einstellungen

In den Bibliothek-Einstellungen, Reiter „Bibliothek“, Karte **Plugins der Bibliothek**: `publish` einschalten. Je Ziel
erscheint darunter eine Karte mit Feldern, Secret-Name, Status, **Probelauf** und **Jetzt veröffentlichen**. Beide Knöpfe
starten die Action `publish.yml` (Handstart) auf dem Standard-Branch; „Jetzt veröffentlichen“ fragt vorher nach. Fehlt
die Action oder das Recht „Actions“, kopiert der Knopf den Befehl für den Chat (Rückfall).

Die Einträge stehen in `assistant.yml` auf dem Standard-Branch der Bibliothek:

```yaml
plugins:
  publish:
    enabled: true
    config:
      targets:
        website:
          site_repo: owner/pages-site     # leer = public.site_repo aus ghostwriter.yml
          secret: SITE_TOKEN              # oder SITE_DEPLOY_KEY; leer = beides prüfen
          source: build                   # build = hier bauen; folder = fertigen, freigegebenen Ordner veröffentlichen
```

Die Website selbst braucht in `ghostwriter.yml` der Bibliothek `public.site: true` und die Bücher `public.show: true`;
das ist Kernverhalten und bleibt dort (`docs/DATA-MODEL.md`).

## Befehle

```
python scripts/plugins.py library . --json
    Ziele, Konfiguration und letzter Stand je Ziel.

python scripts/plugins.py library-run publish . --target website
    Probelauf: baut die Seite und prüft Schlüssel und Seiten-Repo, ohne etwas zu schieben.

python scripts/plugins.py library-run publish . --target website --apply
    Jetzt veröffentlichen: baut und schiebt den Stand nach gh-pages des Seiten-Repos.

python scripts/plugins.py library-run publish .
    Probelauf für alle eingeschalteten Ziele nacheinander; `--apply` veröffentlicht alle.
```

Ohne `--target` laufen alle eingeschalteten Ziele; ein rotes Ziel hält die übrigen nicht auf. Der Stand steht danach in
`plugins/publish/status.yml` und auf den Karten. `--json` gibt dieselben Angaben maschinenlesbar aus.

## Lauf in GitHub Actions (`publish.yml`)

Echte Läufe brauchen die Secrets des Repositorys; die Sandbox oder der Chat hat sie nicht. Deshalb gibt es den Workflow
`publish.yml` (nur Handstart):

| Eingabe | Bedeutung |
|---|---|
| `target` | Ziel, leer = alle eingeschalteten Ziele |
| `apply` | `true` = wirklich veröffentlichen, `false` = Probelauf (Vorgabe) |

Der Lauf prüft die Ziele, führt `scripts/plugins.py library-run` aus, gibt die Secrets nur dem Ausführungsschritt
(`SITE_DEPLOY_KEY`, `SITE_TOKEN`, später `SFTP_PASSWORD`, `SFTP_KEY`, `WP_APP_PASSWORD`) und committet den neuen Stand
nach `plugins/publish/status.yml`, damit die Karte den letzten Lauf zeigt. Rechte: nur Inhalt schreiben. Im
Programm-Repository läuft er nicht.

## Was ein Lauf tut (Ziel Website/PWA)

1. **Bau:** `scripts/build_site.py` baut die Seite aus den freigegebenen Abschnitten. Der Bau bricht ab, wenn ein Pfad
   oder ein Schlüsselmuster in der Ausgabe steht.
2. **Prüfung:** Ist `public.site` aus oder ist bei Quelle `folder` der Ordner nicht über `site-status.json` mit
   `publish: true` freigegeben, meldet das Ziel „gelb“ mit dem Grund; es wird nichts geschoben.
3. **Übertragung:** `scripts/site_publish.py` prüft Schlüssel und Seiten-Repo und schiebt den ganzen Stand nach
   `gh-pages`. Ein Probelauf prüft nur, ein „Jetzt veröffentlichen“ schiebt.
4. **Status:** Zustand, Meldung und Zeitpunkt stehen je Ziel in `plugins/publish/status.yml`.

Zustände auf der Karte: **grün** = letzter Lauf in Ordnung, **gelb** = eingerichtet, Voraussetzung fehlt (z. B. Secret
oder `public.site`), **rot** = Fehler, **grau** = nicht eingeschaltet oder noch kein Lauf.

## Secrets

| Name | Wofür |
|---|---|
| `SITE_TOKEN` | fein abgestufter Token mit Schreibrecht nur im Seiten-Repo |
| `SITE_DEPLOY_KEY` | Deploy-Key mit Schreibrecht nur im Seiten-Repo (geht vor) |
| `SFTP_PASSWORD`, `SFTP_KEY` | für das Ziel SFTP/Webspace vorgesehen (Q587), noch nicht verwendet |
| `WP_APP_PASSWORD` | für das Ziel WordPress vorgesehen (Q588), noch nicht verwendet |

Beide werden nur an das Ziel weitergegeben, das sie in `plugin.yml` anmeldet; ein gewähltes Secret schließt das andere
aus. Fehlt beides, meldet das Ziel „gelb“ im Klartext, ohne den Wert oder einen Teil davon zu nennen.

## Neues Ziel anlegen (Q587, Q588)

1. `targets/_vorlage.py` nach `targets/<name>.py` kopieren und `run(ctx)` ausfüllen.
2. In `plugin.yml` unter `targets:` einen Eintrag mit `title`, `script`, `secrets` und `fields` ergänzen.
3. Neue Secret-Namen in `plugin.yml` → `secrets` aufnehmen und hier in der Tabelle nennen.
4. Tests unter `tests/` ergänzen: Probelauf ohne Netz, nur freigegebene Inhalte, keine Secret-Werte in der Ausgabe.

Der Kern liest `targets` aus `plugin.yml` und braucht für ein neues Ziel keine Änderung.

## Grenzen

- Im öffentlichen Seiten-Repo steht die gebaute Seite: kein Manuskript, keine nicht freigegebenen Inhalte und keine
  Bibliotheksdaten.
- Keine Freigabe durch das Plugin: es veröffentlicht, was der Kern als freigegeben ansieht.
- Kein Löschen einzelner Bücher von Hand: der nächste Lauf ersetzt den Stand vollständig.
- Keine Zugangsdaten im Repository, in der Anzeige oder im Protokoll.
