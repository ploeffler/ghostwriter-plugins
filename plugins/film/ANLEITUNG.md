## Wofür

Aus einem Buch einen Teaser oder Kurzfilm machen: Storyboard → einzelne Einstellungen festlegen → Figuren, Posen, Bühnen und Requisiten vorproduzieren → Clips erzeugen oder einbinden → prüfen → schneiden → im Buch-Repository ablegen. „Buchteaser“ (BT) ist derselbe Ablauf mit den Vorgaben für einen kurzen Teaser (etwa 12 bis 60 Sekunden, ein wiederkehrendes Motiv, Spoilergrenze, Coverfassung als Schluss).

Die Skripte liegen im Buch unter `.ghostwriter/plugins/film/scripts/` (`film_tools.py`, `film_qa.py`), die Vorlagen unter `.ghostwriter/plugins/film/templates/`, die Daten unter `plugins/film/<film-id>/`. Ohne Skriptumgebung (nur Chat) die Schritte von Hand führen und die Ergebnisse in die Dateien schreiben.

## Regeln, die immer gelten

- **Kein ganzes Buch im Chat.** Aus dem Buch nur die gewählten Abschnitte lesen; Figuren und Buchdetails nur aus belegtem Material. In `film.yml` stehen Verweise auf Abschnitte, kein Manuskripttext.
- **Alle Figuren eindeutig erwachsen**, in jeder Szene (`characters[].adult: true`). Keine echten Fotos an externe Dienste ohne Einverständnis (`material.external_allowed`).
- **Kein bezahlter Aufruf ohne ausdrückliche Bestätigung im Chat.** Die Obergrenze ist kein Auftrag; jeder Aufruf und jede Korrektur wird einzeln bestätigt. Kein automatisches Wiederholen nach Ablehnung (`content_policy_violation`), Sicherheitsprüfungen des Anbieters nie umgehen, unbekannte Filterursachen nicht erfinden.
- **Entwurf ist keine Freigabe.** Speicherung, Auswahl, Produktionsauftrag, Übernahme in den Buchbranch und Veröffentlichung sind getrennte Handlungen, jede nur mit ausdrücklicher Bestätigung. Filmänderungen verändern nie das Manuskript oder parallel bearbeitete Bilder.
- **Stände getrennt führen und nie vorwegnehmen:** Bilder, Clips, Schnitt, Ton, Export, Speicherung, Übernahme, Veröffentlichung (`stand` in `film.yml`). Nicht erzeugte Teile nie als fertig melden: Gibt es erst Storyboard, Cover und Buchmodell, aber keine Clips, ist kein Video fertig. `python scripts/film_tools.py status <buch> <film>` sagt es ehrlich.
- **Beobachtung, Hypothese und Ungeprüftes trennen.** Ein erfolgreicher Clip beweist keine Konsistenz für alle Posen, Motive oder Handlungen.
- **Fehlende Werkzeuge nennen, nicht überspielen** (etwa fehlender Satz für einen Druckumschlag, fehlendes ffmpeg). Browserbedienung ist nicht nötig; lokale Dateien und die GitHub-Schnittstelle genügen.

## Ablauf bei „Film“ oder „Buchteaser“

### 1. Auftrag klären

Ziel, Laufzeit, Format, Spoilergrenze, Quellabschnitte, Musik (Nutzbarkeit klären) und Budget erfragen. Vorhandene Figurenbilder, Cover und frühere Pakete unter `marketing/film/` bzw. `marketing/teaser/` zuerst lesen. Einen Film anlegen:

```
python scripts/film_tools.py init <buch> <film-id>
```

### 2. Storyboard

Eine kurze Einstellungsfolge planen, bei Teasern mit einem wiederkehrenden Motiv. Je Einstellung in `film.yml`:

