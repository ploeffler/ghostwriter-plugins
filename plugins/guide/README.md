# Plugin guide

[English](README.en.md) · Deutsch

Führer-Bücher als Einheiten planen: Gerüst, Steckbrief, Ortsangaben, Seekarten-Koordinaten und Prüfungen für Pläne und Karten.

## Was das Plugin mitbringt

- **Einheit:** Abschnittsgerüst mit Überblick, Anfahrt, Vor Ort und Versorgung.
- **Steckbrief:** Tabelle aus den Profilfeldern des Revier-Profils.
- **Daten:** `plugins/guide/einheiten.yml` und `plugins/guide/plaene.yml` im Buch.
- **Prüfungen:** Ort und bestätigte Koordinate je Einheit; Quelle und Lizenz je Plan; kein KI-Plan; Hinweis „nicht zur Navigation“ im Impressum und auf jedem Plan.

## Profil

`schemas/profil-revier.yml` beschreibt die Felder Ansteuerung, Liegeplätze, Wassertiefen, Versorgung, Funkkanal und Formalitäten. Das Profil wird über `plugins.guide.profile` gewählt (`revier`, `wandern`, `rad`, `stadt`); `season` ergänzt die Saison.

## Prüfen

```
python3 scripts/validate_project.py <buch>
```

Die Prüfung ändert nichts. Sie läuft bei der Projektprüfung und vor einer Auflage.
