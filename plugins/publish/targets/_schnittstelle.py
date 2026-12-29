"""Schnittstelle der Ziele im Plugin publish (#1329, Q586).

Ein Ziel ist eine Datei `targets/<name>.py` mit:

    NAME      Kennung, wie in plugin.yml unter `targets` und in assistant.yml unter `config.targets`
    run(ctx)  führt das Ziel aus und gibt {"state", "message", "steps"} zurück

`ctx` kommt vom Kern (`scripts/plugins.py library-run`) und hält `library`, `config`, `apply` (False = Probelauf),
`plugin` und `core_version`. Die Secrets des Ziels stehen nur als Umgebungsvariablen bereit, nie im Kontext;
Werte gehören weder in die Ausgabe noch in eine Datei.

Zustände: ok = grün, warnung = gelb (eingerichtet, Voraussetzung fehlt), fehler = rot, aus = grau (nicht eingeschaltet).
Die Werte stehen auch als Konstanten OK, WARNUNG, FEHLER, AUS bereit.
"""
import json
import subprocess
import sys
from pathlib import Path

import yaml

OK, WARNUNG, FEHLER, AUS = "ok", "warnung", "fehler", "aus"


def ergebnis(state, message, steps=None):
    return {"state": state, "message": str(message or ""), "steps": list(steps or [])}


def schritt(name, state, message):
    return {"name": str(name), "state": state, "message": str(message or "")}


def lies_yaml(path):
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def seiten_repo(library):
    """`public.site_repo` aus ghostwriter.yml der Bibliothek; leer, wenn nicht eingetragen."""
    public = lies_yaml(Path(library) / "ghostwriter.yml").get("public")
    value = public.get("site_repo") if isinstance(public, dict) else None
    return str(value or "").strip()


def website_ein(library):
    """True, wenn die Bibliothek `public.site: true` trägt; nur dann veröffentlicht build_site.py."""
    public = lies_yaml(Path(library) / "ghostwriter.yml").get("public")
    return bool(isinstance(public, dict) and public.get("site") is True)


def kern_skript(library, name, args, env=None, timeout=900):
    """Ein Kernskript der Bibliothek aufrufen (`scripts/<name>`). Gibt (Rückgabewert, Ausgabe) zurück; Ausgabe ohne Secrets."""
    script = Path(library) / "scripts" / name
    if not script.is_file():
        return None, f"Kernskript scripts/{name} fehlt in der Bibliothek – Programmstand aktualisieren."
    try:
        run = subprocess.run([sys.executable, str(script), *[str(a) for a in args]], cwd=str(library),
                             capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, f"scripts/{name} brauchte länger als {timeout} Sekunden."
    text = ((run.stdout or "") + ("\n" if run.stdout and run.stderr else "") + (run.stderr or "")).strip()
    return run.returncode, text


def nutze_secret(cfg, env):
    """Umgebung für das Ziel: nur das gewählte Secret weitergeben, sonst beide in der Reihenfolge des Kernskripts."""
    env = dict(env)
    gewaehlt = str(cfg.get("secret") or "").strip()
    for name in ("SITE_DEPLOY_KEY", "SITE_TOKEN"):
        if gewaehlt and name != gewaehlt:
            env.pop(name, None)
    return env


def kuerzen(text, grenze=600):
    text = " ".join(str(text or "").split())
    return text if len(text) <= grenze else text[: grenze - 1] + "…"


def main(module):
    """Einstieg eines Zielskripts: JSON auf stdin, JSON auf stdout. Fehler werden zu einem roten Ergebnis."""
    try:
        ctx = json.load(sys.stdin)
    except (ValueError, TypeError):
        ctx = {}
    if not isinstance(ctx, dict):
        ctx = {}
    try:
        result = module.run(ctx)
        if not isinstance(result, dict) or result.get("state") not in (OK, WARNUNG, FEHLER, AUS):
            raise ValueError("Ziel lieferte kein Ergebnis {state, message}")
    except Exception as exc:   # ein Ziel darf nie die anderen oder den Kern abbrechen
        result = ergebnis(FEHLER, f"{module.NAME}: {type(exc).__name__}: {exc}")
    json.dump(result, sys.stdout, ensure_ascii=False)
    return 0