- Handlung als **genau eine Hauptaktion** (`action`), Schnittlänge (`duration`), Kamera und Bildausschnitt, Ort, Requisiten, Figuren und Posen.
- **Pflichtfelder `stays` (bleibt unverändert) und `moves` (bewegt sich).** Ein Prompt, der ausdrücklich nennt, was gleich bleibt (Haltung, Gegenstand, Position, „kein Aufstehen“), liefert deutlich verlässlicher. Bei jeder Vereinfachung des Prompts Haltung, Blickachsen und Gegenstände nicht verlieren.
- **Anfangsbild** (`start_image`), wenn möglich auch Schlussbild (`end_image`). Anschlussclips dürfen vom tatsächlichen Schlussbild des Vorgängers ausgehen.
- **Ereigniszeit** (`event_at`) im verwendeten Clipteil: ungefähr 5 s native Ausgabe können für einen 1,8-s-Ausschnitt zu spät handeln.

Danach `python scripts/film_tools.py check <buch> <film>`; Fehler beheben, bevor etwas bezahlt wird. Den Entwurf dem Autor zur Bestätigung zeigen; die Zeitaufteilung bleibt ein Schnittvorschlag.

### 3. Bildbedarf und Vorproduktion

- Bildbedarf aus dem Storyboard ableiten; vorhandene Profil- und Szenenbilder wiederverwenden. Fehlende **ganze Posen** und Requisiten vorproduzieren, Einzelteile (Köpfe, Arme) nur auf ausdrücklichen Auftrag. Ganze Körper müssen zusammenhängend bewegt werden, Figuren einander ansehen.
- **Eigene Vorlagen** für Figuren, Nahaufnahmen und leere Bühnen/Requisiten (`templates/prompt-vorlagen.md`), keine widersprüchlichen Ganzkörper-Standardzusätze.
- **Referenzrollen ausdrücklich festhalten und im Prompt trennen** („Vorderseite, exakt erhalten“ gegenüber „nur Kamerawinkel und Bindungsform, nichts sonst übernehmen“). Ein Luftbild oder Foto als Geometriereferenz ist keine Vorlage zum Nachbilden und garantiert keine örtliche Genauigkeit; Autorenkorrekturen zu Ort, Wetter und Kleidung als räumliche Vorgaben in den nächsten Prompt übernehmen, offene Annäherungen kennzeichnen.
- **Prompts sofort im Wortlaut sichern:** den tatsächlich gesendeten Text samt Werkzeug, Modell, Seed und Parametern zum Zeitpunkt des Sendens speichern, nicht später „rekonstruieren“. Rekonstruiertes bleibt gekennzeichnet. Varianten nummerieren, vorhandene Dateien nie überschreiben, Originale unverändert behalten.
- **Auswahl je Posten getrennt von der Bildfreigabe** dokumentieren (welche Variante, warum).
- **Dateivollständigkeit, Eignung der Referenz und Produktionsreife getrennt prüfen.** Eine vorhandene fertige Requisite ist kein passender Anfangszustand für deren Entstehung.
- **Transparente Einblendungen** (freigestelltes Buchmodell): echte Alpha-Transparenz verlangen (Werkzeugoption setzen, im Prompt keinen weißen Hintergrund, kein Schachbrett, keine Bodenfläche), Format und Alphawerte prüfen (RGBA, Alphaextrema 0–255), Ränder, Beschriftung, Apostroph, Fragezeichen und Umlaute zusätzlich ansehen. „Exakt erhalten“ ist eine Anweisung an den Generator, keine pixelgenaue Zusage. Bei einem fertigen Umschlagbild `cover.image_mode: finished` setzen, wenn die Beschriftung im Bild steckt.

### 4. Vorprüfung als Gate (vor dem ersten bezahlten Aufruf)

Die Checkliste ist zu **bestätigen**, nicht nur zu lesen: Auftrag und Kommentare gelesen, Analyse und Lernprotokoll der vorigen Einstellung gelesen und angewendet, Kriterien vorab festgehalten, Anschluss geprüft, Budget vom Benutzer bestätigt, Wiederaufnahme-Anleitung aktuell. Jeden Punkt mit dem Benutzer durchgehen und erst dann bestätigen:

```
python scripts/film_tools.py preflight <buch> <film>                       # Stand zeigen
python scripts/film_tools.py preflight <buch> <film> --confirm budget_bestaetigt
```

Der Lernablauf je Video: vor jeder Bearbeitung die Vorgängeranalyse lesen und anwenden; danach Ergebnis, Abweichungen und Belege festhalten (`templates/lernprotokoll.md`) und an die nächste Einstellung weitergeben. Keine zusätzliche Erzeugungs- oder Budgetfreigabe durch den Lernauftrag; bei Stapelproduktion nicht behaupten, laufende Aufträge hätten von späteren Befunden profitiert.

