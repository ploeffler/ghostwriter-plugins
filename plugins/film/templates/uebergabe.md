# Übergabe Film <film-id> (Vorlage)

Einzige aktuelle Quelle für einen neuen Chat; alte Stände nur als Verlauf. Bei jeder Übergabe aktualisieren.

1. **Lesereihenfolge:** diese Übergabe, `film.yml`, `budget.yml`, `anfragen.yml`, Lernprotokoll, offene Entscheidungen.
2. **Zugang und Netzfreigabe:** welche Umgebung die Aufträge ausführt (Warteschlange des Kerns, Medien-Auftrag), welche Hosts und Schlüssel dort liegen (nie Werte nennen).
3. **Restguthaben:** Ausgabe von `python film_tools.py budget <buch> <film>` einfügen (Pflichtzeile).
4. **Einstellungen:** Tabelle mit Nummer, Zustand (`anfragen.yml`), Seed, Zeiten, Anfangsbild, Besonderheiten.
5. **Ablauf je Einstellung:** Vorprüfung → Anschlussvergleich → `gate` → Einreihen → `enqueued` vermerken → Abholen → Prüfung (`film_qa.py jitter`) → sichten → entscheiden.
6. **Stände:** Ausgabe von `film_tools.py status`.
7. **Offene Entscheidungen** und Beobachtungen, getrennt nach Beobachtung, Hypothese, Ungeprüftes.
