"""Ziel SFTP/FTPS/rsync des Plugins publish (#1329, Q587): freigegebene Seite auf einen Webspace schieben.

Gebaut wird mit dem Kern (`scripts/build_site.py`) wie beim Ziel Website/PWA: nur abgeschlossene Abschnitte, keine
Schlüssel, kein Manuskript außerhalb der Freigabe. Ohne `publish: true` in `site-status.json` wird nichts übertragen.

Übertragen und abgeglichen wird mit erprobten Werkzeugen: `lftp` für SFTP und FTPS, `rsync` für rsync über SSH.
Ein Lauf spiegelt den Stand (Option `--delete`), damit ein nicht mehr freigegebenes Buch verschwindet. Gelöscht wird
nur, wenn der Zielordner leer ist oder die Markierungsdatei `.ghostwriter-publish` aus einem früheren Lauf trägt –
so bleibt ein fremder Ordner unangetastet.

Konfiguration (assistant.yml → plugins.publish.config.targets.sftp): host, port, user, path, method, host_key, secret.
Secrets (nur als Umgebungsvariable, nie in der Befehlszeile): SFTP_PASSWORD oder SFTP_KEY.
"""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from _schnittstelle import (FEHLER, OK, WARNUNG, ergebnis, kern_skript, kuerzen, lies_yaml, main, schritt)

NAME = "sftp"
MARKER = ".ghostwriter-publish"
MARKER_TEXT = "GhostWriter publish\n"
VERFAHREN = ("sftp", "ftps", "rsync")
SCHLUESSEL_TYPEN = ("ssh-rsa", "ssh-ed25519", "ssh-dss", "ecdsa-sha2-nistp256", "ecdsa-sha2-nistp384",
                    "ecdsa-sha2-nistp521", "sk-ssh-ed25519@openssh.com", "sk-ecdsa-sha2-nistp256@openssh.com")
VERBOTEN = ("'", '"', "`", "$", "\\", "\n", "\r", "\0")


def _bauen(library, ziel):
    """Seite nach `ziel` bauen. Gibt (Schritt, site-status) zurück."""
    code, text = kern_skript(library, "build_site.py", [".", "-o", ziel], env=dict(os.environ))
    if code != 0:
        return schritt("Bau", FEHLER, f"build_site.py endete mit {code}: {kuerzen(text)}"), {}
    status = lies_yaml(Path(ziel) / "site-status.json")
    if status.get("publish") is not True:
        grund = str(status.get("reason") or "build_site.py veröffentlicht diesen Stand nicht")
        return schritt("Bau", WARNUNG, kuerzen(grund)), status
    return schritt("Bau", OK, "Website gebaut."), status


def _pfad(cfg):
    """Zielordner prüfen: nicht leer, nicht „/“, „~“ oder „.“, kein „..“, keine Zeichen für die Befehlszeile.
    Gibt (Pfad, Fehlertext) zurück."""
    roh = str(cfg.get("path") or "").strip()
    if not roh:
        return None, "Zielordner fehlt: Feld „Zielordner“ ausfüllen (auch Unterordner erlaubt)."
    if any(z in roh for z in VERBOTEN):
        return None, "Der Zielordner enthält Zeichen, die nicht erlaubt sind (Anführungszeichen, $, Backtick, \\)."
    teile = [t for t in roh.replace("\\", "/").split("/") if t not in ("", ".")]
    if any(t == ".." for t in teile):
        return None, "Der Zielordner darf kein „..“ enthalten."
    if not teile or teile == ["~"]:
        return None, "Der Zielordner darf nicht leer, „/“, „~“ oder „.“ sein: einen Ordner angeben, z. B. /var/www/seite."
    namen = [t for t in teile if t != "~"]
    if not namen or sum(len(t) for t in namen) < 2:
        return None, "Der Zielordner ist zu kurz: einen eigenen Ordner angeben, nicht „/a“ oder „~“."
    return roh.rstrip("/") or roh, ""


def _verfahren(cfg):
    wert = str(cfg.get("method") or "sftp").strip().lower()
    return wert if wert in VERFAHREN else None


def _port(cfg):
    try:
        port = int(cfg.get("port") or (22 if str(cfg.get("method") or "sftp") != "ftps" else 21))
    except (TypeError, ValueError):
        return None
    return port if 1 <= port <= 65535 else None