### 5. Anschlussvergleich

Anfangsbild der nächsten Einstellung gegen das **tatsächliche Schlussbild** der vorigen nebeneinander ansehen: Haltung, Kleidungsdetails (etwa Schuhfarbe), Armposition, Abstand.

```
python scripts/film_qa.py frame <clip.mp4> <schluss.png> --last
python scripts/film_qa.py compare <schluss.png> <anfang.png> <vergleich.png>
python scripts/film_tools.py connection <buch> <film> s01 s02 --decision angeglichen --note "Schuhfarbe angeglichen"
```

Festhalten, ob der Anschluss angeglichen oder ein harter Schnitt bewusst akzeptiert wird. Die Messung ersetzt die Sichtung nicht.

### 6. Clips erzeugen oder einbinden

- **Vorhandene Clips zuerst zuordnen.** Für fehlende Einstellungen je einen kopierfertigen Prompt liefern; mit manuell erzeugten Clips funktioniert alles Weitere genauso.
- **Vor einer Serie einen repräsentativen Clip prüfen** (passende Bewegung, nicht irgendeine Geste). Eine freie KI-Animation aus einem einzigen Anfangsbild garantiert keine mehreren ausgewählten Bildstufen.
- **Über die Medien-Warteschlange des Kerns (nur mit Netz, Schlüssel und Budget des Eigentümers).** Das Plugin baut keinen eigenen Anbieterzugang. Vor jedem Aufruf:

  ```
  python scripts/film_tools.py gate <buch> <film> <einstellung> --confirmed
  ```

  `--confirmed` nur setzen, wenn der Benutzer **diesen** Aufruf (Preis, Aufrufzahl) im Chat bestätigt hat. Ergebnis: `OK` (Rückgabewert 0) – senden; `NACHFRAGEN` (3) – Reserve negativ oder Fehler/Ablehnung, erst fragen; `STOPP` (2) – nicht senden (Bestätigung, Vorprüfung oder Storyboard fehlt, Budget oder Konto knapp, Einstellung schon eingereiht). Bei OK einreihen und sofort vermerken:

  ```
  python scripts/jobs.py <buch> enqueue --type media --field model=<Modell> --field prompt="…" --field input=<anfangsbild> --field seed=<N> --field confirm=true
  python scripts/film_tools.py enqueued <buch> <film> <einstellung> --job jobs/request-NNN.yml
  ```

  Modell, Parameter und Preis nur aus der Preisseite des Anbieters bzw. `providers.yml`, nie aus dem Gedächtnis. Nach dem Lauf Kosten festhalten (auch abgelehnte): `film_tools.py record … --usd 0.10 --outcome ok|rejected|failed`.
- **Wiederaufnahme nach Abbruch, ohne erneutes bezahltes Senden.** `anfragen.yml` merkt sich je Einstellung den Auftrag. Steht eine Einstellung dort als `queued` oder `submitted`, **nie neu einreihen**: abholen (der Kern hat die `request_id` gesichert und holt nur ab). Abgelehnt oder fehlgeschlagen heißt: kein automatischer neuer Versuch; ein erneutes Einreihen geht nur mit neuer ausdrücklicher Bestätigung (`enqueued … --retry`). Zustand nach dem Lauf nachtragen (`film_tools.py state <buch> <film> s01 done`).
- Ergebnisse, Bericht, tatsächlichen Prompt und Messung **sofort im Branch sichern**; Job-IDs und Kontobelege privat halten (nicht ins Produktionspaket).

### 7. Budget und Restguthaben

Rest = Obergrenze − verbraucht; Reserve = Rest − Preis × offene Einstellungen. Abgelehnte Aufrufe zählen mit. Nach **jedem** Aufruf neu rechnen und vor dem Unterschreiten warnen: negative Reserve heißt, vor dem nächsten bezahlten Aufruf nachzufragen. Das Kontoguthaben beim Anbieter ist nicht dasselbe wie das vereinbarte Budget; liegt das Konto darunter, gilt das niedrigere („unbekannt“, wenn nicht abrufbar). Chat-Abonnements decken die Anbietergebühren nicht.

