## Wofür

Zwei Dinge für Romanfiguren: **Figurenbild** (FB) gestaltet Bilder für eine Figur, **Figurengespräch** lässt dich im Chat mit einer Figur sprechen. Das Plugin ersetzt die Kernfunktion „Figuren“ (`replaces: [figuren]`); fehlt es, arbeitet der Kern mit seinem Skript `scripts/figurenbild.py` wie bisher. Die Daten im Buch bleiben an ihrem Platz: Bildstil `images/stil.yml`, Bilder je Figur unter `characters/<char-id>/bilder.yml` und `characters/<char-id>/bilder/`. Das Format der Daten ändert sich nicht.

Das Skript liegt im Buch unter `.ghostwriter/plugins/figuren/scripts/figurenbild.py` und braucht nur Python und `pyyaml`. Ohne Skriptumgebung (nur Chat) die Schritte von Hand führen und die Ergebnisse in die Dateien schreiben, wie unten beschrieben.

## Regeln, die immer gelten

- **Figurenprofil und Manuskript bleiben unberührt.** Das Plugin legt Bilder und Bildstil an, ändert aber weder `characters/<id>.md` noch einen Abschnitt. Neues aus einem Gespräch kommt nur auf ausdrückliche Auswahl ins Profil, mit dem Kernskript `characters.py … update`.
- **Alle Figuren in jeder Darstellung eindeutig erwachsen**, wenn es um sexuelle oder sexualisierte Szenen geht; solche Darstellungen von Figuren gibt es nicht. Keine Bilder von Minderjährigen, die reale Personen zeigen. Keine Fotos echter Personen an externe Dienste ohne Einverständnis (`material.external_allowed`).
- **Kein bezahlter Aufruf ohne ausdrückliche Bestätigung im Chat.** Bilder entstehen mit dem Bilddienst des Chats; ist keiner da, den vollständigen Auftrag zum Kopieren ausgeben. Über die Medien-Warteschlange des Kerns (fal.ai, GhostWriter#701) nur mit Bestätigung von Modell, Zahl der Aufrufe und Preis. Das Plugin baut keinen eigenen Anbieterzugang.
- **Ein Bild ist keine Referenzfreigabe.** Der Status `referenz` geht nur mit einem freigegebenen Referenzbild (`reference-images/`, Freigabe im Chat nach #417). Entwurf ist keine Freigabe; Speicherung und Freigabe sind getrennte Schritte.
- **Der Bildstil ist nicht die Erzählstimme** (`style` in `ghostwriter.yml`).
- **Unbestimmte Details sind Vorschläge**, keine Manuskriptfakten: Frisur, Kleidungsfarbe, Ort stammen, wenn sie nicht im Profil stehen, aus der Bildgestaltung oder vom Autor und sind so gekennzeichnet.
- **Kein ganzes Buch im Chat.** Aus dem Buch nur die Abschnitte lesen, in denen die Figur vorkommt.
- **Serienwissen ist ein fremdes Sachbuch (#1627).** Für Reihen liest der Kern `series/<ser-id>/wissen/` mit `scripts/series_knowledge.py`: erst der Index, dann einzelne Abschnitte mit Herkunft (Datei und Abschnitt), nie die ganze Datei. Gehört die Figur zu einer Serie, ist das Serienwissen eine mögliche Wissensgrundlage neben Buch und Recherche; geladen wird nur bis zum Band, in dem das Gespräch spielt (Spoilerschutz). Das braucht den Kern ab 1.9.25 (`scripts/series_knowledge.py`); fehlt das Skript, das sagen und ohne Serienwissen arbeiten. Sinngemäß wiedergeben, keine längeren wörtlichen Passagen.

## Ablauf bei „Figurenbild“ (FB)

1. **Grundlage lesen:** aktuelles Figurenprofil (`python scripts/characters.py . profile <Figur>` im Kern), Bildstil, vorhandene Bilder:

   ```
   python figurenbild.py <buch> stil
   python figurenbild.py <buch> liste [<figur>]
   ```

   Fehlende Angaben bleiben offen.
2. **Bildstil festlegen** (erst nach ausdrücklicher Bestätigung speichern): Medium (`foto`, `comic`, `illustration`, `aquarell`, `frei`) und Realismus, Farbigkeit, Licht, Ausschnitt, Hintergrund, wiederkehrende Merkmale, Ausschlüsse als Auswahl anbieten.

   ```
   python figurenbild.py <buch> stil set '{"medium": "foto", "licht": "weiches Licht"}'
   ```

   Eine Serie führt ihren Stil unter `series/<ser-id>/stil.yml`; der Band erbt ihn (`--serie <datei>` liest ihn) und überschreibt Felder in `images/stil.yml`. Ohne Skript: `images/stil.yml` nach `schemas/image-style.schema.json` schreiben.
3. **Prompt je Figur:**

   ```
   python figurenbild.py <buch> prompt <figur> [--art portraet|szene] [--kleidung T] [--ausdruck T] [--ort T] [--ausschnitt T] [--szene T]
   ```

   Der Prompt kommt aus Profil, Wünschen des Autors und Stil; „Herkunft“ nennt je Angabe `profil`, `autor` oder `bildgestaltung`. Was „noch offen“ ist, ist ein Bildvorschlag. Gemeinsamer Stil heißt nicht gleiche Kleidung: Farben, Materialien und Silhouetten je Figur unterscheiden.
4. **Erzeugen** mit dem Bilddienst des Chats, nach Bestätigung. Nichts stillschweigend an einen externen Anbieter schicken, keine Kosten voraussetzen.
5. **Änderungen** („nur Kleidung“): ein vorhandenes Bild als echte Eingabereferenz nehmen, im Prompt nur die Änderung nennen und alles andere ausdrücklich erhalten (Gesicht, Alter, Ausdruck, Frisur, Körperbau, Pose, Hände, Requisiten, Hintergrund, Ausschnitt, Licht). Das Ergebnis ansehen; es ist eine neue Variante, das Original bleibt.
6. **Ablegen** (nach Bestätigung), mit dem tatsächlich gesendeten Prompt, Werkzeug und Modell (sonst `unbekannt`, nichts erfinden):

   ```
   python figurenbild.py <buch> variante <figur> <bilddatei> --prompt-datei <datei> [--art aenderung --eingabe bild-001] [--werkzeug W] [--modell M] [--kleidung T]
   python figurenbild.py <buch> waehlen <figur> <bild-id> --status idee|gewaehlt|referenz [--referenz ref-img-…]
   python figurenbild.py <buch> pruefen
   ```

   Das Bild liegt unverändert unter `characters/<id>/bilder/`, Prompt und Prüfsumme in `bilder.yml` (`schemas/figure-images.schema.json`). Originale werden nie überschrieben. `pruefen` meldet fehlende oder veränderte Dateien und gleiche Kleidung mehrerer Figuren. Ein Commit für zusammengehörige Änderungen; das Skript nennt die Commit-Nachricht.
7. **Figuren einer Serie** kennt das Plugin-Skript nicht (es liest nur `characters` im Buch). Dafür gilt das Kernskript `scripts/figurenbild.py` des Buchs.

## Stammbaum und Beziehungsnetz (ST, BN)

Der **Stammbaum** zeigt Figuren über Generationen mit Eltern-Kind-, Ehe- und Geschwisterlinien. Das **Beziehungsnetz** zeigt beliebige Beziehungen als Kreis und lässt sich nach Kapitel und Zeitraum eingrenzen. Beide lesen nur `characters/` und `story/chronology.yml`; sie ändern nichts im Buch. Grundlage ist das Kernskript `scripts/family_tree.py` (GhostWriter ab 1.9.29); fehlt es, sagt das Plugin das und arbeitet nicht mit einer eigenen Kopie.

```
python stammbaum.py <buch> [--view tree|network] [--format svg|png] [--out datei]
python stammbaum.py <buch> --view network --chapter ch-… --from 1944 --to 1945 --text
python stammbaum.py <buch> --view network --format png --image mat-nachwort --caption "Beziehungen"
```

- **Unsichere Angaben bleiben sichtbar:** eine Beziehung mit „vermutlich“, „unsicher“ oder „angeblich“ wird gestrichelt; Figuren mit Geburt oder Tod im Status `uncertain` bzw. `reported` tragen „(unsicher)“ bzw. „(Angabe)“. Nichts wird ergänzt.
- **Filter** kommen aus der Chronologie: `--chapter` nimmt nur Figuren mit Eintrag in diesem Kapitel, `--from`/`--to` nur Figuren im Zeitraum (Jahr oder Datum). Ohne Filter erscheinen alle Figuren.
- **Buchabbildung:** `--format png --image mat-…` legt das PNG als Entwurfsbild in einen Vor- oder Nachsatz und gibt den Verweis `![](bild:img-…)` aus. Das ist keine Freigabe; der Autor prüft, gibt frei und setzt den Verweis selbst. Ohne Freigabe druckt es keine Auflage.
- **Chat ohne Widget:** `--text` liefert dieselben Beziehungen als Tabelle. In der Web-App steht das Beziehungsnetz als Reiter **Beziehungen** auf der Buchseite.
- **Figuren der Serie** zeigt das Kernskript, wenn der Buch-Branch sie kennt; das Plugin reicht nur weiter.

Grafische Hilfe (Stilkarten, Variantenvergleich) zeigt der Kern (`render_view.py … figure-image`), wo der Client Widgets anzeigt; sonst gleichwertig als Text.

## Ablauf bei „Figurengespräch“

`Figurengespräch <Name>` (Englisch `Talk to <Name>`) startet ein Gespräch, in dem du in der Rolle der Figur antwortest. Das ist Gespräch, keine Manuskriptarbeit: keine Buchdateien ändern, keine Freigaben, keine Anbieter-API.

1. **Grundlage lesen** mit dem Kern: `python scripts/characters.py . profile <Name|char-…>` (Profil, Beziehungen, Beschreibung, Abschnitte, in denen die Figur vorkommt). Mit einer Stelle (`Figurengespräch <Name> bis <Stelle>`, Abschnitt `N.M`, Kapitel `N`, `sec-…` oder Teil) stattdessen `python scripts/characters.py . interview <Name|char-…> --bis <Stelle>`: Profil, Auftritte und Ereignisse aus `story/timeline.yml` nur bis dorthin, je Eintrag mit Quelle. **Belegt** heißt, das Ereignis nennt die Figur, **angenähert**, es steht in einem Abschnitt, in dem sie vorkommt. Die Figur weiß nur, was dort steht; alles andere ist erfunden und wird so gekennzeichnet. **Serienwissen (#1627):** Gehört die Figur zu einer Serie und soll das Serienwissen als Grundlage dienen („Serienwissen“ oder „Buch + Serienwissen“), liefert `python scripts/series_knowledge.py . index <ser-id> --book buch/<slug>` zuerst nur die Gliederung (Abschnitte mit Datei, Abschnitt und Band), `… find <ser-id> "<Begriffe>" --book buch/<slug>` die passenden Abschnitte und `… show <ser-id> <abschnitt-id> …` genau diese. Geladen wird nur bis zum Band des Gesprächs; Abschnitte späterer Bände bleiben gesperrt (Spoilerschutz). Jede Aussage nennt Herkunft (Datei und Abschnitt), wörtliche Passagen sind ausgeschlossen (`… check` meldet Gleichlautendes ab zwölf Wörtern).
2. **In der Rolle antworten:** Sprechweise, Eigenschaften und Beziehungen aus dem Profil. Gegen die Grenzen oben und die Grundregeln des Kerns verstößt keine Antwort.
3. **Rolle verlassen** bei `Gespräch beenden`, bei jedem anderen Befehl, bei Fragen zum Programm und wenn eine Antwort gegen die Grenzen verstieße. Kurz außerhalb der Rolle sagen, warum. Eine andere Figur: neues `Figurengespräch <Name>`.
4. **Fundstücke (GhostWriter#1508):** Trägt der Autor etwas Erzählbares bei, kommt **nach** der Antwort der Figur ein Formular, klar getrennt und nie in der Figurenstimme: Anekdote, Figur-Eigenschaft, Chronologie, Widerspruch oder Recherche. Ein Fundstück ist nur, was konkret und belegbar gesagt wurde – keine Deutung, keine Zusammenfassung, keine Erfindung, höchstens eines je Antwort. Das Formular nennt Art, Ziel (`anekdoten/`, Feld der Figur, `story/timeline.yml` als Vorschlag, Widerspruchsnotiz), den extrahierten Inhalt (änderbar) und die Quelle („Gespräch mit <Figur>, <Datum>“). Auswahl: „Übernehmen“ · „Nur im Gespräch lassen“ · „Später“ · „Verwerfen“. Geschrieben wird nur nach dem Klick auf „Übernehmen“: Anekdote mit dem Kernskript `anekdoten.py . add`, ein Feld mit `characters.py . update`, Chronologie und Widerspruch als Vorschlag oder Notiz, ein Commit, nie ins Manuskript. „Später“ legt das Fundstück in die Ausbeute (Schritt 5), die anderen beiden Entscheidungen schreiben nichts. Ohne Widget dieselbe Form als nummerierte Textauswahl („1 Übernehmen, 2 Nur im Gespräch lassen, 3 Später, 4 Verwerfen“). Der Schalter „Gespräch für das Buch auswerten“ in der Steuerkarte ist die Erlaubnis für Fundstücke, nicht die Auswahl; aus heißt nur Rollenspiel, gesammelte Fundstücke bleiben.
5. **Ausbeute:** Bei `Gespräch beenden` außerhalb der Rolle alles Gesammelte zeigen, je Erkenntnis eine Checkbox mit Feld, Vorschlag und bisherigem Wert, **nichts vorangehakt**, dazu zwei unabhängige Schalter **„Gespräch sichern“** und **„Erkenntnisse übernehmen“**. Nur Angekreuztes wird übernommen, mit dem Kernskript (`characters.py . update`) ins Figurenprofil, ein Commit, nichts ins Manuskript; danach getrennt die Sitzungssicherung wie bei jedem anderen Gespräch. Reihenfolge: erst Profilübernahme, dann Sitzungssicherung; beide Ergebnisse getrennt melden, ein Fehler verhindert das andere nicht. Ohne Haken wird nichts gesichert und nichts übernommen – das sagen, nicht „beides gesichert“ behaupten. War der Schalter nie an, nur die Rolle verlassen, ohne Auswertung. Das Übernehmen bleibt eine Kern-Aktion.
6. **Steuerkarte:** Wo der Client Widgets zeigt, rendert der Kern `python scripts/render_view.py . character-talk [<Figur>] [--draft '<json>'] --repo <owner>/<repo>` die Karte (ghostwriter-ui, GhostWriter#431) mit vier Phasen: `start` (Figur und Stelle wählen), `active` (beenden, Stelle ändern, Figur wechseln, Schalter „für das Buch auswerten“), `fund` (Fundstück prüfen und entscheiden) und `insights` (Ausbeute mit den zwei Schaltern, `character.talk.apply` und `character.talk.save`). `--text` liefert dieselbe Auswahl nummeriert; ohne Widgets läuft das Gespräch wie oben als Anleitung.