def _host_key(cfg, host):
    """Zeile für known_hosts bauen. Geprüft wird immer (StrictHostKeyChecking=yes), nie ungefragt angenommen."""
    wert = str(cfg.get("host_key") or "").strip()
    if not wert:
        return None, ("Host-Schlüssel fehlt: die Zeile des Servers aus known_hosts eintragen, damit die Verbindung "
                      "geprüft wird (nie ungeprüft annehmen).")
    teile = wert.split()
    if teile[0].upper().startswith("SHA256:") or teile[0].startswith("MD5:"):
        return None, ("Host-Schlüssel als Zeile aus known_hosts eintragen (Typ und Schlüssel), nicht als "
                      "Fingerabdruck: `ssh-keyscan <Server>` zeigt die Zeile.")
    if len(teile) < 2:
        return None, "Host-Schlüssel ist unvollständig: Zeile aus known_hosts eintragen (Typ und Schlüssel)."
    if teile[0] in SCHLUESSEL_TYPEN:
        return f"{host} {wert}", ""
    return wert, ""


def _secret(cfg, env):
    """Gewähltes Secret und seinen Wert; ohne Auswahl das erste vorhandene. Nie ausgeben."""
    gewaehlt = str(cfg.get("secret") or "").strip()
    if gewaehlt:
        return (gewaehlt, env.get(gewaehlt)) if env.get(gewaehlt) else (None, None)
    for name in ("SFTP_KEY", "SFTP_PASSWORD"):
        if env.get(name):
            return name, env[name]
    return None, None


def _umgebung(home, secret_name=None, secret_wert=None):
    """Nur was die Werkzeuge brauchen; ein Passwort geht als Umgebungsvariable mit, nie als Argument."""
    env = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"), "HOME": home,
           "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TMPDIR": home}
    if secret_name == "SFTP_PASSWORD" and secret_wert:
        env["LFTP_PASSWORD"] = secret_wert
    return env


def _lauf(args, env, timeout=1800):
    try:
        run = subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=env)
    except FileNotFoundError:
        return None, f"{args[0]} ist nicht installiert (im Lauf `lftp` bzw. `rsync` und `openssh-client` bereitstellen)."
    except subprocess.TimeoutExpired:
        return None, f"{args[0]} brauchte länger als {timeout} Sekunden."
    text = ((run.stdout or "") + ("\n" if run.stdout and run.stderr else "") + (run.stderr or "")).strip()
    return run.returncode, text


def _q(wert):
    return '"' + str(wert).replace('"', '') + '"'


def _ssh_optionen(keyfile, known_hosts):
    """Immer geprüft (StrictHostKeyChecking=yes) gegen die eingetragene Host-Schlüssel-Zeile."""
    opts = ["-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={known_hosts}"]
    if keyfile:
        opts += ["-i", keyfile, "-o", "IdentitiesOnly=yes"]
    return opts


def _lftp_basis(cfg, verfahren, port, user, keyfile, known_hosts):
    cmds = ["set cmd:interactive false", "set net:timeout 20", "set net:max-retries 2"]
    if verfahren == "sftp":
        ssh = ["ssh", "-a", "-x", "-p", str(port)] + _ssh_optionen(keyfile, known_hosts)
        cmds.append("set sftp:connect-program " + _q(" ".join(ssh)))
        url = f"sftp://{cfg['host']}:{port}"
    else:
        cmds += ["set ftp:ssl-force true", "set ftp:ssl-protect-data true",
                 "set ssl:verify-certificate yes", "set ssl:check-hostname yes"]
        url = f"ftps://{cfg['host']}:{port}"
    cmds.append(f"open -u {user} {url}")
    return cmds


def _lftp_mirror(cfg, verfahren, port, user, keyfile, known_hosts, lokal, fern, dry, delete):
    mirror = ["mirror", "--reverse", "--verbose"]
    if delete:
        mirror.append("--delete")
    if dry:
        mirror.append("--dry-run")
    mirror += [_q(lokal), _q(fern)]
    cmds = _lftp_basis(cfg, verfahren, port, user, keyfile, known_hosts) + [" ".join(mirror)]
    return ["lftp", "-c", "; ".join(cmds)]


def _lftp_cls(cfg, verfahren, port, user, keyfile, known_hosts, fern):
    cmds = _lftp_basis(cfg, verfahren, port, user, keyfile, known_hosts) + [f"cls -1 -- {_q(fern)}"]
    return ["lftp", "-c", "; ".join(cmds)]