```
python scripts/film_tools.py budget <buch> <film>
```

Die ausgegebene Zeile gehört in **jede Übergabe** (Pflichtzeile). Fehlt sie, vor dem nächsten bezahlten Aufruf nachfragen.

### 8. Prüfen nach der Erzeugung

- **Ruckel-Prüfung:** `python scripts/film_qa.py jitter <bilder-ordner|video> [--region kopf=0.3,0,0.7,0.3]`. Bildunterschied und senkrechte Verschiebung (Phasenkorrelation, Teilpixel) je Region; meldet Zittern und einen Stoß am Ende. Köpfe, Körper und Hintergrund getrennt prüfen (Regionen angeben). Näherung, ersetzt die Sichtung nicht.
- **Optionaler Zeitraster-Schritt, kostenlos:** jedes dritte Bild halten (etwa 10 Zeichnungen pro Sekunde) und auf die Schnittlänge kürzen; macht Zittern zu gewolltem Ruckeln und schneidet einen Endstoß weg. Als Auswahl anbieten, nicht erzwingen. Native Auflösung, Schnittformat und Zeitraster getrennt ausweisen.
- **Fehler gegen vorher festgelegte Kriterien prüfen**, nicht nur nach Gesamteindruck. Gestaltungsvorgaben und tatsächlich ausgeführte Kompositionswerte protokollieren.
- Das fertige Video vollständig mit Ton sichten; fehlt die Wiedergabemöglichkeit, technische Prüfungen und tatsächlich gesichtete Stellen benennen.

### 9. Schneiden

Clips sichten, Varianten nach Handlung, Bildanschlüssen und Ton auswählen; Format und Audiopegel abgleichen; bewusste Stilwechsel dürfen bleiben, wenn Motiv oder Schnitt den Übergang verständlich machen. Musik nur mit geklärter Nutzbarkeit; bestehende Musik an tatsächlichen Einsatzpunkten und Takten schneiden (`music.bpm`, `music.offset`); ein Instrumentalfilm braucht keine Lippenbewegungen.

```
python scripts/film_tools.py cutplan <buch> <film>      # schreibt schnittplan.json
```

Der Schnittplan nennt Start, Dauer und Ende je Einstellung, die Gesamtlänge und die Abweichung vom Takt.

**Schlussgestaltung am Standbild prüfen (Teaser):** einen repräsentativen Frame der laufenden Schlussszene zunächst ohne Einblendung bereitstellen, Coverfassung und Schrift als Vorschau darauf setzen; Gesicht, Hände und wichtige Requisiten freihalten; ein Hardcover-Mockup bei Bedarf freistellen und mit ausreichender Lesedauer platzieren. Position, Größe und Lesedauer erst an einem echten Videostandbild beurteilen, danach den finalen Export erzeugen. Titel, Lesedauer, Übergänge, Abblende und Laufzeit kontrollieren.

### 10. Ablegen (nur auf Auftrag)

Im Buch-Repository nach dessen Branch- und Freigaberegeln arbeiten. Das **Produktionspaket** unter `marketing/film/<film-id>/` (Teaser bisher `marketing/teaser/`, ein bestehender Projektpfad geht vor) enthält gemeinsam: finalen Export, Einzelclips, Referenzmaterial mit Rollen, Storyboard, Prompts im Wortlaut, Schnittplan und eine Übersicht mit Clip-Reihenfolge, verwendeten Varianten und rekonstruierten Prompts. Originale behalten. Repo-Speicherung, Übernahme in den Buchbranch und Veröffentlichung getrennt behandeln, jede mit ausdrücklicher Bestätigung.

### 11. Übergabe

Bei jeder Unterbrechung `templates/uebergabe.md` im Film-Ordner aktualisieren: eine einzige aktuelle Quelle (Lesereihenfolge, Zugang, Restguthaben-Zeile, Tabelle aller Einstellungen, Ablauf, Stände, offene Entscheidungen). Einzel-Issues veralten, sobald weitergearbeitet wird; alte Zustände stehen nur als Verlauf.

## Nichts tun

