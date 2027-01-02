# Hörbuch (HB) – Anleitung

## Wofür

Ein Kapitel eines Buchs vorlesen lassen: Lesetext aus dem Manuskript bauen, gegen das Manuskript prüfen, Abschnitt für Abschnitt vertonen, bei Bedarf wiederaufnehmen, zum Kapitel zusammenfügen und mit Messwerten und Lizenzangaben ablegen. Gedacht für den Ablauf `.github/workflows/hoerbuch.yml` im Buch-Repository, der von Hand gestartet wird (Actions → „Hörbuch mit Tontaube erzeugen“); dieselben Schritte lassen sich mit laufender Engine von Hand fahren.

Die Skripte liegen im Buch unter `.ghostwriter/plugins/hoerbuch/scripts/hoerbuch.py`. Ohne Skriptumgebung bleibt die Anleitung: Reihenfolge, Grenzen, Prüfliste.

## Regeln, die immer gelten

- **Nur das Manuskript wird vorgelesen.** Lesetext entsteht ausschließlich aus `## Manuskript` und den Abschnittstiteln. Notizen, Prüfmarker (`[QUELLE PRÜFEN …]`, `[PLATZHALTER-ANEKDOTE …]`, `[MEDIZIN PRÜFEN …]`, `[RECHT PRÜFEN …]`, `[KONTINUITÄT PRÜFEN …]`, `[ÜBERSETZUNG PRÜFEN …]`), Tabellentrennzeilen und Fußnotenzeichen kommen nicht ins Audio; die Zahl der entfernten Marker steht in den Metadaten.
- **Das Manuskript wird nie geändert.** Lesen ja, schreiben nein. Quellen und Kopfbereiche bleiben, wie sie sind.
- **Kein ganzes Buch in einem Lauf.** Ein Kapitel je Lauf, notfalls ausgewählte Abschnitte. Ein Chat zeigt nie das ganze Buch.
- **Keine Gewichte, keine Stimmen im Repository.** Weder Modell- noch Stimmdateien ins Plugin- oder Buch-Repository legen. Die Engine lädt zur Laufzeit von Hugging Face; der Ablauf hält die Revisionen fest.
- **Feste Fassungen.** Modell Turbo `991eeb789f666d2ccb58e3a0f8175fc52f255874`, Decoder TontaubeV1.1-Flash `7f320ee371f27742afff24ad5216e28287ea5b50`, Engine `32e683d6b06ed81b0fcbb225eb2f19659da8476b`. Keine Tag-Auflösung, kein `main`.
- **Nur der Lesetext wird gesprochen.** Das Plugin ruft in der Vorgabe ausschließlich die angegebene Engine-Adresse auf (Vorgabe `http://127.0.0.1:8080`).
- **Weitere Sprachdienste nur auf Wunsch.** Vorgabe ist die lokale Engine: kein Schlüssel, keine Kosten je Aufruf. Mit `--dienst elevenlabs` spricht ein Anbieter über den Schlüssel des Eigentümers; das kostet je Zeichen, und der Lauf startet erst nach ausdrücklicher Bestätigung des vorher gezeigten Plans (Kosten nach [#66](https://github.com/ploeffler/GhostWriter/issues/66)).
- **Kein Schlüssel in Dateien, Ausgaben oder Protokollen.** Der Schlüssel kommt nur aus der Umgebung (`ELEVENLABS_API_KEY`) und steht ausschließlich im Kopf der Anfrage; fehlt er, nennt der Lauf den Namen des Secrets und bricht ab, statt zu raten.
- **Sprecher nur bei ausdrücklicher Zuschreibung.** Wörtliche Rede bekommt eine Stimme je Figur, wenn der Text die Figur neben einer Sprechweise des Sagens nennt; sonst spricht der Erzähler, und die Stelle wird gemeldet. Geraten wird nichts.
- **Audio bleibt im Buch-Repository.** Audiodateien sind Anhang der Veröffentlichung `hoerbuch-<kapitel>`; Lesetext und Metadaten liegen unter `exports/hoerbuch/<kapitel>/`. Nichts davon ins Manuskript oder in eine Auflage.
- **Nicht als fertig melden, was nicht geprüft ist.** Der Wortvergleich prüft Wörter und Reihenfolge. Aussprache, Betonung und Hörbarkeit prüft ein Mensch; ohne Hörkontrolle heißt es „vertont“, nicht „hörbar geprüft“.
- **Aussprache vorab, Freigabe danach.** Namen, Orte und Begriffe stehen mit bestätigter Sprechweise in `exports/hoerbuch/aussprache.yml`, bevor der erste Abschnitt vertont wird; ein Kapitel gilt erst als freigegeben, wenn der Autor es nach der Hörkontrolle freigibt. Beides liegt im Buch, nicht im Plugin.

## Ablauf

### 1. Kapitel und Abschnitte wählen

Kapitel über den Ordnernamen (`01-endlich-eine-erklaerung`) oder die Nummer (`1`) benennen; Abschnitte über Nummer (`1.2`), stabile ID (`sec-01-02-…`) oder Dateinamen. Leer heißt: alle Abschnitte des Kapitels.

### 2. Aussprache bestätigen (vorab, ohne Engine)

```
python scripts/hoerbuch.py aussprache --buch . --chapter chapters/<kapitel> --offen
python scripts/hoerbuch.py aussprache --buch . --setzen "Moira" --sprech "Moi-ra" --von <Name>
python scripts/hoerbuch.py aussprache --buch . --entfernen "Moira"
```

Die Vorschläge kommen aus dem Buch: Begriffsliste `translation/terms.yml` (Arten Name, Ort, Fachbegriff – [#75](https://github.com/ploeffler/GhostWriter/issues/75)), Figuren aus `ghostwriter.yml`, Orte und ihre anderen Bezeichnungen aus `story/places.yml`. Die Sprechweise ist eine Schreibweise für die Engine („Moi-ra“), keine Lautschrift; sie wird nur auf ganze Wörter angewandt, Groß- und Kleinschreibung zählt nicht.

`--offen` listet die Begriffe des Kapitels, die noch keine bestätigte Sprechweise haben, und gibt dann 1 zurück. Was offen bleibt, steht nach dem Lauf in `hoerbuch.yml` (`aussprache.offen`) und blockiert die Freigabe. Die bestätigte Sprechweise gehört committet: Der Actions-Lauf liest sie aus dem Branch, auf dem er startet.

Der Wortvergleich läuft **vor** dem Einsetzen der Sprechweise. Er prüft weiter die Wörter und ihre Reihenfolge gegen das Manuskript; die Sprechweise ändert nur, was die Engine liest.

### 3. Stimmen je Figur (optional, ohne Engine)

```
python scripts/hoerbuch.py stimmen --buch . --dienst lokal                      # Stand anzeigen
python scripts/hoerbuch.py stimmen --buch . --dienst lokal --setzen "Moira" --stimme "Mina" --von <Name>
python scripts/hoerbuch.py stimmen --buch . --dienst lokal --entfernen "Moira"
python scripts/hoerbuch.py stimmen --buch . --dienst elevenlabs --liste         # Stimmen des Kontos
```

`stimmen --setzen` schreibt `exports/hoerbuch/stimmen.yml`: `dialoge: true|false`, die Stimme des Erzählers und je Figur eine Stimme, getrennt nach Dienst. `--setzen "Erzähler"` setzt die Erzählerstimme. Die Datei gehört committet, sonst kommt sie im Actions-Lauf nicht an.

Zugeordnet wird nur, was der Text ausdrücklich zuschreibt: eine Figur aus `stimmen.yml` in der Nähe einer Sprechweise des Sagens (sagte, fragte, flüsterte …). Sind mehrere Figuren oder keine genannt, spricht der Erzähler; die Stelle erscheint als Warnung im Lauf und als `sprecher.unklar` in `hoerbuch.yml`. Anführungszeichen werden nicht mitgesprochen; fehlt das Gegenstück, gilt der Rest als Erzähltext und wird gemeldet.

### 4. Lesetext prüfen (ohne Engine)

```
python scripts/hoerbuch.py prepare --chapter chapters/<kapitel> --output <ordner>
python scripts/hoerbuch.py check   --chapter chapters/<kapitel>
```

`prepare` schreibt `lesetext.txt` (mit eingesetzter Aussprache) und meldet Abschnitte, Wörter, entfernte Marker und die Aussprache. `check` vergleicht je Abschnitt die Wörter des Manuskripts mit dem Lesetext und nennt die erste Abweichung. Weicht etwas ab, ist das ein Fehler im Lesetextbau – nicht im Manuskript – und wird gemeldet, nicht umgangen.

### 5. Kosten zeigen und bestätigen (nur bei einem Dienst)

```
python scripts/hoerbuch.py kosten --chapter chapters/<kapitel> --buch . --dienst elevenlabs --voice <ID>
```

Die lokale Engine kostet je Aufruf nichts; dort ist der Schritt nur eine Übersicht. Bei einem Dienst zeigt `kosten` Abschnitte, Zeichen, was neu gesprochen wird und den Preis aus `exports/hoerbuch/preise.yml` (mit Quelle und Prüfdatum). Fehlt der Eintrag, steht dort „kein Preis hinterlegt“ – das Plugin erfindet keinen Preis.

`run` zeigt denselben Plan und gibt eine Marke aus. Gesprochen wird erst mit `--kosten-bestaetigt <marke>`; ohne oder mit falscher Marke endet der Lauf mit Rückgabe 3 und ohne einen Auftrag an den Dienst. Der Schlüssel `ELEVENLABS_API_KEY` kommt aus der Umgebung (Secret); fehlt er, bricht der Lauf mit einer Meldung ab, die den Namen des Secrets nennt. Er steht nie in einer Datei, einer Ausgabe oder einem Protokoll.

### 6. Vertonen

```
python scripts/hoerbuch.py run --chapter chapters/<kapitel> --output <ordner> \
  --engine http://127.0.0.1:8080 --deadline-seconds 18000 \
  --engine-ref 32e683d6b06ed81b0fcbb225eb2f19659da8476b --tag hoerbuch-<kapitel> \
  [--section chapters/<kapitel>/sections/<datei>.md ...] [--run-url <adresse>] [--vollstaendig true|false]
```

Der Ablauf prüft die Engine (`/readyz`), baut den Lesetext, nimmt vorhandene Abschnitte wieder auf und vertont den Rest. Jeder fertige Abschnitt wird sofort geschrieben, damit ein Abbruch nichts kostet.

- **Wiederaufnahme:** Eine vorhandene `abschnitt-NN.wav` wird nur übernommen, wenn die Textprüfsumme im WAV-Kommentar (`text-sha256=…`) zum aktuellen Lesetext passt. Sonst wird neu vertont. Geänderte Abschnitte werden also erkannt, unveränderte nicht erneut erzeugt.
- **Laufzeitgrenze:** `--deadline-seconds` begrenzt die Vertonung. Ist sie erreicht, endet der Lauf mit Fehler; fertige Abschnitte bleiben liegen und derselbe Aufruf macht weiter.
- **Nummern:** `abschnitt-NN.wav` zählt nach der Abschnittsliste des Kapitels, nicht nach der Auswahl. Ein Teil-Lauf erzeugt also `abschnitt-03.wav` auch dann als 03, wenn nur dieser Abschnitt gewählt ist.
- **Kapiteldateien:** `kapitel.wav` und `kapitel.mp3` entstehen nur, wenn alle Abschnitte des Kapitels vorliegen. Ein Teil-Lauf erzeugt sie nicht und überschreibt sie nicht.
- **Einzelne Stellen neu erzeugen:** `--neu <nummer>` (mehrfach möglich) vertont die genannten Abschnitte neu, auch wenn eine passende Datei liegt; alle anderen werden weiterhin wiederverwendet. Mit `--section <datei> --neu <nummer>` entsteht genau eine Stelle.
- **Wiederaufnahme nur bei gleicher Sprechweise:** Wiederverwendet wird ein Abschnitt nur, wenn Text, Dienst, Stimme und Dienstmodell übereinstimmen. Ein Wechsel des Dienstes oder der Stimme vertont das Kapitel neu; Abschnitte aus 0.2.0 (lokale Engine, Stimme `Juri`) bleiben mit denselben Einstellungen gültig.
- **Dienst und Dialoge:** `--dienst lokal|elevenlabs` wählt den Dienst (Vorgabe lokal), `--dialog true|false` überstimmt die Einstellung aus `stimmen.yml`. Bei einem Dienst ist `--voice` eine Stimmen-ID, lokal ein Name, den die Engine als `samples/<Name>.mp3` kennt. Ohne `--voice` gilt die Erzählerstimme aus `stimmen.yml` (`erzaehler`), ohne Eintrag die Vorgabe `Juri`.

### 7. Ergebnis prüfen und übernehmen

`hoerbuch.yml` (Kapitel, Titel, Tag, Stand des Lesetexts, Modell, Revisionen, Stimme, Engine-Stand, Abschnitte, Vollständigkeit, Audio, Aussprache, Freigabe, Lizenzangaben), `abschnitte.json` (je Abschnitt Wörter, Prüfsumme, Dauer, wiederverwendet), `messwerte.json` (Erzeugungsdauer, Audiodauer, Faktor, Summen). Der Ablauf im Kern hängt die Audiodateien an die Veröffentlichung und committet Lesetext und Metadaten auf den Arbeits-Branch; übernommen wird erst nach Bestätigung.

### 8. Hörkontrolle

Stichprobe je Kapitel anhören: Anfang, ein Übergang, ein Name, eine Zahl, ein Fremdwort. Auffälligkeiten notieren; sie sind ein Grund für eine neue Fassung des Abschnitts (Text ändern oder Sprechweise in `aussprache.yml` berichtigen), nicht für stilles Überspielen.

### 9. Kapitel freigeben

```
python scripts/hoerbuch.py freigabe --chapter chapters/<kapitel> --buch . --setzen --von <Name> [--notiz "…"]
python scripts/hoerbuch.py freigabe --chapter chapters/<kapitel> --buch .      # prüfen
python scripts/hoerbuch.py freigabe --chapter chapters/<kapitel> --buch . --zuruecknehmen
```

Die Freigabe schreibt `exports/hoerbuch/<kapitel>/freigabe.yml` mit Stand des Lesetexts, Zahl der Abschnitte, Name, Datum und Notiz. Sie ist nur möglich, wenn das Kapitel vollständig vertont ist, der Stand zum aktuellen Lesetext passt und die Aussprache aller Begriffe des Kapitels bestätigt ist. Ändert sich der Lesetext danach, meldet `freigabe` „Freigabe veraltet“ und gibt 1 zurück; dann neu vertonen, neu anhören, neu freigeben.

Die Freigabe ist eine Feststellung im Buch, keine Sperre: Sie verhindert weder einen neuen Lauf noch das Anhängen an die Veröffentlichung.

## Ergebnisdateien

| Datei | Inhalt |
|---|---|
| `lesetext.txt` | vorgelesener Text, Abschnitte durch Leerzeile getrennt |
| `abschnitte.json` | je Abschnitt `section`, `number`, `title`, `source`, `words`, `text_sha256`, `markers`, `audio`, `seconds`, `reused` |
| `messwerte.json` | Modell, Stimme, Revisionen, Grenze, je Abschnitt Erzeugungs- und Audiodauer, Faktor, Summen, Status |
| `hoerbuch.yml` | Kapitel, Ordner, Titel, Tag, `stand`, Dienst und Dienstmodell, Modell, Revision, Decoder, Stimme, Engine, Abschnitte (mit `sprecher`, `unklar`), `vollstaendig`, `audio`, `aussprache` (angewandt, offen, Datei), `sprecher` (an, Sprecher, unklare Stellen), `kosten` (Zeichen, neu, wiederverwendet, Preis, Schätzung, Marke, bestätigt), `freigabe` (Status, Name, Datum, Stand), `generated_at`, `run`, Lizenzblock |
| `abschnitt-NN.wav` | ein Abschnitt, Textprüfsumme im Kommentar |
| `kapitel.wav`, `kapitel.mp3` | ganzes Kapitel mit 0,45 s Pause zwischen den Abschnitten (MP3 nur mit `ffmpeg`) |
| `exports/hoerbuch/aussprache.yml` | bestätigte Sprechweisen des Buchs: `begriff`, `sprech`, `von`, `am`, `notiz` |
| `exports/hoerbuch/stimmen.yml` | `dialoge`, Erzählerstimme und Stimme je Figur, je Dienst getrennt, mit `von`, `am`, `notiz` |
| `exports/hoerbuch/preise.yml` | Preis je 1000 Zeichen je Dienst und Modell mit `waehrung`, `quelle`, `geprueft_am`; nur für bezahlte Dienste |
| `exports/hoerbuch/<kapitel>/freigabe.yml` | Freigabe des Kapitels: `stand`, `abschnitte`, `von`, `am`, `notiz` |

## Grenzen und Fehler

- **Rückgabe 0** nur, wenn jeder gewählte Abschnitt vorliegt und der Text vollständig ist. **1** = Fehler oder Grenze erreicht (Teilergebnis bleibt). **2** = Aufruf nicht verwendbar, etwa ein Abschnitt, der nicht zum Kapitel gehört. **3** = bezahlter Dienst ohne bestätigten Plan; es wurde nichts gesprochen.
- Dienst lehnt ab (etwa HTTP 401): Meldung mit Status, ohne den Schlüssel; Secret prüfen oder lokal sprechen. Ohne `--kosten-bestaetigt` startet nichts.
- `aussprache --offen` gibt 1 zurück, solange im Kapitel Begriffe ohne bestätigte Sprechweise stehen; `freigabe` gibt 1 zurück, solange das Kapitel offen oder die Freigabe veraltet ist.
- Engine nicht erreichbar: Meldung vor dem ersten Auftrag; Server starten (der Kern-Ablauf wartet selbst auf `/readyz`).
- Audioformat wechselt zwischen Abschnitten: Abbruch, weil sich WAV-Teile sonst nicht sauber fügen.
- `kapitel.mp3` fehlt: `ffmpeg` nicht vorhanden – WAV bleibt gültig, Hinweis steht in den Metadaten.
- Mehrere Kapitel oder das ganze Buch: nicht in einem Lauf. Je Kapitel starten.

## Lizenzhinweis für die Übergabe

Beim Nennen des Verfahrens: Engine [craitech/tontaube](https://github.com/craitech/tontaube) (Apache-2.0), Modell TontaubeV1.1-Turbo unter der [Tontaube Community Model License 1.0](https://huggingface.co/TontaubeAI/TontaubeV1.1-Turbo/blob/991eeb789f666d2ccb58e3a0f8175fc52f255874/LICENSE), gewerbliche Nutzung frei bis 200.000 EUR Umsatz, darüber kommerzielle Lizenz; gehosteter Sprachgenerierungsdienst immer kommerzielle Lizenz; gewerbliche Nutzer nennen „Powered by TontaubeV1“. „Tontaube“ nicht als Produkt- oder Markenname verwenden. Erzeugte Audiodateien: Rechte am Manuskript bleiben beim Autor, nicht als Trainingsmaterial weitergeben, als KI-Stimme kennzeichnen, keine Stimmnachahmung realer Personen.
