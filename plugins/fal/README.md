# fal

[English](README.en.md) · Deutsch

Arbeitsregeln und Stolpersteine für Medien mit fal.ai: Bilder, Figuren, Training und Videos. Das Plugin ist eine **reine Anleitung** (`kinds: [instructions]`); es baut keinen eigenen Anbieterzugang und hält keinen Schlüssel. Aufträge laufen über die Medien-Warteschlange des Kerns (fal.ai, GhostWriter#701) mit Schlüssel und Budget des Eigentümers.

## Was das Plugin mitbringt

- **Anleitung für Assistenten** (`ANLEITUNG.md`): Einrichtung, Training und Dateien, Assets und Characters, Modellwahl, Szenen, Arbeitsregeln und Prüfliste.
- **Keine Skripte, keine eigenen Daten, kein Netzwerkzugriff.** Das Plugin ändert nichts am Manuskript und rechnet nicht ab.

## Einschalten

```yaml
# ghostwriter.yml
plugins:
  fal: {}
```

Befehl: **fal** (Kürzel FA).

## Einrichtung in Kürze

- Cloud-Umgebung wählen und die Hosts freigeben: `*.fal.ai`, `*.fal.media`, `fal.run`, `queue.fal.run`.
- Secret beim Eigentümer eintragen: Kopfzeile `Authorization`, Präfix `Key`, Wert `<id>:<geheimnis>`.
- Neue oder geänderte Secrets greifen erst in einer **neuen** Sitzung.
- Einzelheiten: `docs/DIENSTE-NUTZEN.md` im Kern (#803), Hostliste (#958).

## Stolpersteine (Auszug)

- Ein Training ohne hochgeladene ZIP-Datei scheitert mit **422** (`images_data_url` ist `null`).
- LoRA-Dateien (`.safetensors`) sind kein Asset-Typ; Trainings stehen nur unter „Requests“. URL und `request_id` selbst festhalten.
- Characters haben bis zu 20 Referenzbilder und einen `@`-Namen; Altersstufen als eigene Characters anlegen.
- Eine LoRA hält eine Figur fest; Referenzbild-Modelle halten mehrere Figuren konsistent.
- fal hat keine Szenen- oder Storyboard-Funktion; Szenen als nummerierte Untersammlung mit Prompts abbilden.
- Vor jedem Generieren Kosten nennen und die Freigabe einholen.

## Beobachtungen

Preise und Grenzen (z. B. ca. 0,08 USD je Bild, 20 Referenzbilder) sind Beobachtungen vom 28.11.2026 und vor dem Gebrauch auf den fal-Seiten zu bestätigen. Rechte an Ergebnissen: #832.

## Prüfen

```
python scripts/run_tests.py --plugin fal
```
