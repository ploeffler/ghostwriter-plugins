# Hörbuch

[English](README.en.md) · Deutsch

Plugin **hoerbuch** (Q126, [GhostWriter#1007](https://github.com/ploeffler/GhostWriter/issues/1007)): ein Kapitel oder ausgewählte Abschnitte eines Buchs vorlesen lassen. Der Lesetext wird aus dem Manuskript gebaut und gegen das Manuskript geprüft, jeder Abschnitt einzeln vertont, ein zweiter Lauf nimmt fertige Abschnitte wieder auf, am Ende stehen WAV und MP3 des Kapitels sowie Messwerte und Lizenzangaben.

Gearbeitet wird auf dem Rechner, auf dem die Engine läuft – im Buch-Repository ist das der Actions-Rechner. Das Plugin lädt **keine** Modellgewichte und bündelt **keine** Stimmdateien; es spricht die laufende Engine über HTTP an.

## Fähigkeitsstufen

| Stufe | Was geht | Voraussetzung |
|---|---|---|
| Nur Chat | Anleitung, Reihenfolge, Grenzen, Prüfliste für die Hörkontrolle | nichts |
| Mit Skriptumgebung | Lesetext mit Wortvergleich, Vertonung, Wiederaufnahme, Kapiteldateien, Metadaten | Python, `pyyaml`; für MP3 `ffmpeg` |
| Mit Engine | die Vertonung selbst | Engine `craitech/tontaube` auf festem Commit, CPU genügt |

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
```

Die Skripte liegen im Buch unter `.ghostwriter/plugins/hoerbuch/scripts/`. Einzelheiten, Grenzen und der Ablauf stehen in [`ANLEITUNG.md`](ANLEITUNG.md).

## Daten im Buch

`exports/hoerbuch/<kapitel>/`: Lesetext, Abschnittsverzeichnis, Messwerte und `hoerbuch.yml` mit Kapitel, Titel, Tag, Modell, Revisionen, Stimme, Engine-Stand, Abschnitten und Vollständigkeit. Audio liegt nie im Repository, sondern als Anhang der Veröffentlichung. Das Manuskript wird nur gelesen.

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
- Der Wortvergleich prüft Wörter und Reihenfolge, nicht Aussprache oder Betonung. Die Hörkontrolle bleibt beim Menschen.
