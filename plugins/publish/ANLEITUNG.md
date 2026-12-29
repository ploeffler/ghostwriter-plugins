# Anleitung: Veröffentlichen (`publish`)

Voraussetzung: GhostWriter mit den Zielen nach #1329 (v2.2.0) – `targets` in der `plugin.yml` und der Befehl `plugins.py library-run`.

Bibliotheksweites Plugin: liefert die Bibliothek an Ziele aus. Jedes Ziel hat eigene Konfiguration, eigenes Secret,
eigenen Status, Probelauf und „Jetzt veröffentlichen“. Ein Ziel blockiert die anderen nie.

## Wofür

- **Website/PWA** (dieses Ziel ist gebaut): die freigegebenen Abschnitte als Seite in ein öffentliches Seiten-Repo
  schieben. Dort liegt die fertige Seite ohne Manuskript, ohne nicht freigegebene Inhalte und ohne Bibliotheksdaten.
- **SFTP/FTPS/rsync** (gebaut): dieselbe freigegebene Seite auf einen eigenen Ordner im Webspace spiegeln, mit
  `--delete`, aber nur in einem Ordner, den GhostWriter als eigenen erkennt.
- **WordPress** (gebaut): die freigegebenen Abschnitte per REST-API als Seiten oder Beiträge, unten beschrieben.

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

## Ziel SFTP/FTPS/rsync

Baut wie das Ziel Website/PWA (`scripts/build_site.py`) und spiegelt den Stand mit `lftp` (SFTP, FTPS) oder `rsync`
über SSH. Felder: Server, Port (leer = 22, FTPS = 21), Benutzer, Zielordner (auch Unterordner), Verfahren, Host-Schlüssel
und Secret.

Schutz vor fremden Ordnern und Datenverlust:

- **Zielpfad:** voller Pfad ohne `~`; leer, `/`, `.` und Pfade mit `..` sind gesperrt, ebenso Anführungszeichen, `$`,
  Backtick und `\`. `~` ist gesperrt, weil rsync und ssh es unterschiedlich auflösen – beim Löschen wäre das gefährlich.
- **Server und Benutzer:** nur Buchstaben, Ziffern, `.`, `_` und `-`; ein führendes `-`, Leerzeichen, `;` oder `!`
  werden abgelehnt, damit sich keine lftp-Befehle oder ssh-Optionen einschleusen lassen.
- **Markierung:** Der Bau trägt `.ghostwriter-publish`. Gelöscht wird nur, wenn der Zielordner nachweislich leer ist
  (auch versteckte Dateien zählen, z. B. `.htaccess`) oder diese Markierung aus einem früheren Lauf trägt. Ein fremder,
  gefüllter Ordner wird nie angetastet; das Ziel meldet rot. Ein Lesefehler (fehlende Rechte, abgelehnte Anmeldung)
  gilt ebenfalls als „nicht leer“: dann wird nichts übertragen und nichts gelöscht.
- **Leerer Bau:** Ohne `index.html` im freigegebenen Bau wird nichts übertragen und nichts gelöscht.
- **Host-Schlüssel:** wird immer geprüft (`StrictHostKeyChecking=yes`), nie ungefragt angenommen. Zeile aus
  `ssh-keyscan -p <Port> <Server>` eintragen; ein Fingerabdruck allein reicht nicht. Bei einem Port ungleich 22 gilt
  der Eintrag `[Server]:Port`.
- **FTPS:** Port 21 mit erzwungenem TLS (`ftp:ssl-force true`), Port 990 mit implizitem TLS; Zertifikat und Name
  werden immer geprüft (`ssl:verify-certificate yes`, `ssl:check-hostname yes`).
- **Passwort:** `lftp` bekommt es über `--env-password` aus `LFTP_PASSWORD`, nie in der Befehlszeile. Mit Schlüssel
  meldet sich lftp mit leerem Passwort an (`-u Benutzer,`).
- **Probelauf** (`--dry-run`): listet, was übertragen und gelöscht würde, und ändert nichts.

Die Werkzeuge bringt der Lauf mit (`apt-get install -y lftp rsync openssh-client`); fehlen sie, meldet das Ziel „gelb“.

## Secrets

| Name | Wofür |
|---|---|
| `SITE_TOKEN` | fein abgestufter Token mit Schreibrecht nur im Seiten-Repo |
| `SITE_DEPLOY_KEY` | Deploy-Key mit Schreibrecht nur im Seiten-Repo (geht vor) |
| `SFTP_KEY` | privater SSH-Schlüssel (nur SFTP und rsync); wird in eine Datei mit Recht 600 geschrieben, nie als Argument |
| `SFTP_PASSWORD` | Passwort für SFTP und FTPS; geht als Umgebungsvariable an `lftp`, nie in die Befehlszeile |
| `WP_APP_PASSWORD` | Anwendungspasswort des WordPress-Benutzers für das Ziel WordPress |

Beide werden nur an das Ziel weitergegeben, das sie in `plugin.yml` anmeldet; ein gewähltes Secret schließt das andere
aus. Fehlt beides, meldet das Ziel „gelb“ im Klartext, ohne den Wert oder einen Teil davon zu nennen.

## Ziel WordPress (Q588)

Voraussetzungen: WordPress ab 5.6 mit HTTPS, ein eigener Benutzer mit Rolle **Redakteur** und ein
**Anwendungspasswort** als Secret `WP_APP_PASSWORD` (WordPress → Benutzer → Profil → Anwendungspasswörter). Manche
Sicherheits-Plugins schalten Anwendungspasswörter ab; dann meldet der Lauf „gelb“ mit Klartext, ohne den Wert zu nennen.

```yaml
plugins:
  publish:
    enabled: true
    config:
      targets:
        wordpress:
          address: https://blog.example.org   # nur HTTPS, ohne /wp-json
          user: redakteur
          region: mittelmeer                  # Slug der obersten Seite; leer = Kurztitel der Bibliothek
          form: seiten                        # seiten (Vorgabe) oder beitraege
          depth: kapitel                      # kapitel (Vorgabe), abschnitt, unterabschnitt
          numbers: buch                       # buch = wie typesetting.number_headings; ja oder nein
          announcements: true                 # kurze Beiträge für Neues
          books:                              # Ausnahme je Buch-Slug
            nordsee:
              form: beitraege
              depth: abschnitt
