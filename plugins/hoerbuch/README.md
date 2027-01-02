# Hörbuch

[English](README.en.md) · Deutsch

Plugin **hoerbuch** (Q126, [GhostWriter#1007](https://github.com/ploeffler/GhostWriter/issues/1007); Aussprache und Freigabe: [#653](https://github.com/ploeffler/GhostWriter/issues/653), Q614; Stimmen je Figur und weitere Sprachdienste: Q615): ein Kapitel oder ausgewählte Abschnitte eines Buchs vorlesen lassen. Der Lesetext wird aus dem Manuskript gebaut und gegen das Manuskript geprüft, die Aussprache von Namen, Orten und Begriffen vorab bestätigt und im Buch gespeichert, jeder Abschnitt einzeln vertont, ein zweiter Lauf nimmt fertige Abschnitte wieder auf, am Ende stehen WAV und MP3 des Kapitels sowie Messwerte, Freigabe je Kapitel und Lizenzangaben. Wörtliche Rede kann auf Wunsch mit einer eigenen Stimme je Figur gesprochen werden; ein einzelner Abschnitt lässt sich neu erzeugen, ohne das Kapitel zu wiederholen.

Gearbeitet wird auf dem Rechner, auf dem die Engine läuft – im Buch-Repository ist das der Actions-Rechner. Das Plugin lädt **keine** Modellgewichte und bündelt **keine** Stimmdateien; es spricht die laufende Engine über HTTP an. Die lokale Engine bleibt die Vorgabe und kostet je Aufruf nichts. Auf Wunsch spricht stattdessen ein anderer Sprachdienst (zuerst ElevenLabs) über den **eigenen Schlüssel des Eigentümers**; dann zeigt der Lauf die Kosten vorher und startet erst nach ausdrücklicher Bestätigung.

## Fähigkeitsstufen

| Stufe | Was geht | Voraussetzung |
|---|---|---|
| Nur Chat | Anleitung, Reihenfolge, Grenzen, Prüfliste für die Hörkontrolle, Aussprache bestätigen | nichts |
| Mit Skriptumgebung | Lesetext mit Wortvergleich, Aussprache, Vertonung, Wiederaufnahme, Kapiteldateien, Metadaten, Freigabe je Kapitel | Python, `pyyaml`; für MP3 `ffmpeg` |
| Mit Engine | die Vertonung selbst | Engine `craitech/tontaube` auf festem Commit, CPU genügt |
| Mit Schlüssel eines Dienstes | Vertonung über einen Anbieter statt der lokalen Engine, Stimmen je Figur | Secret `ELEVENLABS_API_KEY` des Eigentümers, Netzzugang; Kosten je Zeichen |

## Einschalten

```yaml
# ghostwriter.yml
plugins:
  hoerbuch: {}
```

Der Ablauf selbst kommt mit **GhostWriter 2.2.0** ins Buch (`.github/workflows/hoerbuch.yml`). Er wird von Hand gestartet, mit Kapitel und optionalen Abschnitten, und schreibt:

- **Audiodateien** (`abschnitt-NN.wav`, bei vollständigem Kapitel auch `kapitel.wav` und `kapitel.mp3`) als Anhang der Veröffentlichung `hoerbuch-<kapitel>` im Buch-Repository,
- **Lesetext und Metadaten** (`lesetext.txt`, `abschnitte.json`, `messwerte.json`, `hoerbuch.yml`) als Commit unter `exports/hoerbuch/<kapitel>/`.

Befehl im Chat: **Hörbuch** (HB).

## Skripte

```
python scripts/hoerbuch.py prepare  --chapter chapters/<kapitel> --output <ordner>
python scripts/hoerbuch.py check    --chapter chapters/<kapitel>
python scripts/hoerbuch.py run      --chapter chapters/<kapitel> --output <ordner> --engine http://127.0.0.1:8080 \
                                    --deadline-seconds 18000 --engine-ref <commit> --tag hoerbuch-<kapitel>
python scripts/hoerbuch.py assemble --output <ordner>
python scripts/hoerbuch.py aussprache --buch . --chapter chapters/<kapitel> --offen
python scripts/hoerbuch.py aussprache --buch . --setzen "Moira" --sprech "Moi-ra" --von <Name>
python scripts/hoerbuch.py freigabe --chapter chapters/<kapitel> --buch . --setzen --von <Name>
python scripts/hoerbuch.py freigabe --chapter chapters/<kapitel> --buch .
python scripts/hoerbuch.py stimmen   --buch . --dienst lokal --setzen "Moira" --stimme <Stimme> --von <Name>
python scripts/hoerbuch.py stimmen   --buch . --dienst elevenlabs --liste
python scripts/hoerbuch.py kosten    --chapter chapters/<kapitel> --buch . --dienst elevenlabs
```

Die Skripte liegen im Buch unter `.ghostwriter/plugins/hoerbuch/scripts/`. Einzelheiten, Grenzen und der Ablauf stehen in [`ANLEITUNG.md`](ANLEITUNG.md).

## Aussprache und Freigabe je Kapitel

Namen, Orte und Begriffe aus der Begriffsliste spricht die Engine sonst falsch aus. Deshalb steht die Sprechweise **vor** der Vertonung fest und liegt im Buch:

- **Vorschläge** kommen aus dem Buch selbst: Begriffsliste `translation/terms.yml` ([#75](https://github.com/ploeffler/GhostWriter/issues/75), Arten Name, Ort, Fachbegriff), Figuren aus `ghostwriter.yml` und Orte aus `story/places.yml` samt anderen Bezeichnungen.
- **Bestätigt** wird je Begriff mit `aussprache --setzen "<Begriff>" --sprech "<Sprechweise>"`; das schreibt `exports/hoerbuch/aussprache.yml` mit Name und Datum. Die Sprechweise ist eine Schreibweise für die Engine („Moi-ra“), keine Lautschrift.
- **Eingesetzt** wird sie im Lesetext: ein Durchgang, längster Begriff zuerst, nur ganze Wörter, Groß- und Kleinschreibung egal. Der Wortvergleich läuft **vorher** gegen das Manuskript; er prüft weiter Wörter und Reihenfolge, nicht die Sprechweise.
- **Offen** bleibt, was im Kapitel steht und keine Sprechweise hat: Der Lauf meldet es als Warnung und schreibt es in die Metadaten (`aussprache.offen`), die Freigabe verweigert es.
- **Freigabe je Kapitel:** Nach der Hörkontrolle gibt der Autor das Kapitel mit `freigabe --setzen --von <Name>` frei; das schreibt `exports/hoerbuch/<kapitel>/freigabe.yml`. Freigeben lässt sich nur ein vollständig vertontes Kapitel mit bestätigter Aussprache. Ändert sich der Lesetext danach, gilt die Freigabe als **veraltet** und muss neu erteilt werden.

Der Ablauf im Kern übergibt dem Plugin nichts Neues: Er liest `exports/hoerbuch/aussprache.yml` aus dem Buch, in dem er läuft. Damit die Aussprache im Actions-Lauf ankommt, muss sie auf dem Branch committet sein, auf dem der Lauf startet.

## Stimmen je Figur (Dialoge)

Wörtliche Rede kann eine eigene Stimme bekommen. Die Zuordnung steht im Buch, nicht im Plugin, und ist **optional**:

- `exports/hoerbuch/stimmen.yml` nennt `dialoge: true` oder `false` (Vorgabe `false`), die Stimme des Erzählers und je Figur eine Stimme – getrennt nach Dienst (`lokal`, `elevenlabs`). Geschrieben wird die Datei mit `stimmen --setzen "<Figur>" --stimme "<Stimme>"`; `stimmen --entfernen` nimmt einen Eintrag zurück, `stimmen` ohne weitere Angabe zeigt den Stand.
- Zugeordnet wird nur, was der Text **ausdrücklich** zuschreibt: eine Figur aus `stimmen.yml` in der Nähe einer Sprechweise des Sagens (sagte, fragte, flüsterte …), vor oder hinter der wörtlichen Rede. Genannt **mehrere** Figuren oder keine, spricht der Erzähler, und die Stelle steht als Warnung im Lauf und als `sprecher.unklar` in `hoerbuch.yml` (Abschnitt, Absatz, Grund). Geraten wird nichts.
- Anführungszeichen (`„…“`, `»…«`, `"…"`) werden nicht mitgesprochen. Fehlt das Gegenstück, gilt der Rest als Erzähltext und wird gemeldet.
- Jeder Sprechwechsel ist ein eigener Auftrag an den Dienst (0,15 s Pause dazwischen). Die Prüfsumme eines Abschnitts deckt Sprecher und Stimmen ab: Ändert sich eine Stimme, wird der Abschnitt neu vertont, und eine Freigabe gilt als veraltet.

## Weiterer Sprachdienst: Kosten vor dem Lauf

Die lokale Engine bleibt die Vorgabe (`--dienst lokal`). `--dienst elevenlabs` spricht über den Schlüssel des Eigentümers:

- **Schlüssel:** nur aus der Umgebung (`ELEVENLABS_API_KEY`, als Secret eingetragen). Er steht ausschließlich im Kopf der Anfrage, nie in einer Datei, einer Ausgabe oder einem Protokoll; fehlt er, sagt der Lauf das und nennt den Namen des Secrets.
- **Kosten vor dem Lauf (nach [#66](https://github.com/ploeffler/GhostWriter/issues/66)):** `kosten` zeigt Abschnitte, Zeichen, was neu gesprochen wird und den Preis. Den Preis erfindet das Plugin nicht: Er steht im Buch in `exports/hoerbuch/preise.yml` mit Quelle und Prüfdatum. Fehlt der Eintrag, steht dort „kein Preis hinterlegt“ – ohne Zahl.
- **Bestätigung:** `run` zeigt denselben Plan und gibt die Marke aus; gesprochen wird erst mit `--kosten-bestaetigt <marke>`. Ohne oder mit falscher Marke endet der Lauf mit Rückgabe 3 und ohne einen einzigen Auftrag an den Dienst. Die Marke gilt für genau diesen Plan: ändert sich Text, Stimme, Preis oder Abschnittsauswahl, ist sie neu.
- **Schnittstelle (offizielle Dokumentation, geprüft am 02.01.2027):** `POST https://api.elevenlabs.io/v1/text-to-speech/<voice_id>?output_format=pcm_24000`, Kopfzeilen `xi-api-key` und `Content-Type: application/json`, Körper `{"text": …, "model_id": …}`, Antwort rohes PCM (16 Bit, Little Endian, mono, 24 kHz). Stimmen listet `GET /v1/voices` (`stimmen --liste`). `language_code` wird nicht mitgeschickt, weil die Dokumentation es für `eleven_multilingual_v2` ausschließt. Quellen: [Create speech](https://elevenlabs.io/docs/api-reference/text-to-speech/convert), [List voices](https://elevenlabs.io/docs/api-reference/voices/search).
- **Kein erfundener Preis, keine erfundene Stimme:** Eine Stimmen-ID kommt aus `stimmen.yml` oder aus `--voice`; das Plugin kennt keine Anbieter-IDs auswendig.

## Einzelne Stellen neu erzeugen

`run --neu <nummer>` vertont die genannten Abschnitte neu, auch wenn eine passende Datei liegt; alle anderen werden weiterhin wiederverwendet. `--section <datei> --neu <nummer>` erzeugt genau eine Stelle. Ohne `--neu` gilt die Wiederaufnahme über die Prüfsumme im WAV-Kommentar; sie deckt seit 0.3.0 auch Dienst, Stimme und Dienstmodell ab. Ein Wechsel des Dienstes, der Stimme oder des Modells erzeugt die Abschnitte also neu, statt fertige Dateien eines anderen Dienstes zu übernehmen. Abschnitte aus 0.2.0 (lokale Engine, Stimme `Juri`) bleiben mit denselben Einstellungen gültig.

`--dialog true|false` überstimmt `dialoge` aus `stimmen.yml` für diesen Lauf; ohne Angabe gilt das Buch.

## Daten im Buch

`exports/hoerbuch/<kapitel>/`: Lesetext, Abschnittsverzeichnis, Messwerte und `hoerbuch.yml` mit Kapitel, Titel, Tag, Stand des Lesetexts, Dienst, Modell, Revisionen, Stimme, Engine-Stand, Abschnitten, Vollständigkeit, Sprecher und unklaren Stellen, Kosten, angewandter und offener Aussprache sowie dem Stand der Freigabe. Dazu `exports/hoerbuch/aussprache.yml` (bestätigte Sprechweisen), `exports/hoerbuch/stimmen.yml` (Stimmen je Figur und Dialogeinstellung), `exports/hoerbuch/preise.yml` (Preis je 1000 Zeichen mit Quelle und Prüfdatum, nur für bezahlte Dienste) und `exports/hoerbuch/<kapitel>/freigabe.yml` (Freigabe des Kapitels). Audio liegt nie im Repository, sondern als Anhang der Veröffentlichung. Das Manuskript wird nur gelesen.

## Lizenz und Quellen (A25)

- **Engine:** [craitech/tontaube](https://github.com/craitech/tontaube), Apache-2.0, fest auf Commit `32e683d6b06ed81b0fcbb225eb2f19659da8476b` (v1.4.0). Das Plugin gibt keinen Engine-Code weiter und ruft nur die HTTP-Schnittstelle auf.
- **Modell:** TontaubeV1.1-Turbo, [Tontaube Community Model License 1.0](https://huggingface.co/TontaubeAI/TontaubeV1.1-Turbo/blob/991eeb789f666d2ccb58e3a0f8175fc52f255874/LICENSE) – **keine** Open-Source-Lizenz. Nicht gewerbliche und Forschungsnutzung ist frei; gewerbliche Nutzung ist bis **200.000 EUR** konsolidiertem Bruttoumsatz frei, darüber ist eine kommerzielle Lizenz nötig (30 Tage Übergang). Wer Sprachgenerierung als gehosteten Dienst anbietet, braucht unabhängig vom Umsatz eine kommerzielle Lizenz. Gewerbliche Nutzer nennen **„Powered by TontaubeV1“**.
- **Feste Revisionen:** Turbo `991eeb789f666d2ccb58e3a0f8175fc52f255874`, Decoder/48-kHz-Upsampler TontaubeV1.1-Flash `7f320ee371f27742afff24ad5216e28287ea5b50` (Apache-2.0). Beide stehen so in `hoerbuch.yml` und in den erzeugten Metadaten. Die Gewichte werden zur Laufzeit von Hugging Face geladen; das Plugin prüft die Prüfsummenlisten der Anbieter (`cpu/export.json`, `SHA256SUMS`) nicht selbst nach, der Ablauf im Kern hält die Revisionen fest.
- **Drittkomponenten:** Qwen3-1.7B (Apache-2.0, im Codebook), VibeVoice (MIT), DualCodec-Codebook-Tabellen (MIT), AP-BWE (MIT), ClearerVoice MossFormer2_SR (Apache-2.0). Hinweise stehen in `NOTICE`/`THIRD_PARTY_NOTICES` der Engine und in `THIRD_PARTY_NOTICES.md` des Modells.
- **Stimme „Juri“:** mitgelieferte synthetische Referenz, MIT-lizenziert (Cremer & Cremer Technologies UG). Keine reale Person benannt.
- **Erzeugte Audiodateien:** Die Lizenz erhebt kein Eigentum an den Ausgaben; Rechte am Manuskript und an Sprechertexten bleiben beim Autor. Ausgaben nicht als Trainingsmaterial für Sprach-, Stimmumwandlungs- oder Dubbing-Modelle weitergeben, keine Nachahmung realer Personen. Hörbücher auf Vertriebsplattformen verlangen meist die Kennzeichnung **KI-Stimme** – keine Lizenzauflage, sondern Plattformrecht.

## Grenzen

- Ein Kapitel je Lauf, nie das ganze Buch; Laufzeitgrenze und Teil-Läufe statt Endlosschleife.
- Kein Audio im Repository; Veröffentlichung bleibt im Buch-Repository und damit privat, solange das Repository privat ist.
- Keine Gewichte, keine Stimmdateien, kein Engine-Code im Plugin- oder Buch-Repository.
- Das Plugin erwartet 16-Bit-PCM der Engine (was sie liefert); ein anderes Format bricht ab, statt unbrauchbares Audio zu fügen.
- Dialoge werden nur bei ausdrücklicher Zuschreibung zugeordnet; alles andere spricht der Erzähler und steht als unklar in den Metadaten. Die Erkennung liest den Text, sie versteht ihn nicht.
- Ein bezahlter Dienst läuft nur mit dem Schlüssel des Eigentümers und nur nach bestätigtem Plan. Das Plugin kennt keinen Anbieterpreis und rechnet nicht ab; es schätzt aus dem hinterlegten Preis und der Zeichenzahl.
- Der Wortvergleich prüft Wörter und Reihenfolge, nicht Betonung oder Klang. Die Aussprache setzt die bestätigte Sprechweise ein; ob sie richtig klingt, zeigt erst die Hörkontrolle. Die bleibt beim Menschen.
- Die Freigabe je Kapitel ist eine Feststellung im Buch, keine Sperre: Sie verhindert weder einen neuen Lauf noch das Anhängen an die Veröffentlichung. Was freigegeben ist, steht in `hoerbuch.yml` (`freigabe.status`).
