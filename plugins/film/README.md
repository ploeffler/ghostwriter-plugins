# Film

[English](README.en.md) · Deutsch

Plugin **film** (ghostwriter-plugins#3): aus einem GhostWriter-Buch einen Teaser oder Kurzfilm erstellen. Der frühere Skill `buchteaser` aus ghostwriter-skills ist hier aufgegangen.

Ablauf: Storyboard → einzelne Einstellungen festlegen → Figuren, Posen, Bühnen und Requisiten vorproduzieren → Clips erzeugen oder einbinden → prüfen → schneiden → im Buch-Repository ablegen.

## Fähigkeitsstufen

| Stufe | Was geht | Voraussetzung |
|---|---|---|
| Nur Chat | Anleitung, Storyboard, Bildbedarf, Prompts, Prüflisten, Vorprüfung als bestätigte Checkliste; mit manuell erzeugten Clips | nichts |
| Mit Skriptumgebung | Storyboard-Prüfung, Budget und Restguthaben, Wiederaufnahme, Schnittplan, Ruckel-Prüfung, Anschlussvergleich | Python (Ruckel-Prüfung und Vergleich: `numpy`, `pillow`; Videos zerlegt `ffmpeg`) |
| Mit Netz und Anbieterschlüssel | Clips über die Medien-Warteschlange des Kerns (fal.ai, GhostWriter#701) | Schlüssel und Budget des Eigentümers; das Plugin baut keinen eigenen Anbieterzugang |

## Einschalten

```yaml
# ghostwriter.yml
plugins:
  film:
    format: "16:9"
    fps: 24
    budget_usd: 1.0     # Vorgabe, kein Auftrag
```

Befehle: **Film** (FI), **Buchteaser** (BT, gleicher Ablauf mit Teaser-Vorgaben).

## Daten im Buch

`plugins/film/<film-id>/`: `film.yml` (Storyboard), `budget.yml`, `anfragen.yml`, `vorpruefung.yml`, `anschluesse.yml`, `schnittplan.json`, dazu Übergabe, Lernprotokoll und Prompt-Vorlagen. Medien (Bilder, Clips, Export) bleiben unter den Medienordnern des Buchs bzw. `marketing/film/`.

## Skripte

```
python scripts/film_tools.py init <buch> <film>
python scripts/film_tools.py check|status|budget|cutplan <buch> <film>
python scripts/film_tools.py gate <buch> <film> <einstellung> --confirmed
python scripts/film_qa.py jitter <bilder-ordner|video> [--region name=x0,y0,x1,y1]
python scripts/film_qa.py compare <schlussbild> <anfangsbild> <ausgabe.png>
```

Die Skripte liegen im Buch unter `.ghostwriter/plugins/film/scripts/`. Einzelheiten und der ganze Ablauf stehen in [`ANLEITUNG.md`](ANLEITUNG.md).

## Grenzen

- Keine kostenpflichtige Erzeugung ohne Budgetfreigabe des Eigentümers; die Obergrenze ist kein Auftrag.
- Kein ganzes Buch im Chat; Figuren in jeder Szene eindeutig erwachsen.
- Beispielpakete aus Buch-Repositorys bleiben privat.
- Messungen (Ruckel-Prüfung, Anschlussvergleich) sind Näherungen und ersetzen die Sichtung nicht.
