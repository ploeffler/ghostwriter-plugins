# Leserunde

Dieses Plugin führt Testleser-Runden. Es gehört zu einem Checkout aus dem Kern (`checkouts.yml`) und fragt Testleser nach Abbruchstelle, unklaren Figuren oder Stellen, Überraschungen und Änderungswünschen. Aus den Antworten entstehen Befunde mit der Quelle „Testleser“; die Hinweisdurchsicht des Kerns nimmt sie auf. Der Checkout, seine Sperre und das Einchecken bleiben im Kern.

## Ablauf

1. **Checkout im Kern anlegen** (falls noch nicht geschehen):

   ```
   python3 scripts/checkout.py . start --chapters 3-5 --reader "Anna" --out /tmp/leserunde
   ```

   Die Kennung (`GW-…`) und der Leser stehen danach in `checkouts.yml`.

2. **Leserunde und Fragebogen anlegen:**

   ```
   python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . start GW-7F3A
   ```

   Optional mit einer zusätzlichen Frage:

   ```
   python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . start GW-7F3A \
     --question "Welche Szene würdest du streichen?"
   ```

   Der Fragebogen liegt unter `plugins/leserunde/runden/GW-7F3A-fragebogen.md`. Er enthält die Fragen, die Kapitelbewertung und einen YAML-Antwortblock. Die Runde steht unter `plugins/leserunde/runden/GW-7F3A.yml`.

3. **Fragebogen an den Testleser geben.** Der Leser füllt nur den YAML-Block aus. Nichts im Manuskript ändern; die Antworten werden erst beim Einlesen zu Befunden.

4. **Antworten einlesen:**

   ```
   python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . antwort GW-7F3A /pfad/antworten.yml
   ```

   Die Datei darf `.yml`, `.yaml`, `.json` oder die ausgefüllte `.md` sein. Danach steht die Runde auf `zurueck`, und `editorial/testleser-GW-7F3A.yml` enthält die Befunde. Sie tragen `quelle: Testleser <Leser> (<checkout>)`; die Hinweisdurchsicht sammelt sie mit `python3 scripts/hinweise.py collect`.

5. **Über alle Leser auswerten:**

   ```
   python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . auswertung
   python3 .ghostwriter/plugins/leserunde/scripts/leserunde.py . auswertung --json
   ```

   Die Auswertung nennt Abbruchstellen mit Mehrheiten, Kapitelbewertungen mit Durchschnitt und Zahl der Leser, häufige Stellen und Zitate. Sie ändert nichts.

## Antwortformat

Der YAML-Block hat die Fragen-IDs als Schlüssel, dazu `ratings` und `quotes`:

```yaml
stop: "Kapitel 4, Mitte"
unclear: "Die Figur der Schwester"
surprise: "Der Zeitsprung am Ende"
change: "Weniger Rückblenden"
ratings:
  ch-01: 2
  ch-02: 4
quotes:
  - chapter: ch-02
    section: sec-08
    text: "Hier habe ich den Faden verloren."
```

`ratings` gilt je Kapitel, 1 (sehr gut) bis 5 (schlecht). `quotes` nimmt Kapitel und, wenn bekannt, einen Abschnitt; ohne Abschnitt wird der erste Abschnitt des Kapitels verwendet. Ein Zitat ist eine Beobachtung, kein automatischer Änderungsvorschlag.

## Befunde und Grenzen

- Befunde sind Vorschläge zur Prüfung; sie werden nie automatisch übernommen. Der Autor entscheidet in der Hinweisdurchsicht.
- Das Plugin ändert keine Manuskriptdatei, keinen Checkout und keine Freigabe. Es liest `checkouts.yml` und schreibt nur unter `plugins/leserunde/` und `editorial/testleser-*.yml`.
- Kein Netz, keine externen Dienste, keine Weitergabe von Manuskripttext.
- Der Checkout wird nie automatisch beendet; das bleibt `python3 scripts/checkout.py . end …`.
- Die Prüfung `checks/leserunde.py` meldet fehlende Checkouts, unbekannte Kapitel, ungültige Bewertungen und Antworten ohne Befunddatei.
