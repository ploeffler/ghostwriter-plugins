# fal

Dieses Plugin sammelt die Arbeitsregeln und Stolpersteine für Medien mit fal.ai: Bilder, Figuren, Training und Videos. Es baut **keinen eigenen Anbieterzugang**, hält keinen Schlüssel und rechnet nicht ab. Aufträge laufen über die Medien-Warteschlange des Kerns (fal.ai, GhostWriter#701) mit dem Schlüssel und Budget des Eigentümers.

Die Angaben sind Erfahrungen aus einer Arbeitssitzung am 28.11.2026 (GhostWriter 1.6.3). Preise, Grenzen und Funktionen vor dem Gebrauch auf den fal-Seiten prüfen; keine Werte aus dem Gedächtnis übernehmen. Ohne Buch- und Figurennamen, ohne Schlüssel.

## Regeln, die immer gelten

- **Kein bezahlter Aufruf ohne ausdrückliche Bestätigung im Chat.** Vor jedem Generieren Kosten nennen: Modell, Anzahl der Aufrufe, Preis je Aufruf, Summe. Ohne bestätigte Summe nicht senden.
- **Vorbereiten, lesen und prüfen ist ohne Rückfrage erlaubt.** Alles Kostenpflichtige und jedes Löschen braucht eine ausdrückliche Bestätigung.
- **Nichts nachbauen, was schon existiert.** Zuerst vorhandene Characters, Sammlungen, Trainings und Ergebnisse prüfen.
- **Keine Schlüssel im Chat, im Manuskript oder im Repository.** Der Schlüssel liegt beim Eigentümer und geht nur an die beim Secret eingetragenen Hosts.
- **Keine Buch- und Figurennamen und keine Manuskripttexte an fal geben**, wenn sie für den Auftrag nicht nötig sind.
- **Ein gesendeter Auftrag wird nie ein zweites Mal gesendet.** `request_id` sofort sichern und das Ergebnis abholen; ein Fehler löst kein neues, bezahltes Senden aus.
- **Beobachtete Preise und Grenzen sind keine Zusage.** Datum nennen und vor Gebrauch auf den fal-Seiten bestätigen.

## Benutzer: Einrichtung

- Ohne gewählte Cloud-Umgebung gibt es keine Netzfreigaben. Nötig sind `*.fal.ai`, `*.fal.media`, `fal.run` und `queue.fal.run`.
- Ein Umgebungs-Secret geht nur an die beim Secret eingetragenen Hosts. Kopfzeile `Authorization`, Präfix `Key`, Wert `<id>:<geheimnis>`.
- Neue oder geänderte Secrets greifen erst in einer **neuen** Sitzung. Nach einer Änderung sofort sagen und die Sitzung neu starten; nicht wiederholt 401 probieren.
- Der Kern führt Medienaufträge über die Warteschlange (`queue.fal.run`) aus. Schlüssel und Budget bleiben beim Eigentümer. Einzelheiten: `docs/DIENSTE-NUTZEN.md` (#803) und Hostliste (#958).

## Training und Dateien

- Ein Playground-Lauf ohne fertig hochgeladene ZIP-Datei scheitert mit **422** (`images_data_url` ist `null`). Erst hochladen, dann starten.
- LoRA-Dateien (`.safetensors`) sind **kein Asset-Typ** und erscheinen nicht unter fal.ai/assets. Trainings stehen nur unter „Requests“; die Dateien liegen ohne Ordner auf `fal.media`.
- Deshalb URL und `request_id` jedes Trainings selbst festhalten, bevor die Sitzung endet.
- Vor dem Training prüfen: Bilderzahl, Format, Rechte und die Kernregeln zu Minderjährigen und Referenzfreigaben.

## Assets und Characters

- Assets lassen sich in Sammlungen und Untersammlungen ordnen. Namen so wählen, dass sie ohne Buchkontext verständlich sind.
- Characters (Entities) haben bis zu **20 Referenzbilder** und einen `@`-Namen, mit dem sie im Prompt angesprochen werden. Die Zuordnung im Buch führt #801.
- **Altersstufen als eigene Characters** anlegen; gemischte Referenzbilder verschiedener Alter vermischen die Gesichter.
- Referenzbilder sind Freigaben: nur Bilder mit Status `referenz` verwenden (Kernregel #417).

## Modellwahl für gleichbleibendes Aussehen

- Eine LoRA hält nur die **eine** trainierte Figur fest.
- Referenzbild-Modelle (z. B. Nano Banana 2 Edit, beobachtet ca. 0,08 USD je Bild am 28.11.2026) halten **mehrere** Figuren gleichzeitig konsistent.
- Der Bildstil folgt den Referenzbildern. Stil also über die Auswahl der Referenzen steuern, nicht über den Prompt allein.
- Vor einem Modellwechsel Kosten und Grenzen nennen und bestätigen lassen.

## Szenen

- fal hat **keine Szenen- oder Storyboard-Funktion**. Szenen bildet man als nummerierte Untersammlung mit vorbereiteten Prompts ab (Anschluss an den Schnittplan: #802).
- Erst die Struktur anlegen (Sammlung, Nummer, Prompt), dann auf Freigabe rendern.

## Arbeitsweise des Assistenten

- **Vor jedem Generieren** Modell, Anzahl, Preis je Aufruf und Summe nennen und die Freigabe einholen.
- **Strukturen vorbereiten, ohne zu rendern:** Szenen, Prompts und Characters anlegen, dann erst auf Freigabe erzeugen.
- **Vorhandenes prüfen statt neu bauen:** Characters, Sammlungen, Trainings und Ergebnisse zuerst ansehen.
- **Klare Grenze:** vorbereiten, lesen und prüfen ohne Rückfrage; kostenpflichtige Aufrufe und Löschen nur mit ausdrücklicher Bestätigung.
- **Wartet der Thread auf eine Eingabe:** im Thread antworten und die erwartete Antwort nennen (oder als Auswahl anbieten). Nicht den Knopf „Pull Request erstellen“ der Oberfläche als Ersatz drücken.
- **In einer Bibliothek** gilt für Pull Requests: `ghostwriter/buch/<slug>` → `buch/<slug>`, **nie** nach `main`. Das vor jeder Arbeit auf einem Buch-Branch sagen.
- **Nach einem Fehler nicht blind wiederholen:** Ursache nennen (z. B. 401 nach einer Secret-Änderung, 422 ohne ZIP), dann den nächsten Schritt.

## Prüfliste vor dem ersten bezahlten Aufruf

- [ ] Modell, Anzahl, Preis je Aufruf und Summe genannt und bestätigt.
- [ ] Vorhandene Characters, Sammlungen, Trainings und Ergebnisse geprüft.
- [ ] Referenzbilder freigegeben, Altersstufen getrennt.
- [ ] Schlüssel nicht im Chat oder Repository; Hosts freigegeben; Secret in dieser Sitzung gültig.
- [ ] Ablage für `request_id` und Abholweg geklärt; kein zweites Senden bei einem Fehler.

## Grenzen

- Das Plugin baut keinen eigenen Anbieterzugang, keinen Schlüssel und keine eigene Abrechnung; Budget und Kosten bleiben beim Kern.
- Rechte an Ergebnissen werden nicht zugesichert; Stand und offene Fragen stehen in #832.
- Preise und Grenzen sind Beobachtungen vom 28.11.2026 und vor Gebrauch auf den fal-Seiten zu bestätigen.