def _rsync(cfg, port, user, keyfile, known_hosts, lokal, fern, dry, delete):
    ssh = ["ssh", "-p", str(port)] + _ssh_optionen(keyfile, known_hosts)
    args = ["rsync", "-a", "--itemize-changes"]
    if delete:
        args.append("--delete")
    if dry:
        args.append("--dry-run")
    args += ["-e", " ".join(ssh), f"{lokal.rstrip('/')}/", f"{user}@{cfg['host']}:{fern.rstrip('/')}/"]
    return args


def _ssh_pruefen(cfg, port, user, keyfile, known_hosts, fern, env):
    """Markierung und Inhalt des Zielordners über SSH prüfen (nur rsync-Verfahren)."""
    ziel = f"{fern}/"
    befehl = f"test -f {_q(ziel + MARKER)} && echo MARKER; ls -A {_q(ziel)} 2>/dev/null | head -5"
    return _lauf(["ssh", "-p", str(port)] + _ssh_optionen(keyfile, known_hosts)
                 + [f"{user}@{cfg['host']}", befehl], env)


FEHLT = re.compile(r"no such file|not found|550 |cannot find", re.I)


def _fern_stand(cfg, verfahren, port, user, keyfile, known_hosts, fern, env):
    """(Markierung vorhanden, Zielordner leer, Meldung) – nur lesend, ohne Schreibzugriff."""
    if verfahren == "rsync":
        code, text = _ssh_pruefen(cfg, port, user, keyfile, known_hosts, fern, env)
        if code is None:
            return False, False, text
        zeilen = [z.strip() for z in (text or "").splitlines() if z.strip()]
        markierung = "MARKER" in zeilen
        if not markierung and code != 0 and not FEHLT.search(text or ""):
            return False, False, kuerzen(text)
        return markierung, not [z for z in zeilen if z != "MARKER"], ""
    code, text = _lauf(_lftp_cls(cfg, verfahren, port, user, keyfile, known_hosts, f"{fern}/{MARKER}"), env)
    if code is None:
        return False, False, text
    if code == 0 and (text or "").strip():
        return True, False, ""
    code, text = _lauf(_lftp_cls(cfg, verfahren, port, user, keyfile, known_hosts, fern), env)
    if code is None:
        return False, False, text
    if code != 0:
        return (False, True, "") if FEHLT.search(text or "") else (False, False, kuerzen(text))
    return False, not [z for z in (text or "").splitlines() if z.strip()], ""


def _gezaehlt(text, muster):
    return len([z for z in (text or "").splitlines() if re.match(muster, z.strip())])