```

Was ein Lauf tut:

1. **Quelle:** nur abgeschlossene Abschnitte, Bücher mit `public.show: true`. Was nicht freigegeben ist, fehlt.
   `public.content` gilt wie auf der Website: `approved` und `draft` = nur abgeschlossene Abschnitte, `excerpt` = nur
   das erste Kapitel mit Text, `listing` = nur Buchseite ohne Text. `edition` (Stand der letzten Auflage) und
   unbekannte Werte übergeht das Ziel mit Hinweis; der volle Text eines Buchs ohne Freigabe geht nie ins Netz.
2. **Gliederung:** Region → Buch → Kapitel → Abschnitt → Unterabschnitt. Bei `form: seiten` entstehen Seiten mit
   Elternseite, Abschnitte im Kapitel als Überschriften mit Ankern (`#1-1-titel`). Bei `form: beitraege` entstehen
   verschachtelte Kategorien (Region → Buch → Kapitel …); die Beiträge tragen die von WordPress zurückgegebene
   Kennung ihrer Kategorie, nicht den Namen. Abschnitte und Unterabschnitte brauchen `structure.subsections` im Buch.
3. **Form und Tiefe** gelten je Bibliothek; `books` erlaubt die Ausnahme je Buch. Die Nummer im Titel folgt ohne
   eigene Angabe `typesetting.number_headings` des Buchs.
4. **Ankündigungen** sind kurze Beiträge: beim ersten Lauf eines Buchs einer, danach je neuem oder erweitertem Kapitel
   (höchstens einer je Kapitel und Tag). Bei `form: beitraege` entfallen sie, weil die Beiträge selbst die Ankündigung
   sind. `announcements: false` schaltet sie ab.
5. **Eigentum (Regel aus #925):** Der Lauf ändert nur Seiten und Beiträge des eigenen Benutzers im eigenen Teilbaum,
   und nur solche mit dem Hinweis „verwaltet von GhostWriter“ im Inhalt. Fehlt der Hinweis (von Hand angelegt), bricht
   er mit einer Meldung ab – auch für die Regionsseite und im Probelauf. Ist der Regions-Slug belegt oder gehört eine
   Seite einem anderen Benutzer, bricht er ebenso ab; WordPress hängt bei belegten Slugs still „-2“ an, auch das ist
   ein Abbruch. Von Hand angelegte Seiten und Beiträge ohne Hinweis bleiben unberührt.
6. **Zurückgezogenes** kommt in den Papierkorb (nie endgültig gelöscht) – auch dann, wenn das letzte Buch die
   Freigabe verliert oder aus der Auswahl fällt. Kategorien bleiben stehen; beim Wechsel von Form oder Tiefe ändern sich
   die Adressen, alte Seiten und Beiträge wandern in den Papierkorb.
7. **Probelauf** liest und vergleicht nur; er schreibt nichts und nennt die Zahl der Inhalte, die in den Papierkorb
   kämen.

Grenzen des Ziels:

- **Bilder im Text** werden nicht in die Mediathek übertragen; der Lauf nennt die Zahl. Das Cover und Downloads bleiben
  ebenfalls außen vor.
- **HTML im Text** wird als Text übernommen. Tabellen, Listen, Zitate, Links, fett und kursiv werden übertragen.
- Die Zuordnung liegt **nicht** in einer Datei unter `plugins/publish/`: Seiten und Kategorien werden bei jedem Lauf
  über Slug und Elternseite bzw. Elternkategorie gefunden; `publish.yml` im Kern committet nur `status.yml`.
- **Adressen** folgen dem Titel: ein geänderter Kapitel- oder Abschnittstitel ergibt einen neuen Slug, die alte Seite
  kommt in den Papierkorb. Ein Wechsel von `form` oder `depth` ändert die Adressen ebenso.
- Eine geänderte **Region** beginnt einen neuen Baum; der alte Regionsbaum bleibt stehen und wird von Hand aufgeräumt
  (der Lauf kennt die frühere Region nicht mehr).
- **Weiterleitungen** verfolgt der Lauf nicht (der Authorization-Kopf darf nicht an ein anderes Ziel gehen): er meldet
  das Ziel und bittet, die endgültige Adresse einzutragen. Mehr als 5.000 Einträge je Abfrage brechen mit Meldung ab,
  statt still abzuschneiden.
- Region, Startseite und Menü der WordPress-Installation werden von Hand gepflegt; der Lauf schreibt dort nichts.

## Neues Ziel anlegen (Q587, Q588)

1. `targets/_vorlage.py` nach `targets/<name>.py` kopieren und `run(ctx)` ausfüllen; Aufbau und Schutzregeln zeigen
   `targets/website.py` und `targets/sftp.py`.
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
