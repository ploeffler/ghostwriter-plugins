# Bildnachweis — Anleitung

Urheber und Quellen der verwendeten Bilder am Buchende nennen, wahlweise mit Abbildungsverzeichnis. Das Plugin liest
nur das Buch: die Bildbeschreibungen (`images/…/img-*.yml`), die Abschnitts- und Nachspanndateien und die Freigaben.

Herkunft: ploeffler/ghostwriter-plugins#29 (Rang 2 der Nachspann-Plugins). Die Teile im Nachspann setzt der Kern seit
ploeffler/GhostWriter#1825 an die gewählte Stelle.

## Einstellungen

`ghostwriter.yml` → `plugins.bildnachweis`:

```yaml
plugins:
  bildnachweis:
    hinweis: "Alle Rechte bei den genannten Urhebern."
    fundstelle: true       # Abschnittsnummer und -titel hinter jedem Bild (Vorgabe an)
    ohne_credit: zeigen    # zeigen | auslassen (Vorgabe zeigen)
```

- **hinweis:** ein Satz unter dem Bildnachweis und dem Abbildungsverzeichnis.
- **fundstelle:** `false` lässt die Fundstelle weg; dann stehen nur die Bildunterschriften.
- **ohne_credit:** `zeigen` führt Bilder ohne `credit` im Bildnachweis (eigene Bilder als „Eigenes Bild“, fremde als
  „Urheber fehlt“); `auslassen` lässt sie dort weg. Im Abbildungsverzeichnis stehen sie immer.

## Teile im Nachspann

Das Plugin meldet einen Hook `back_matter` an. Jeder Teil steht in `structure.back_matter` und bestimmt dort seine Stelle:

```yaml
structure:
  back_matter:
    - id: mat-bildnachweis
      kind: plugin
      plugin: bildnachweis
      part: nachweis
      title: Bildnachweis
    - id: mat-abbildungen
      kind: plugin
      plugin: bildnachweis
      part: verzeichnis
      title: Abbildungsverzeichnis
```

- **`nachweis`** (Bildnachweis): die verwendeten Bilder, nach Urheber zusammengefasst. Je Urheber eine Gruppe, darin
  Bildunterschrift und Fundstelle.
- **`verzeichnis`** (Abbildungsverzeichnis): alle verwendeten Bilder in Buchreihenfolge mit Bildunterschrift und
  Fundstelle.

Beide Teile sind wahlfrei; nur der Bildnachweis ist der übliche Fall. Ein Teil ohne Bilder gibt nichts aus, der Kern
setzt dann keine leere Seite. Ohne eingetragenen Teil hängt der Kern den Bildnachweis ans Buchende.

Anlegen: `python scripts/matter.py <buch> add plugin --plugin bildnachweis --part nachweis --title "Bildnachweis"`.

## Welche Bilder erscheinen

- **Verwendet** ist ein Bild, das im Text mit `![](bild:img-…)` genannt wird. Ein Bild, das nur im Ordner liegt, fehlt.
- **In der Auflage** zählen nur abgeschlossene Kapitel, Abschnitte und Nachspannteile (wie `scripts/assemble.py`):
  Bilder aus Entwürfen stehen nicht im Nachweis. Ein Bild, das mehrfach genannt wird, steht genau einmal im Nachweis;
  mehrere Fundstellen werden mit `;` getrennt.
- Die **Bildunterschrift** kommt aus `caption`, fehlt sie, steht die Bild-ID. Die **Fundstelle** ist die
  Abschnittsnummer mit Titel (`1.2 Kartoffeln`) bzw. der Titel des Vor- oder Nachspannteils.
- Jede Zeile verweist auf das Bild (`#img-…`): im PDF mit Seitenzahl und Sprung zum Bild, im EPUB als Verweis auf die
  Bilddatei des Kapitels, im DOCX als interner Verweis. Dafür setzt der Hook `before_typesetting` ein Sprungziel an
  jedes Bild; ohne ihn bliebe der Verweis im EPUB und PDF wirkungslos.

Der Hinweis auf KI-erzeugte Bilder im Impressum (`images.credit_in_imprint`) bleibt unverändert im Kern. Dieses Plugin
ergänzt ihn, es ersetzt ihn nicht.

## Prüfung

`checks/nachweis.py`, Umfang `project` und `edition`:

- **Fehler:** unbekannter `part` in `structure.back_matter`, derselbe Teil mehrfach.
- **Hinweis:** eigenes Bild ohne `credit`; freigegebenes Bild ohne Verwendung; eingetragener Teil ohne Bilder in der
  Auflage.

Fremde Bilder ohne `credit` prüft der Kern (`scripts/rechte.py`); diese Prüfung wiederholt das nicht.

Kein Netz, keine Schlüssel: das Plugin liest nur das Buch.

## Grenzen

- Umschlagbilder und Referenzbilder (`reference-images/`) sind nicht Teil des Nachweises; er führt nur Bilder, die im
  Buchtext stehen.
- Die Buch-Website zeigt den Nachspann derzeit nicht; das ist ein eigener Auftrag im Kern.
- Die Seitenzahl im PDF stammt aus einem LaTeX-Verweis; sie erscheint nur, wenn Pandoc den Satz wie üblich ein zweites
  Mal laufen lässt (bei geänderten Verweisen). Sonst steht dort `??`.
