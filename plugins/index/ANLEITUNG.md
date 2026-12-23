# Index — Anleitung

Verzeichnisse am Buchende mit frei wählbaren Spalten und Verweisen auf die Textstellen: Pflanzenschutzmittel, Orte, Rezepte, Stichwörter. Das Plugin ist themenneutral; die Spalten und die Daten gehören dem Buch.

Herkunft: ploeffler/GhostWriter#1825 (Anlass: PSM-Index im Gemüse-Ratgeber) und ploeffler/ghostwriter-plugins#30.

## Einstellungen

`ghostwriter.yml` → `plugins.index`:

```yaml
plugins:
  index:
    verzeichnisse:
      - { id: psm, titel: PSM-Index, hinweis: "Registerstand: BAES, vor Druck neu prüfen." }
      - { id: orte, titel: Ortsverzeichnis }
    spalten:
      - { verzeichnis: psm, name: Wirkstoff, art: text, breite: 24 }
      - { verzeichnis: psm, name: Handelsname, art: text, breite: 24 }
      - { verzeichnis: psm, name: Stand, art: datum, breite: 16 }
      - { verzeichnis: psm, name: Abschnitt, art: verweis, breite: 26 }
    max_alter_tage: 365
```

- **Verzeichnisse:** mehrere sind erlaubt, auch mehrere derselben Art (etwa PSM-Index und Ortsverzeichnis). `id` ist die Kennung im Datenordner, `titel` die Überschrift im Buch.
- **Spalten:** in der Reihenfolge der Tabelle; `name` ist zugleich der Schlüssel in den Daten. `art`: `text` (wie geschrieben), `datum` (TT.MM.JJJJ im Buch), `link` (URL wird zum Verweis), `verweis` (füllt das Plugin aus den Indexstellen im Text). `breite` in Prozent, Vorgabe gleichmäßig.
- **max_alter_tage:** älterer Stand eines Eintrags verlangt vor der Auflage eine neue Prüfung (Vorgabe 365).

Die Web-App zeigt die Listen als Tabelle (Zeile hinzufügen, entfernen, verschieben).

## Daten

Ein Verzeichnis je Datei: `plugins/index/eintraege/<id>.yml`.

```yaml
stand: 2026-12-01          # Registerstand des ganzen Verzeichnisses (kann je Eintrag überschrieben werden)
eintraege:
  - id: azadirachtin
    titel: Azadirachtin
    stand: 2026-12-01      # optional, gilt sonst der Stand der Datei
    werte:
      Wirkstoff: Azadirachtin
      Handelsname: "NeemAzal-T/S"
      Stand: 2026-12-01
```

`id` ist die Kennung in der Marke, `titel` die alphabetische Sortierung und der Vorgabetext. Die Werte stehen unter dem Spaltennamen. Sortiert wird nach DIN 5007-1 (ä wie a, ß wie ss).

## Marke im Text

Im Manuskript an der Stelle, an der der Eintrag genannt wird:

```
… wirkt gegen den [Kartoffelkäfer]{.baustein name="index/stelle" verzeichnis="psm" eintrag="azadirachtin"}.
```

Der Inhalt der Klammer ist der sichtbare Text; fehlt er, nimmt das Plugin den `titel` des Eintrags. Im PDF, EPUB und DOCX wird daraus ein interner Verweis auf die Tabellenzeile.

## Im Buch

Der Satz-Hook `back_matter` setzt die Tabellen hinter den Inhalt, je Verzeichnis eine Überschrift mit Klasse `index`. Einzelne Spalten werden erst mit dem Kern-Nachspann (ploeffler/GhostWriter#1825) an eine gewählte Stelle im Nachspann gesetzt; bis dahin stehen die Tabellen am Ende.

Die Buch-Website zeigt den Nachspann derzeit nicht; das ist ein eigener Auftrag im Kern und hier nicht enthalten.

## Prüfung

`checks/stand.py`, Umfang `project` und `edition`:

- **Fehler:** Indexstelle ohne Eintrag, Verzeichnis ohne Daten, doppelte Eintrags-ID, unbekannte Spaltenart, Spalte zu einem nicht eingetragenen Verzeichnis.
- **Hinweis:** Eintrag ohne Stelle im Text; zu alter Stand (im Umfang `edition` ein Fehler und damit eine Sperre für die Auflage).

Kein Netz, keine Schlüssel: das Plugin liest nur das Buch.