def run(ctx):
    library = Path(ctx.get("library") or ".").resolve()
    cfg = ctx.get("config") if isinstance(ctx.get("config"), dict) else {}
    apply = bool(ctx.get("apply"))
    steps = []

    cfg = dict(cfg)
    cfg["host"] = str(cfg.get("host") or "").strip()
    user = str(cfg.get("user") or "").strip()
    if not cfg["host"]:
        return ergebnis(FEHLER, "Server fehlt: Feld „Server“ ausfüllen.", steps)
    if not user:
        return ergebnis(FEHLER, "Benutzer fehlt: Feld „Benutzer“ ausfüllen.", steps)
    verfahren = _verfahren(cfg)
    if not verfahren:
        return ergebnis(FEHLER, "Verfahren unbekannt: sftp, ftps oder rsync wählen.", steps)
    port = _port(cfg)
    if not port:
        return ergebnis(FEHLER, "Port ist keine Zahl zwischen 1 und 65535.", steps)
    fern, fehler = _pfad(cfg)
    if not fern:
        return ergebnis(FEHLER, fehler, steps)
    if verfahren in ("sftp", "rsync"):
        known_hosts, fehler = _host_key(cfg, cfg["host"])
        if not known_hosts:
            return ergebnis(WARNUNG, fehler, steps)
    else:
        known_hosts = ""
    secret_name, secret_wert = _secret(cfg, os.environ)
    if not secret_name:
        return ergebnis(WARNUNG, "Kein Secret in der Umgebung: SFTP_KEY (Schlüssel) oder SFTP_PASSWORD (Passwort) "
                                 "anlegen und im Ziel auswählen.", steps)
    if verfahren == "ftps" and secret_name == "SFTP_KEY":
        return ergebnis(WARNUNG, "FTPS braucht SFTP_PASSWORD (Passwort mit Zertifikatsprüfung); SFTP_KEY gilt für "
                                 "SFTP und rsync.", steps)
    if verfahren == "rsync" and secret_name == "SFTP_PASSWORD":
        return ergebnis(WARNUNG, "rsync über SSH braucht SFTP_KEY; ein Passwort geht dabei nicht.", steps)
    if not shutil.which("lftp") and verfahren != "rsync":
        return ergebnis(WARNUNG, "lftp fehlt im Lauf: `apt-get install -y lftp` (SFTP und FTPS).", steps)
    if verfahren == "rsync" and not (shutil.which("rsync") and shutil.which("ssh")):
        return ergebnis(WARNUNG, "rsync und ssh fehlen im Lauf: `apt-get install -y rsync openssh-client`.", steps)

    home = tempfile.mkdtemp(prefix="gw-sftp-")
    out = Path(home) / "seite"
    keyfile = None
    try:
        step, status = _bauen(library, str(out))
        steps.append(step)
        if step["state"] != OK:
            return ergebnis(step["state"], step["message"], steps)
        dateien = [p for p in out.rglob("*") if p.is_file()]
        if not dateien or not (out / "index.html").is_file():
            return ergebnis(WARNUNG, "Der Bau ist leer (keine index.html): es wird nichts übertragen und nichts "
                                     "gelöscht.", steps)
        (out / MARKER).write_text(MARKER_TEXT, encoding="utf-8")
        steps.append(schritt("Quelle", OK, f"{len(dateien)} Dateien aus dem freigegebenen Bau."))

        if secret_name == "SFTP_KEY":
            keyfile = str(Path(home) / "id_key")
            Path(keyfile).write_text(str(secret_wert).rstrip("\n") + "\n", encoding="utf-8")
            os.chmod(keyfile, 0o600)
        env = _umgebung(home, secret_name, secret_wert)
        ort = f"{cfg['host']}:{fern}"

        markierung, leer, meldung = _fern_stand(cfg, verfahren, port, user, keyfile, known_hosts, fern, env)
        if meldung:
            steps.append(schritt("Zielordner", FEHLER, meldung))
            return ergebnis(FEHLER, f"Zielordner {ort} ist nicht lesbar: {meldung}", steps)
        if not markierung and not leer:
            text = (f"Zielordner {ort} ist nicht leer und trägt keine Markierung {MARKER} von GhostWriter: "
                    "es wird nichts gelöscht oder überschrieben. Einen eigenen, leeren Ordner eintragen.")
            steps.append(schritt("Zielordner", FEHLER, text))
            return ergebnis(WARNUNG if not apply else FEHLER, text, steps)
        steps.append(schritt("Zielordner", OK, f"{ort} " + ("ist leer." if leer else f"trägt {MARKER}.")))
        if verfahren == "rsync":
            args = _rsync(cfg, port, user, keyfile, known_hosts, str(out), fern, not apply, True)
        else:
            args = _lftp_mirror(cfg, verfahren, port, user, keyfile, known_hosts, str(out), fern, not apply, True)

        code, text = _lauf(args, env)
        if code is None:
            steps.append(schritt("Übertragung", WARNUNG, kuerzen(text)))
            return ergebnis(WARNUNG, kuerzen(text), steps)
        if code != 0:
            steps.append(schritt("Übertragung", FEHLER, kuerzen(text)))
            return ergebnis(FEHLER, f"{verfahren} endete mit {code}: {kuerzen(text)}", steps)
        geloescht = _gezaehlt(text, r"^(rm|\*deleting)\b")
        if apply:
            message = f"{len(dateien)} Dateien nach {ort} übertragen" + (f", {geloescht} gelöscht." if geloescht else ".")
            steps.append(schritt("Übertragung", OK, message))
            return ergebnis(OK, message, steps)
        zeilen = [z for z in text.splitlines() if z.strip()][:8]
        steps.append(schritt("Probelauf", OK, kuerzen(" | ".join(zeilen) or "keine Änderung")))
        message = (f"Probelauf: {len(dateien)} Dateien würden nach {ort} übertragen"
                   + (f", {geloescht} gelöscht" if geloescht else "") + "; nichts übertragen.")
        return ergebnis(OK, message, steps)
    finally:
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.modules[__name__]))
