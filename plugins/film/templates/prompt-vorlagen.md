# Prompt-Vorlagen (Plugin film)

Eigene Vorlage je Art von Bild oder Clip. Widersprüchliche Ganzkörper-Zusätze nicht in Nahaufnahmen oder leere Bühnen übernehmen.
Den tatsächlich gesendeten Text sofort im Wortlaut sichern (Werkzeug, Modell, Seed, Parameter), nicht später rekonstruieren.

## Figur (Ganzkörper, Pose)

```text
Bildstil: <aus dem Buchprofil>. Figur: <Name>, erwachsen, <Merkmale aus dem Figurenprofil>.
Pose: <Pose>. Blickachse: <Richtung>. Kleidung: <Details, die gleich bleiben>.
Hintergrund: <neutral | Ort>. Keine weiteren Personen. Kein Text.
```

## Nahaufnahme

```text
Nahaufnahme: <Gegenstand oder Gesichtsausschnitt>. Gleicher Bildstil wie <Referenz, Rolle>. Licht: <…>.
Nur der Ausschnitt, keine Ganzkörper-Angaben.
```

## Leere Bühne oder Requisite

```text
Leerer Ort ohne Personen: <Ort>, <Wetter, Tageszeit>. Räumliche Vorgaben vom Autor: <Zaun links, Brücke am S …>.
Offene Annäherungen (etwa Bauart eines Details) kennzeichnen.
```

## Einstellung (Bild zu Video)

```text
Anfangsbild: <Datei>. Hauptaktion (genau eine): <Aktion>.
Bleibt unverändert: <Haltung, Gegenstand, Position, Kleidung, Blickachsen; z. B. „kein Aufstehen“>.
Bewegt sich: <nur dies>.
Kamera: <Ausschnitt, Bewegung>. Dauer des Clips: <Sekunden>; die Aktion geschieht ab Sekunde <…> im verwendeten Teil.
```

Referenzrollen immer benennen („Vorderseite, exakt erhalten“ gegenüber „nur Kamerawinkel, nichts sonst übernehmen“).
