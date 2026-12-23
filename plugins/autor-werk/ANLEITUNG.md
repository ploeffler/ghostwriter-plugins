# Autor und Werk — Anleitung

Vier Seiten am Buchende: **Über den Autor** (mit Autorenbild), **Weitere Bücher**, **Bitte um eine Rezension** und
**Website oder Newsletter** (im Druck auf Wunsch als QR-Code). Jeder Teil ist einzeln ein- und ausschaltbar und
erzeugt nur dann eine Seite, wenn er Inhalt hat.

Herkunft: ploeffler/ghostwriter-plugins#28 (Q529); die Teile im Nachspann kommen aus ploeffler/GhostWriter#1825.

## Einstellungen

`ghostwriter.yml` → `plugins.autor-werk`:

```yaml
plugins:
  autor-werk:
    teile: [ueber-den-autor, weitere-buecher, rezension, link]
    autor_text: ""              # leer = Autorentext aus cover/rueckseite.md
    autor_bild: ""              # leer = cover.author_image
    autor_bild_breite: 40       # Prozent der Satzbreite
    buecher:
      - { titel: "Der erste Band", untertitel: "Ein Anfang", jahr: 2024, verlag: "Beispiel Verlag" }
      - { titel: "Der zweite Band", reihe: "Andere Reihe", band: 2, jahr: 2025, link: "https://…" }
    rezension_text: ""          # leer = kurzer Vorgabetext
    link_text: Website          # oder Newsletter
    link_url: https://…         # Website oder Newsletter, mit https://
    link_qr: aus                # an = QR-Code neben dem Link
    link_qr_breite: 2.5         # Kantenlänge in Zentimetern
```

- **teile:** ohne Eintrag sind alle vier Teile eingeschaltet; `teile: []` schaltet alle ab. Die Reihenfolge im Buch
  bestimmt der Nachspann, nicht diese Liste.
- **Über den Autor:** Ohne eigenen Text gilt der Abschnitt „## Über …“ aus `cover/rueckseite.md`, ohne eigenes Bild
  `cover.author_image`. So pflegt der Autor den Text einmal für Rückseite und Nachspann. Platzhalter der Vorlage
  (`<…>`) erscheinen nie im Buch; fehlt beides, entsteht keine Seite.
- **Weitere Bücher:** nur die hier eingetragenen Titel, in der eingetragenen Reihenfolge. Das Plugin liest keine
  anderen Quellen, nennt also nie von sich aus einen unveröffentlichten Titel. `link` wird zu „Mehr erfahren“.
- **Bitte um eine Rezension:** eigener Text oder der kurze Vorgabetext.
- **Link:** im EPUB und DOCX ein anklickbarer Verweis; mit `link_qr: an` steht ein QR-Code daneben, in einer Zeile mit
  der Adresse als Text („QR-Code: example.org/anna“), damit die Adresse auch im Druck lesbar bleibt und im PDF keine
  Abbildungsnummer davorsteht. Der Code entsteht ohne Netzzugriff und ohne fremde Pakete (das Plugin zeichnet ihn
  selbst), liegt im Zwischenspeicher des Systems und nicht im Buch. Adressen bis 213 Byte sind möglich; längere setzt
  die Prüfung als Fehler.

## Im Nachspann anmelden

Damit ein Teil an einer gewählten Stelle steht, trägt der Autor ihn in `structure.back_matter` ein:

```yaml
structure:
  back_matter:
    - { id: mat-ueber, kind: plugin, plugin: autor-werk, part: ueber-den-autor, title: "Über den Autor" }
    - { id: mat-buecher, kind: plugin, plugin: autor-werk, part: weitere-buecher, title: "Weitere Bücher" }
    - { id: mat-rezension, kind: plugin, plugin: autor-werk, part: rezension, title: "Bitte um eine Rezension" }
    - { id: mat-link, kind: plugin, plugin: autor-werk, part: link, title: "Website und Newsletter" }
```

Kürzer mit dem Kern: `python scripts/matter.py <buch> add plugin --plugin autor-werk --part link --title "Website und Newsletter"`.
Der Titel aus dem Eintrag ist die Überschrift im Buch; ohne ihn nimmt das Plugin seinen eigenen Titel. **Ohne**
Eintrag ruft der Kern das Plugin nicht auf: Ein Teil erscheint nur, wenn er in `structure.back_matter` steht
(ploeffler/GhostWriter#1825). `teile` schaltet einen angemeldeten Teil ab, ohne den Eintrag zu löschen.

Vorschau ohne Satz: `echo '{}' | GW_BOOK=<buch> python3 .ghostwriter/plugins/autor-werk/hooks/nachspann.py` gibt alle
eingeschalteten Teile aus.

## Prüfung

`checks/teile.py`, Umfang `project` und `edition`:

- **Fehler:** unbekannter oder doppelter Teil im Nachspann; Buch ohne Titel oder doppelt genannt; Link ohne
  `http(s)://`; Erscheinungsjahr in der Zukunft (unveröffentlichte Titel); Band der eigenen Reihe, deren Bände schon
  unter „Ebenfalls in dieser Reihe“ stehen; eingetragenes Autorenbild fehlt; fehlende `link_url`; QR-Code gewünscht, aber die Adresse länger als 213 Byte.
- **Hinweis:** „Über den Autor“ oder „Weitere Bücher“ bleibt leer — im Umfang `edition` ein Fehler, denn eine
  angemeldete Seite soll im gedruckten Buch nicht stillschweigend fehlen. Abgeschaltete Teile (`teile`) melden nichts.

Die Reihen finden sich nur in einer Bibliothek (`series/<ser-id>/series.yml`); in einem Buchordner prüft das Plugin
diesen Punkt nicht. Dort gilt die Regel weiter: Bände der eigenen Reihe gehören nicht in „Weitere Bücher“.

## Was das Plugin nicht macht

- Keine Leseprobe des nächsten Bandes und keine Autorenvita für Verlage (eigene Aufträge).
- Kein Eintrag auf der Buch-Website: die Website zeigt den Nachspann derzeit nicht.
- Keine Shop-Links als Vorgabe: Empfehlung bleibt die eigene Website, weil manche Shops E-Books mit Verweisen auf
  andere Shops ablehnen.
