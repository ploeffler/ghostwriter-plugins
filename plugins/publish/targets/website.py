"""Ziel Website/PWA des Plugins publish (#1329, Q586): freigegebene Abschnitte als Seite in ein öffentliches Seiten-Repo.

Gebaut wird mit dem Kern (`scripts/build_site.py`): nur abgeschlossene Abschnitte, keine Schlüssel, kein Manuskript
außerhalb der Freigabe. Auch ein fertiger Ordner (Quelle folder) gilt nur mit `site-status.json` und `publish: true`. Geschoben wird mit `scripts/site_publish.py` nach `gh-pages` des Seiten-Repos; dort liegt
allein die fertige Seite. Jeder Lauf ersetzt den Stand vollständig, ein nicht mehr freigegebenes Buch verschwindet
also beim nächsten Lauf. Ohne Schlüssel bricht nichts ab: das Ziel meldet „gelb“ und die anderen Ziele laufen weiter.

Konfiguration (assistant.yml → plugins.publish.config.targets.website): site_repo, secret, source, folder, git_url.
Secrets (nur als Umgebungsvariable, nie in der Ausgabe): SITE_DEPLOY_KEY oder SITE_TOKEN.
"""
import json
import os
import shutil
import tempfile
from pathlib import Path

from _schnittstelle import (FEHLER, OK, WARNUNG, ergebnis, kern_skript, kuerzen, lies_yaml, main,
                            nutze_secret, schritt, seiten_repo, website_ein)

NAME = "website"

SCHLUESSEL_FEHLT = 3        # Rückgabewert von site_publish.py: kein Schlüssel hinterlegt
KEIN_INHALT = 7             # Rückgabewert von site_publish.py: keine index.html


def _bauen(library, ziel):
    """Website nach `ziel` bauen. Gibt (Schritt, site-status) zurück."""
    code, text = kern_skript(library, "build_site.py", [".", "-o", ziel], env=dict(os.environ))
    if code != 0:
        return schritt("Bau", FEHLER, f"build_site.py endete mit {code}: {kuerzen(text)}"), {}
    status = lies_yaml(Path(ziel) / "site-status.json")
    if status.get("publish") is not True:
        grund = str(status.get("reason") or "build_site.py veröffentlicht diesen Stand nicht")
        return schritt("Bau", WARNUNG, kuerzen(grund)), status
    return schritt("Bau", OK, "Website gebaut."), status


def _ordner_pruefen(library, cfg):
    """Fertigen Ordner prüfen (Quelle folder): Pfad liegt in der Bibliothek, enthält index.html und trägt eine
    `site-status.json` mit `publish: true`. Ohne diesen Nachweis aus `build_site.py` gilt der Ordner als nicht
    freigegeben und wird nicht veröffentlicht."""
    rel = str(cfg.get("folder") or "").strip()
    if not rel:
        return None, schritt("Quelle", FEHLER, "Quelle folder ohne Ordner: Feld „Ordner“ ausfüllen.")
    folder = Path(library) / rel
    try:
        folder.resolve().relative_to(Path(library).resolve())
    except ValueError:
        return None, schritt("Quelle", FEHLER, "Der Ordner muss in der Bibliothek liegen.")
    if not folder.is_dir():
        return None, schritt("Quelle", FEHLER, f"Ordner {rel} fehlt.")
    if not (folder / "index.html").is_file():
        return None, schritt("Quelle", FEHLER, f"Ordner {rel} enthält keine index.html.")
    status = lies_yaml(folder / "site-status.json")
    if status.get("publish") is not True:
        grund = str(status.get("reason") or "site-status.json fehlt oder trägt nicht publish: true")
        return None, schritt("Quelle", WARNUNG, f"Ordner {rel} ist nicht freigegeben ({kuerzen(grund)}): "
                                               "Veröffentlicht wird nur ein Stand, den build_site.py mit "
                                               "site-status.json und publish: true freigegeben hat.")
    return folder, schritt("Quelle", OK, f"Fertiger Ordner {rel} (freigegeben).")


def run(ctx):
    library = Path(ctx.get("library") or ".").resolve()
    cfg = ctx.get("config") if isinstance(ctx.get("config"), dict) else {}
    apply = bool(ctx.get("apply"))
    steps = []
    ziel_repo = str(cfg.get("site_repo") or "").strip() or seiten_repo(library)
    git_url = str(cfg.get("git_url") or "").strip()
    if not ziel_repo and not git_url:
        return ergebnis(WARNUNG, "Kein Seiten-Repo eingetragen: im Ziel „Website/PWA“ das Seiten-Repo setzen "
                                 "oder public.site_repo der Bibliothek pflegen.", steps)
    if not website_ein(library):
        return ergebnis(WARNUNG, "Die Website ist nicht eingeschaltet: in ghostwriter.yml der Bibliothek "
                                 "public.site: true setzen.", steps)
    env = nutze_secret(cfg, os.environ)
    if not any(env.get(name) for name in ("SITE_DEPLOY_KEY", "SITE_TOKEN")) and not git_url:
        return ergebnis(WARNUNG, "Kein Schlüssel für das Seiten-Repo in der Umgebung: SITE_DEPLOY_KEY (Deploy-Key) "
                                 "oder SITE_TOKEN (fein abgestufter Token) mit Schreibrecht nur im Seiten-Repo anlegen.",
                        steps)
    tmp = None
    try:
        quelle = str(cfg.get("source") or "build")
        if quelle == "folder":
            out, step = _ordner_pruefen(library, cfg)
            steps.append(step)
            if out is None:
                return ergebnis(step["state"], step["message"], steps)
        else:
            tmp = tempfile.mkdtemp(prefix="gw-publish-")
            step, status = _bauen(library, tmp)
            steps.append(step)
            if step["state"] != OK:
                return ergebnis(step["state"], step["message"], steps)
            out = Path(tmp)
            if not ziel_repo:
                ziel_repo = str(status.get("site_repo") or "")
        anzahl = len(list(out.rglob("*.html")))
        args = [out, "--repo", ziel_repo or "lokal/lokal"]
        if git_url:
            args += ["--url", git_url]
        if not apply:
            args.append("--dry-run")
        code, text = kern_skript(library, "site_publish.py", args, env=env)
        if code == 0:
            if apply:
                message = f"{anzahl} Seiten in {ziel_repo} nach gh-pages geschoben."
                steps.append(schritt("Veröffentlichen", OK, message))
                return ergebnis(OK, message, steps)
            message = f"Probelauf: {anzahl} Seiten gebaut, Schlüssel und {ziel_repo} erreichbar, nichts geschoben."
            steps.append(schritt("Probelauf", OK, message))
            return ergebnis(OK, message, steps)
        if code == SCHLUESSEL_FEHLT:
            steps.append(schritt("Schlüssel", WARNUNG, kuerzen(text)))
            return ergebnis(WARNUNG, kuerzen(text), steps)
        if code == KEIN_INHALT:
            steps.append(schritt("Veröffentlichen", WARNUNG, kuerzen(text)))
            return ergebnis(WARNUNG, kuerzen(text), steps)
        steps.append(schritt("Veröffentlichen", FEHLER, kuerzen(text)))
        return ergebnis(FEHLER, kuerzen(text), steps)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.modules[__name__]))
