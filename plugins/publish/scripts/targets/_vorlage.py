"""Vorlage für ein neues Ziel (nicht angemeldet, wird nie ausgeführt).

So kommt ein Ziel dazu, ohne die anderen anzufassen (Q587 SFTP, Q588 WordPress):

1. Diese Datei unter `targets/<name>.py` kopieren und ausfüllen.
2. In `plugin.yml` unter `targets:` einen Eintrag mit `title`, `script`, `secrets` und `fields` ergänzen.
3. Secrets in `plugin.yml` → `secrets` aufnehmen (nur Namen) und in der Anleitung nennen.
4. Tests unter `tests/` ergänzen; nur freigegebene Inhalte, keine Secrets in der Ausgabe.

Der Kern ruft `run(ctx)` auf und schreibt das Ergebnis nach `plugins/publish/status.yml`; die Karte in den
Bibliothek-Einstellungen zeigt Zustand, letzten Lauf, Meldung und die Felder aus `fields`.
"""
from _schnittstelle import FEHLER, OK, WARNUNG, ergebnis, schritt

NAME = "vorlage"


def run(ctx):
    library = ctx.get("library")
    cfg = ctx.get("config") if isinstance(ctx.get("config"), dict) else {}
    apply = bool(ctx.get("apply"))
    steps = []
    fehlt = [key for key in ("beispiel",) if not str(cfg.get(key) or "").strip()]
    if fehlt:
        return ergebnis(WARNUNG, "Es fehlt: " + ", ".join(fehlt) + ".", steps)
    steps.append(schritt("Prüfung", OK, "Voraussetzungen erfüllt."))
    if not apply:
        return ergebnis(OK, "Probelauf: nichts übertragen.", steps)
    return ergebnis(FEHLER, f"Noch nicht gebaut ({library}).", steps)
