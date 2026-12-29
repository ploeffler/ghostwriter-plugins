# Verlag und Agentur — Anleitung

Das Paket für Verlag und Agentur aus dem **freigegebenen** Buchstand: **Exposé**, **Synopsis**, **Leseprobe**,
**Anschreiben je Empfänger** und **Autorenvita**, dazu auf Wunsch eine **Liste der Angeschriebenen**. Der Assistent
entwirft, der Autor gibt frei. Herkunft: ploeffler/GhostWriter#651 (Q602).

## Grundregeln

- Quelle ist nur, was im Buch **freigegeben** ist. Nicht freigegebene Abschnitte kommen nie in Exposé, Synopsis oder
  Leseprobe; der Assistent nennt sie.
- **Nichts erfinden:** Vergleichstitel nur aus den Einstellungen, Angaben zur Person nur vom Autor, nichts zum
  Programm eines Verlags ohne Beleg und Bestätigung des Autors. Fehlt etwas, fragt der Assistent.
- Der Assistent ändert das Manuskript nie. Entwürfe liegen unter `plugins/verlag/entwuerfe/`, Ausgaben unter `exports/verlag/`.
- Kein Versand. Das Plugin verschickt nichts und hat keinen Netzzugriff; der Autor sendet selbst.
- Marker wie `[PLATZHALTER-ANEKDOTE]` oder `[QUELLE PRÜFEN]` im freigegebenen Text meldet `stand`; vor dem Versand klären.

## Einstellungen

`ghostwriter.yml` → `plugins.verlag`:

```yaml
plugins:
  verlag:
    autor: ""                  # leer = project.author
    genre: historischer Roman
    vergleichstitel:
      - { titel: "Beispieltitel", autor: "Anna Muster", jahr: 2022, verlag: "Beispiel Verlag", bezug: "ähnlicher Schauplatz" }
    vita: ""                   # eigener Text; leer = der Assistent fragt und entwirft
    kontakt: { name: "", adresse: "", email: "", telefon: "", web: "https://…" }
    leseprobe_seiten: 30       # Normseiten
    normseite_zeichen: 1800
```

## Ablauf

1. **Stand:** `python .ghostwriter/plugins/verlag/scripts/verlag.py stand` nennt Titel, Autor, Genre, Umfang
   (Wörter, Normseiten), freigegebene und offene Abschnitte und Marker. Offene Lücken (Genre, Zielgruppe, Kontakt)
   fragt der Assistent beim Autor ab.
2. **Entwürfe:** Der Assistent legt `plugins/verlag/entwuerfe/expose.md`, `synopsis.md`, `vita.md` aus den Vorlagen
   unter `templates/` an und füllt sie aus den freigegebenen Abschnitten (Exposé 1–2 Seiten, Synopsis mit Ende
   1–3 Seiten, Vita 3–6 Sätze). Das Buchprofil und freigegebene Texte sind die einzigen Quellen.
3. **Freigabe durch den Autor:** Erst auf ausdrückliches „freigegeben“ des Autors trägt der Assistent sie ein:
   `verlag.py freigabe expose --von "Name"`. Die Freigabe gilt für den Manuskriptstand von diesem Zeitpunkt;
   `verlag.py dokumente` zeigt je Art `fehlt`, `entwurf`, `freigegeben` oder `veraltet` (Text hat sich seither geändert).
   Zurücknehmen mit `--zurueck`. Ein veralteter Entwurf wird neu geprüft und neu freigegeben, nie stillschweigend weiterverwendet.
4. **Leseprobe:** `verlag.py leseprobe [--seiten N | --kapitel 1,2] [--ref <bibliothek-pfad>]` schreibt aus den
   freigegebenen Abschnitten den Auftrag `exports/verlag/leseprobe-auftrag.yml` für den Auszug des Kerns
   (`build_edition.py <bibliothek> --excerpt …`, Art `excerpt`, PDF und DOCX im Buchsatz). Der Autor wählt: die ersten N
   Normseiten oder bestimmte Kapitel; endet die Probe mitten im Kapitel, sagt das Skript es. Den Auftrag legt der Autor
   bzw. die Sitzung als `jobs/request-NNN.yml` ab; `--ref` ist der Buchordner, wie ihn der Kern erwartet (Vorgabe `.`).
5. **Anschreiben je Empfänger:** `verlag.py anschreiben --empfaenger "Beispiel Verlag" --art verlag|agentur`
   füllt die Vorlage aus Buchprofil und Einstellungen und schreibt `exports/verlag/anschreiben-<empfaenger>.md`.
   Fehlende Angaben bleiben als `{{platzhalter}}` stehen; die spitzen Klammern `<…>` sind der persönliche Absatz
   (Warum dieses Programm?), den der Assistent mit dem Autor schreibt, nur mit belegten Angaben. Kein Versand ohne
   Bestätigung des Autors.
6. **Ausgabe:** Die Entwürfe sind Markdown. Als **Doc** legt sie der Assistent an, wo ein Doc-Werkzeug da ist; **DOCX** und
   **PDF** erzeugt er mit den Dokument-Werkzeugen des Chats (z. B. aus dem Markdown); die Leseprobe setzt der Kern im
   Buchsatz. Der Autor liest jede Ausgabe vor dem Versand selbst gegen.
7. **Liste der Angeschriebenen (optional):** `verlag.py liste add --empfaenger "Beispiel Verlag" --art verlag --datum 2026-12-29 [--kanal E-Mail]`,
   `liste antwort --empfaenger … --antwort absage|interesse|material-angefordert|zusage|offen [--datum …] [--notiz …]`,
   `liste list`. Die Liste steht in `plugins/verlag/liste.yml`; ein Empfänger kommt nur einmal vor.

## Befehl

**Verlagspaket** (VP): Stand zeigen, fehlende Angaben erfragen, Entwürfe anlegen, zur Freigabe vorlegen.

## Plattformprüfung (ab 0.2.0)

Prüft Buch und gebaute Dateien einer Auflage gegen KDP, Tolino Media, BoD und epubli: Seitenformat, Beschnitt, Umschlag mit Rücken,
Schriften, Bildauflösung, EPUB, Metadaten und ISBN. Ergebnis je Plattform „passt“ oder „anpassen“ mit Grund; nichts wird hochgeladen
oder geändert. Plattformen und Dateien stehen in `plugins/verlag/pruefung.yml`; die Vorgaben liegen als Daten mit Quelle und Prüfdatum
in `vorgaben/`. Solange eine Vorgabe `status: ungeprueft` trägt, sind alle Befunde nur Hinweise. Aufruf und Felder:
[pruefungen/README.md](pruefungen/README.md); Herkunft: ploeffler/GhostWriter#655.
