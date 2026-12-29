"""Ziel SFTP/FTPS/rsync des Plugins publish (#1329, Q587): freigegebene Seite auf einen Webspace schieben.

Gebaut wird mit dem Kern (`scripts/build_site.py`) wie beim Ziel Website/PWA: nur abgeschlossene Abschnitte, keine
Schlüssel, kein Manuskript außerhalb der Freigabe. Ohne `publish: true` in `site-status.json` wird nichts übertragen.

Übertragen und abgeglichen wird mit erprobten Werkzeugen: `lftp` für SFTP und FTPS, `rsync` für rsync über SSH.
Ein Lauf spiegelt den Stand (`--delete`), damit ein nicht mehr freigegebenes Buch verschwindet. Gelöscht wird nur,
wenn der Zielordner nachweislich leer ist oder die Markierungsdatei `.ghostwriter-publish` aus einem früheren Lauf
trägt. Jeder andere Zustand – auch ein Lesefehler – gilt als „fremder Ordner“ und führt zum Abbruch ohne Löschen.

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
HOST_MUSTER = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")
BENUTZER_MUSTER = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._-]{0,63}$")
FEHLT = re.compile(r"no such file|not found|cannot find|does not exist", re.I)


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
    """Zielordner prüfen: voller Pfad ohne „~“, nicht „/“, „.“ oder „..“, nicht zu kurz, keine Zeichen für die
    Befehlszeile. „~“ ist gesperrt, weil rsync und ssh es unterschiedlich auflösen (Gefahr beim Löschen)."""
    roh = str(cfg.get("path") or "").strip()
    if not roh:
        return None, "Zielordner fehlt: Feld „Zielordner“ ausfüllen (auch Unterordner erlaubt)."
    if any(z in roh for z in VERBOTEN):
        return None, "Der Zielordner enthält Zeichen, die nicht erlaubt sind (Anführungszeichen, $, Backtick, \\)."
    if "~" in roh:
        return None, ("Der Zielordner muss ein voller Pfad ohne „~“ sein (z. B. /var/www/seite): rsync und ssh "
                      "lösen „~“ unterschiedlich auf, das wäre beim Abgleich mit Löschen gefährlich.")
    teile = [t for t in roh.replace("\\", "/").split("/") if t not in ("", ".")]
    if any(t == ".." for t in teile):
        return None, "Der Zielordner darf kein „..“ enthalten."
    if not teile:
        return None, "Der Zielordner darf nicht leer, „/“, „~“ oder „.“ sein: einen eigenen Ordner angeben."
    if sum(len(t) for t in teile) < 2:
        return None, "Der Zielordner ist zu kurz: einen eigenen Ordner angeben, nicht „/a“."
    return roh.rstrip("/") or roh, ""


def _verfahren(cfg):
    wert = str(cfg.get("method") or "sftp").strip().lower()
    return wert if wert in VERFAHREN else None


def _port(cfg, verfahren):
    vorgabe = 21 if verfahren == "ftps" else 22
    try:
        port = int(cfg.get("port") or vorgabe)
    except (TypeError, ValueError):
        return None
    return port if 1 <= port <= 65535 else None


def _host_eintrag(cfg, host, port):
    """Zeile für known_hosts bauen: Host-Spalte auf `host` bzw. `[host]:port` setzen, Schlüssel unverändert.
    Geprüft wird immer (StrictHostKeyChecking=yes), nie ungefragt angenommen."""
    wert = str(cfg.get("host_key") or "").strip()
    if not wert:
        return None, ("Host-Schlüssel fehlt: die Zeile des Servers aus known_hosts eintragen, damit die Verbindung "
                      "geprüft wird (nie ungeprüft annehmen).")
    teile = wert.split()
    if teile[0].upper().startswith("SHA256:") or teile[0].startswith("MD5:"):
        return None, ("Host-Schlüssel als Zeile aus known_hosts eintragen (Typ und Schlüssel), nicht als "
                      "Fingerabdruck: `ssh-keyscan -p <Port> <Server>` zeigt die Zeile.")
    muster = host if port == 22 else f"[{host}]:{port}"
    if teile[0] in SCHLUESSEL_TYPEN:
        return f"{muster} {wert}", ""
    if len(teile) < 3:
        return None, "Host-Schlüssel ist unvollständig: Zeile aus known_hosts eintragen (Typ und Schlüssel)."
    return f"{muster} {' '.join(teile[1:])}", ""


def _known_hosts_datei(home, eintrag):
    """Eintrag in eine eigene known_hosts-Datei schreiben (Recht 600) und den Pfad zurückgeben."""
    pfad = Path(home) / "known_hosts"
    pfad.write_text(eintrag + "\n", encoding="utf-8")
    os.chmod(pfad, 0o600)
    return str(pfad)


def _secret(cfg, env):
    """Gewähltes Secret und seinen Wert; ohne Auswahl das erste vorhandene. Der Wert wird nie ausgegeben."""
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
    return '"' + str(wert).replace('"', "") + '"'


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
        url = f"ftps://{cfg['host']}:{port}" if port == 990 else f"ftp://{cfg['host']}:{port}"
    if keyfile:
        cmds.append(f"open -u {user}, {url}")
    else:
        cmds.append(f"open --env-password -u {user} {url}")
    return cmds


def _lftp_mirror(cfg, verfahren, port, user, keyfile, known_hosts, lokal, fern, dry):
    mirror = ["mirror", "--reverse", "--verbose", "--delete"]
    if dry:
        mirror.append("--dry-run")
    mirror += [_q(lokal), _q(fern)]
    cmds = _lftp_basis(cfg, verfahren, port, user, keyfile, known_hosts) + [" ".join(mirror)]
    return ["lftp", "-c", "; ".join(cmds)]


def _lftp_cls(cfg, verfahren, port, user, keyfile, known_hosts, fern):
    cmds = _lftp_basis(cfg, verfahren, port, user, keyfile, known_hosts) + [f"cls -1 -a -- {_q(fern)}"]
    return ["lftp", "-c", "; ".join(cmds)]


def _rsync(cfg, port, user, keyfile, known_hosts, lokal, fern, dry):
    ssh = ["ssh", "-p", str(port)] + _ssh_optionen(keyfile, known_hosts)
    args = ["rsync", "-a", "--itemize-changes", "--delete"]
    if dry:
        args.append("--dry-run")
    args += ["-e", " ".join(ssh), f"{lokal.rstrip('/')}/", f"{user}@{cfg['host']}:{fern.rstrip('/')}/"]
    return args


def _sicht(fern):
    """Fernbefehl, der Markierung, Ordner und Inhalt meldet – ohne Fehler zu verschlucken.
    Ausgabe: MARKER (Markierung da), DIR (Ordner da), NODIR (Ordner fehlt), danach je Zeile ein Name."""
    return (f"if [ -f {_q(fern + '/' + MARKER)} ]; then echo MARKER; fi; "
            f"if [ -d {_q(fern)} ]; then echo DIR; ls -A {_q(fern)}; else echo NODIR; fi")


def _ssh_sicht(cfg, port, user, keyfile, known_hosts, fern, env):
    return _lauf(["ssh", "-p", str(port)] + _ssh_optionen(keyfile, known_hosts)
                 + [f"{user}@{cfg['host']}", _sicht(fern)], env)


def _namen(text):
    """Einträge aus einer Auflistung; „.“ und „..“ zählen nicht (lftp zeigt sie mit -a)."""
    namen = []
    for zeile in (text or "").splitlines():
        name = zeile.strip().rstrip("/").split("/")[-1]
        if name and name not in (".", ".."):
            namen.append(name)
    return namen


def _lesen_lftp(cfg, verfahren, port, user, keyfile, known_hosts, fern, env):
    """(Markierung, Inhalt oder None bei Lesefehler, Meldung) für SFTP/FTPS."""
    code, text = _lauf(_lftp_cls(cfg, verfahren, port, user, keyfile, known_hosts, f"{fern}/{MARKER}"), env)
    if code is None:
        return False, None, text
    markierung = code == 0 and MARKER in _namen(text)
    code, text = _lauf(_lftp_cls(cfg, verfahren, port, user, keyfile, known_hosts, fern), env)
    if code is None:
        return markierung, None, text
    if code != 0:
        if FEHLT.search(text or ""):
            return markierung, [], ""
        return markierung, None, kuerzen(text)
    return markierung, _namen(text), ""


def _lesen_ssh(cfg, port, user, keyfile, known_hosts, fern, env):
    """(Markierung, Inhalt oder None bei Lesefehler, Meldung) für rsync über SSH."""
    code, text = _ssh_sicht(cfg, port, user, keyfile, known_hosts, fern, env)
    if code is None:
        return False, None, text
    zeilen = [z.strip() for z in (text or "").splitlines() if z.strip()]
    if code != 0 or ("DIR" not in zeilen and "NODIR" not in zeilen):
        return "MARKER" in zeilen, None, kuerzen(text or f"ssh endete mit {code}")
    markierung = "MARKER" in zeilen
    if "NODIR" in zeilen:
        return markierung, [], ""
    return markierung, [z for z in zeilen if z not in ("MARKER", "DIR", "NODIR")], ""


def _fern_stand(cfg, verfahren, port, user, keyfile, known_hosts, fern, env):
    if verfahren == "rsync":
        return _lesen_ssh(cfg, port, user, keyfile, known_hosts, fern, env)
    return _lesen_lftp(cfg, verfahren, port, user, keyfile, known_hosts, fern, env)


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
    if not HOST_MUSTER.match(cfg["host"]):
        return ergebnis(FEHLER, "Server fehlt oder ist ungültig: Name oder Adresse ohne Leerzeichen, ; ! oder "
                                 "Anführungszeichen eintragen.", steps)
    if not BENUTZER_MUSTER.match(user):
        return ergebnis(FEHLER, "Benutzer fehlt oder ist ungültig: ohne Leerzeichen, ; ! oder Anführungszeichen.",
                        steps)
    verfahren = _verfahren(cfg)
    if not verfahren:
        return ergebnis(FEHLER, "Verfahren unbekannt: sftp, ftps oder rsync wählen.", steps)
    port = _port(cfg, verfahren)
    if not port:
        return ergebnis(FEHLER, "Port ist keine Zahl zwischen 1 und 65535.", steps)
    fern, fehler = _pfad(cfg)
    if not fern:
        return ergebnis(FEHLER, fehler, steps)
    eintrag = ""
    if verfahren in ("sftp", "rsync"):
        eintrag, fehler = _host_eintrag(cfg, cfg["host"], port)
        if not eintrag:
            return ergebnis(WARNUNG, fehler, steps)
    secret_name, secret_wert = _secret(cfg, os.environ)
    if not secret_name:
        return ergebnis(WARNUNG, "Kein Secret in der Umgebung: SFTP_KEY (Schlüssel) oder SFTP_PASSWORD (Passwort) "
                                 "anlegen und im Ziel auswählen.", steps)
    if verfahren == "ftps" and secret_name == "SFTP_KEY":
        return ergebnis(WARNUNG, "FTPS braucht SFTP_PASSWORD (Passwort mit Zertifikatsprüfung); SFTP_KEY gilt für "
                                 "SFTP und rsync.", steps)
    if verfahren == "rsync" and secret_name == "SFTP_PASSWORD":
        return ergebnis(WARNUNG, "rsync über SSH braucht SFTP_KEY; ein Passwort geht dabei nicht.", steps)
    if verfahren != "rsync" and not shutil.which("lftp"):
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

        known_hosts = _known_hosts_datei(home, eintrag) if eintrag else ""
        if secret_name == "SFTP_KEY":
            keyfile = str(Path(home) / "id_key")
            Path(keyfile).write_text(str(secret_wert).rstrip("\n") + "\n", encoding="utf-8")
            os.chmod(keyfile, 0o600)
        env = _umgebung(home, secret_name, secret_wert)
        ort = f"{cfg['host']}:{fern}"

        markierung, inhalt, meldung = _fern_stand(cfg, verfahren, port, user, keyfile, known_hosts, fern, env)
        if inhalt is None:
            steps.append(schritt("Zielordner", FEHLER, meldung))
            return ergebnis(FEHLER, f"Zielordner {ort} ist nicht lesbar: {meldung}. Es wird nichts übertragen und "
                                    "nichts gelöscht.", steps)
        if not markierung and inhalt:
            text = (f"Zielordner {ort} ist nicht leer und trägt keine Markierung {MARKER} von GhostWriter: "
                    "es wird nichts gelöscht oder überschrieben. Einen eigenen, leeren Ordner eintragen.")
            steps.append(schritt("Zielordner", FEHLER, text))
            return ergebnis(WARNUNG if not apply else FEHLER, text, steps)
        steps.append(schritt("Zielordner", OK, f"{ort} " + ("ist leer." if not inhalt else f"trägt {MARKER}.")))

        if verfahren == "rsync":
            args = _rsync(cfg, port, user, keyfile, known_hosts, str(out), fern, not apply)
        else:
            args = _lftp_mirror(cfg, verfahren, port, user, keyfile, known_hosts, str(out), fern, not apply)

        code, text = _lauf(args, env)
        if code is None:
            steps.append(schritt("Übertragung", WARNUNG, kuerzen(text)))
            return ergebnis(WARNUNG, kuerzen(text), steps)
        if code != 0:
            steps.append(schritt("Übertragung", FEHLER, kuerzen(text)))
            return ergebnis(FEHLER, f"{verfahren} endete mit {code}: {kuerzen(text)}", steps)
        geloescht = _gezaehlt(text, r"^(rm\b|Removing old file|\*deleting)")
        if apply:
            message = (f"{len(dateien)} Dateien nach {ort} übertragen"
                       + (f", {geloescht} gelöscht." if geloescht else "."))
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
