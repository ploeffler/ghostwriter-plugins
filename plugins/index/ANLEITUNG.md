# Index — Anleitung

Verzeichnisse am Buchende mit frei wählbaren Spalten und Verweisen auf die Textstellen: Pflanzenschutzmittel, Orte, Rezepte, Stichwörter. Das Plugin ist themenneutral; die Spalten und die Daten gehören dem Buch.

Herkunft: ploeffler/GhostWriter#1825 (Anlass: PSM-Index im Gemüse-Ratgeber) und ploeffler/ghostwriter-plugins#30.

## Einstellungen

`ghostwriter.yml` → `plugins.index`:

```yaml
plugins:
  index:
    verzeichnisse:
      - { id: psm, titel: PSM-Index, hinweis: "Registerstand: BAES, vor Druck neu prüfen.", verweise: nummer }
      - { id: orte, titel: Ortsverzeichnis }
    spalten:
      - { verzeichnis: psm, name: Wirkstoff, art: text, breite: 24 }
      - { verzeichnis: psm, name: Handelsname, art: text, breite: 24 }
      - { verzeichnis: psm, name: Stand, art: datum, breite: 16 }
      - { verzeichnis: psm, name: Abschnitt, art: verweis, breite: 26 }
    max_alter_tage: 365
```

- **Verzeichnisse:** mehrere sind erlaubt, auch mehrere derselben Art (etwa PSM-Index und Ortsverzeichnis). `id` ist die Kennung im Datenordner, `titel` die Überschrift im Buch. `verweise: nummer` (Vorgabe) setzt in die Verweis-Spalte nur die Abschnittsnummer („1.4“), `verweise: titel` zusätzlich den Abschnittstitel; in einem schmalen Nachspann ist die kurze Form besser lesbar.
- **Spalten:** in der Reihenfolge der Tabelle; `name` ist zugleich der Schlüssel in den Daten. `art`: `text` (wie geschrieben), `datum` (TT.MM.JJJJ im Buch), `link` (URL wird zum Verweis), `verweis` (füllt das Plugin aus den Indexstellen im Text). `breite` in Prozent, Vorgabe gleichmäßig; das Verhältnis gilt in PDF, EPUB und DOCX. Sehr lange Einzelwörter ohne Trennstelle können in schmalen Spalten über den Rand laufen — dann hilft eine breitere Spalte.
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

Jedes Verzeichnis kommt als **Teil des Nachspanns** ins Buch; die Stelle bestimmt der Autor, nicht das Plugin. Der Eintrag steht in `structure.back_matter` und braucht keine Datei unter `matter/`:

```yaml
structure:
  back_matter:
  - id: mat-psm
    kind: plugin
    plugin: index
    part: psm              # die Kennung des Verzeichnisses aus plugins.index.verzeichnisse
    title: PSM-Index
```

Anlegen: `python scripts/matter.py <buch> add plugin --plugin index --part psm --title "PSM-Index"`. Mehrere Verzeichnisse sind mehrere Einträge; ein Verzeichnis ohne Eintrag erscheint nicht im Buch.

Der Satz-Hook `back_matter` bekommt `part` und setzt nur dieses Verzeichnis, mit Überschrift und Klasse `index`. Teile brauchen weder Abschluss noch Freigabe; ein Fehler im Hook wird zum Hinweis und sperrt die Auflage nicht.

Ist das Plugin eingeschaltet, aber kein Teil eingetragen, ruft der Kern den Hook ohne `part` auf; dann bleiben alle Tabellen wie bisher am Ende des Buchs.

Die Buch-Website zeigt den Nachspann derzeit nicht; das ist ein eigener Auftrag im Kern und hier nicht enthalten.

## Prüfung

`checks/stand.py`, Umfang `project` und `edition`:

- **Fehler:** Indexstelle ohne Eintrag, Verzeichnis ohne Daten, doppelte Eintrags-ID, unbekannte Spaltenart, Spalte zu einem nicht eingetragenen Verzeichnis.
- **Hinweis:** Eintrag ohne Stelle im Text; zu alter Stand (im Umfang `edition` ein Fehler und damit eine Sperre für die Auflage); ein Wort mit 20 oder mehr Zeichen in einer Textspalte — so ein Wort bricht im PDF nicht um und ragt über den Rand (GhostWriter#1864), dann Spalte breiter machen oder im Eintrag kürzen.

Kein Netz, keine Schlüssel: das Plugin liest nur das Buch.
