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
- **Nur lokal sprechen.** Das Plugin ruft ausschließlich die angegebene Engine-Adresse auf (Vorgabe `http://127.0.0.1:8080`). Kein Anbieterschlüssel, keine Kosten je Aufruf, kein bezahlter Dienst.
- **Audio bleibt im Buch-Repository.** Audiodateien sind Anhang der Veröffentlichung `hoerbuch-<kapitel>`; Lesetext und Metadaten liegen unter `exports/hoerbuch/<kapitel>/`. Nichts davon ins Manuskript oder in eine Auflage.
- **Nicht als fertig melden, was nicht geprüft ist.** Der Wortvergleich prüft Wörter und Reihenfolge. Aussprache, Betonung und Hörbarkeit prüft ein Mensch; ohne Hörkontrolle heißt es „vertont“, nicht „hörbar geprüft“.

## Ablauf

### 1. Kapitel und Abschnitte wählen

Kapitel über den Ordnernamen (`01-endlich-eine-erklaerung`) oder die Nummer (`1`) benennen; Abschnitte über Nummer (`1.2`), stabile ID (`sec-01-02-…`) oder Dateinamen. Leer heißt: alle Abschnitte des Kapitels.

### 2. Lesetext prüfen (ohne Engine)

```
python scripts/hoerbuch.py prepare --chapter chapters/<kapitel> --output <ordner>
python scripts/hoerbuch.py check   --chapter chapters/<kapitel>
```

`prepare` schreibt `lesetext.txt` und meldet Abschnitte, Wörter und entfernte Marker. `check` vergleicht je Abschnitt die Wörter des Manuskripts mit dem Lesetext und nennt die erste Abweichung. Weicht etwas ab, ist das ein Fehler im Lesetextbau – nicht im Manuskript – und wird gemeldet, nicht umgangen.

### 3. Vertonen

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

### 4. Ergebnis prüfen und übernehmen

`hoerbuch.yml` (Kapitel, Titel, Tag, Modell, Revisionen, Stimme, Engine-Stand, Abschnitte, Vollständigkeit, Audio, Lizenzangaben), `abschnitte.json` (je Abschnitt Wörter, Prüfsumme, Dauer, wiederverwendet), `messwerte.json` (Erzeugungsdauer, Audiodauer, Faktor, Summen). Der Ablauf im Kern hängt die Audiodateien an die Veröffentlichung und committet Lesetext und Metadaten auf den Arbeits-Branch; übernommen wird erst nach Bestätigung.

### 5. Hörkontrolle

Stichprobe je Kapitel anhören: Anfang, ein Übergang, ein Name, eine Zahl, ein Fremdwort. Auffälligkeiten notieren; sie sind ein Grund für eine neue Fassung des Abschnitts (Text ändern oder Aussprache im Manuskript schreiben), nicht für stilles Überspielen.

## Ergebnisdateien

| Datei | Inhalt |
|---|---|
| `lesetext.txt` | vorgelesener Text, Abschnitte durch Leerzeile getrennt |
| `abschnitte.json` | je Abschnitt `section`, `number`, `title`, `source`, `words`, `text_sha256`, `markers`, `audio`, `seconds`, `reused` |
| `messwerte.json` | Modell, Stimme, Revisionen, Grenze, je Abschnitt Erzeugungs- und Audiodauer, Faktor, Summen, Status |
| `hoerbuch.yml` | Kapitel, Ordner, Titel, Tag, Modell, Revision, Decoder, Stimme, Engine, Abschnitte, `vollstaendig`, `audio`, `generated_at`, `run`, Lizenzblock |
| `abschnitt-NN.wav` | ein Abschnitt, Textprüfsumme im Kommentar |
| `kapitel.wav`, `kapitel.mp3` | ganzes Kapitel mit 0,45 s Pause zwischen den Abschnitten (MP3 nur mit `ffmpeg`) |

## Grenzen und Fehler

- **Rückgabe 0** nur, wenn jeder gewählte Abschnitt vorliegt und der Text vollständig ist. **1** = Fehler oder Grenze erreicht (Teilergebnis bleibt). **2** = Aufruf nicht verwendbar, etwa ein Abschnitt, der nicht zum Kapitel gehört.
- Engine nicht erreichbar: Meldung vor dem ersten Auftrag; Server starten (der Kern-Ablauf wartet selbst auf `/readyz`).
- Audioformat wechselt zwischen Abschnitten: Abbruch, weil sich WAV-Teile sonst nicht sauber fügen.
- `kapitel.mp3` fehlt: `ffmpeg` nicht vorhanden – WAV bleibt gültig, Hinweis steht in den Metadaten.
- Mehrere Kapitel oder das ganze Buch: nicht in einem Lauf. Je Kapitel starten.

## Lizenzhinweis für die Übergabe

Beim Nennen des Verfahrens: Engine [craitech/tontaube](https://github.com/craitech/tontaube) (Apache-2.0), Modell TontaubeV1.1-Turbo unter der [Tontaube Community Model License 1.0](https://huggingface.co/TontaubeAI/TontaubeV1.1-Turbo/blob/991eeb789f666d2ccb58e3a0f8175fc52f255874/LICENSE), gewerbliche Nutzung frei bis 200.000 EUR Umsatz, darüber kommerzielle Lizenz; gehosteter Sprachgenerierungsdienst immer kommerzielle Lizenz; gewerbliche Nutzer nennen „Powered by TontaubeV1“. „Tontaube“ nicht als Produkt- oder Markenname verwenden. Erzeugte Audiodateien: Rechte am Manuskript bleiben beim Autor, nicht als Trainingsmaterial weitergeben, als KI-Stimme kennzeichnen, keine Stimmnachahmung realer Personen.