- Nichts bezahlen oder senden, solange `gate` nicht `OK` sagt.
- Keine Freigaben setzen, kein Manuskript ändern, nichts veröffentlichen.
- Keine Texte anderer Autoren oder aus anderen Büchern der Bibliothek übernehmen; Beispielpakete aus anderen Büchern bleiben privat.

## Export für claude-make-an-anime (#523)

Ziel: aus einem gewählten Buchabschnitt ein **Produktionspaket** für animierte Trailer und Verfilmungen bauen, das das Zielsystem [claude-make-an-anime](https://github.com/makevoid/claude-make-an-anime) (MIT, Version 0.6.0, geprüft am 02.01.2027, Commit `f2a4801`) mit seinem eigenen Weg aufnimmt: `init --story story.md --references references`, danach `config/` und `prompts/` hineinkopieren. Das Zielsystem bleibt eigenständig; der Adapter liefert Dateien, keinen Code.

Der Export ist **Stufe 1**: Paket, Herkunftsmanifest und Plan. Er startet **keine** Produktion – kein Anbieteraufruf, kein Pilot, kein Upload, keine Änderung am Manuskript.

### Auswahl und Aufruf

Zuerst die Auswahl zeigen (Kapitel, Abschnitte mit IDs und Nummern, Figuren, Schauplätze, Referenzen, Film):

```
python scripts/anime_export.py <buch> list --film <film-id>
```

Dann exportieren. Buch, Kapitel oder Abschnitte, Ziel und Laufzeit gehören zum Auftrag; Sprache, Format und Wiederholungsgrenze sind Angaben des Autors:

```
python scripts/anime_export.py <buch> export --film <film-id> \
  --abschnitte sec-01-01-nebel,sec-01-02-licht   # oder --kapitel ch-01-ankunft \
  --ziel trailer --laufzeit 30 --sprache de --format 16:9 \
  --referenzen ref-img-mira-34 \
  --wiederholungen 1
```

- `--referenzen` ist die **ausdrückliche Auswahl** der Referenzbilder; ohne Angabe kommen keine ins Paket (`status`, Lizenz und Einverständnis stehen dann als offene Punkte im Paket).
- `--wiederholungen` ist die Wiederholungsgrenze je Posten; fehlt sie, steht sie offen im Plan.
- `--ausgabe` überschreibt den Zielordner (Vorgabe `exports/film/anime-<film-id>/` im Buch).
- `--force` überschreibt ein vorhandenes Paket und entfernt dabei die eigenen Altdateien, die der neue Lauf nicht mehr erzeugt (etwa ein Referenzbild, das nicht mehr gewählt ist). Gelöscht wird nur, was im alten `herkunft.yml` steht, im Ausgabeordner liegt und seit dem Export unverändert ist. Von Hand geänderte und fremde Dateien bleiben liegen; der Lauf meldet sie als Hinweis.
- Rückgabewerte: `0` alles belegt, `3` Paket geschrieben mit offenen Angaben, `2` nichts geschrieben (Fehler).

### Was im Paket steht

| Datei | Inhalt |
|---|---|
| `story.md` | Manuskriptauszug der gewählten Abschnitte, in Buchreihenfolge (nur der Text unter „## Manuskript“) |
| `config/style.md` | Stilbibel aus `images/stil.yml` als ein Absatz (wird zu `{{STYLE}}`) |
| `config/cast.yml` | Besetzung: Cast-ID, Name, Identitätslauf, `photos` der gewählten Referenzen |
| `config/generations.rb` | Läufe: Figuren- und Ortsblätter, dazu die Szene mit `scene(<Frames>)` aus dem Storyboard |
| `prompts/<cast>-ref-v1/01_ref_base.txt` | Figurenblatt aus dem Profil (Alter, Aussehen, Merkmale) |
| `prompts/<ort>-loc-v1/01_ref_base.txt` | Ortsblatt aus `story/places.yml` |
| `prompts/<film>-s01/02_keyframes.yml` | je Einstellung: `base`, `refs` (Figuren- und Ortsblätter), offener Prompt |
| `prompts/<film>-s01/03_dialogue.yml` | Dialogzeilen aus dem Storyboard (`dialogue`) mit `at`, Sprecher, `vo` |
| `prompts/<film>-s01/04_shots.yml` | Einstellungen aus dem Storyboard: `frames` (Dauer × fps), `seconds`, `retime`, `camera`, Farbeinschübe |
| `docs/BRIEF.md` | Ziel, Laufzeit, Sprache, Format, Auswahl, Freigabegrenze |
| `docs/PLAN.md` | Plan nach der Vorlage des Zielsystems: Besetzung, Schauplätze, Einstellungen, geschätzte Aufrufe, Budget, Wiederholungsgrenze |
| `docs/FEHLT.md` | jede fehlende Angabe mit Ort, Wirkung und wer sie füllt |
| `herkunft.yml` | Buch und Repository (nur `owner/repo`, ohne Benutzer, Passwort, Token und Query), Branch, Commit, stabile IDs, Prüfsummen aller beteiligten Dateien, Zielsystem-Stand, Aufrufzählung, Prüfsummen der Paketdateien |
| `references/<cast>/<ref-img-…>` | Kopie der ausdrücklich gewählten Referenzbilder, je beteiligter Besetzungsfigur eine; ohne Personenbezug `references/<ref-img-…>` |
| `README.md` | wie das Paket ins Zielsystem kommt, und seine Grenzen |

Der Adapter erfindet nichts: Keyframe- und Einstellungs-Prompts, Stimmen und Musik sind Gestaltung und stehen im Paket als **sichtbar offenes Pflichtfeld** („OFFEN: …“). Figurenfakten kommen ausschließlich aus `characters/<id>.md`; fehlt ein Feld, steht die Lücke im Blatt und in `docs/FEHLT.md`. Fehlt zu einer Figur des Storyboards das Profil, wird sie gemeldet statt ergänzt.

### Geschätzte Aufrufe statt Preise

Der Plan zählt Aufrufe und Sekunden aus dem Storyboard: Figuren- und Ortsblätter, Bildbearbeitungen mit Referenz, Keyframes, Schlussbilder, Videoaufnahmen samt Sekunden, Dialogzeilen, Prüfzeilen, Score. Preise nennt nur die Preisseite des Anbieters; ohne Beleg steht „Preis unbekannt“ im Plan. Budget und Wiederholungsgrenze kommen aus `budget.yml` (`limit_usd`, `price_usd`, `reserve_calls`) und dem Auftrag.

### Veraltete Pakete erkennen

```
python scripts/anime_export.py <buch> verify exports/film/anime-<film-id>
```

Der Prüflauf vergleicht die Prüfsummen aus `herkunft.yml` mit dem Buchstand und dem Paket: geänderte Abschnitte, Figuren, Referenzen, Stil, Storyboard und Budget, dazu von Hand geänderte oder fehlende Paketdateien. Er nennt außerdem, ob das Buch seit dem Export weiter ist (anderer Commit). Rückgabe `0` aktuell, `1` veraltet, `2` nicht prüfbar. Nach einer Änderung am Buch neu exportieren; die alten Pakete nicht überschreiben, sondern mit `--ausgabe` daneben legen.

### Grenzen

- Kein bezahlter Aufruf, kein Pilot, kein Upload: `export` liest und schreibt nur Dateien. Der Anbieter kommt erst mit dem Zielsystem ins Spiel und braucht dort Planfreigabe, `FAL_AI_API_KEY` und Budget.
- Das Paket enthält Manuskripttext und womöglich private Fotos. Es bleibt beim Buch; nicht veröffentlichen, nicht in ein öffentliches Repository legen.
- Referenzfreigabe, Freigabe der externen Verarbeitung, Produktions- und Kostenfreigabe und Veröffentlichung bleiben getrennte Handlungen (Regel aus `START.md`).
- Neue Storyboard-Felder: Der Adapter liest optional `dialogue: [{name, character, at, text, vo}]` aus `film.yml`. Fehlt der Schlüssel, steht die Lücke in `docs/FEHLT.md`.
- Nicht geprüft: ob ein so erzeugtes Paket im Zielsystem durchläuft. Dafür braucht es Ruby, Node, Chrome und einen kostenpflichtigen Lauf; das bleibt dem gesondert freigegebenen Piloten vorbehalten.
