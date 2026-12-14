#!/usr/bin/env python3
"""Netz für Karten und Geocoding (Q229, #1169): Hostliste, Freigabe, Probe und Meldung.

Die Hosts stehen an genau einer Stelle (`HOSTS`). Jeder Aufruf nennt bei einer
Sperre den Dienst, die Hosts und den Ort der Freigabe (Muster von #958).
Ohne `plugins.guide.network: true` im Buch wird nichts gesendet.
"""
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

USER_AGENT = "GhostWriter-guide/0.3.0 (+https://github.com/ploeffler/GhostWriter)"
TIMEOUT = 20

HOSTS = {
    "karte": ("tile.openstreetmap.org", "OpenStreetMap-Kartenkacheln"),
    "geocode": ("nominatim.openstreetmap.org", "Nominatim-Geocoding (OpenStreetMap)"),
}


class NetworkError(RuntimeError):
    """Netz gesperrt oder nicht freigegeben; die Meldung nennt Host und Freigabe."""


def approved(book):
    """Hat das Buch den Netzzugriff des Plugins ausdrücklich freigegeben?"""
    path = Path(book) / "ghostwriter.yml"
    if not path.is_file():
        return False
    try:
        config = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return False
    guide = ((config.get("plugins") or {}).get("guide") or {})
    return isinstance(guide, dict) and guide.get("network") is True


def hosts_text():
    lines = ["| Dienst | Host |", "|---|---|"]
    lines += [f"| {label} | `{host}` |" for host, label in HOSTS.values()]
    return "\n".join(lines)


def blocked_message(hosts=None):
    """Verständliche Meldung mit Dienst, Hosts und Ort der Freigabe (#958)."""
    wanted = [HOSTS[key] for key in (hosts or HOSTS)]
    names = ", ".join(f"`{host}` ({label})" for host, label in wanted)
    return (
        f"Netz nicht freigegeben oder gesperrt: {names}. "
        "Trage die Hosts in der Cloud-Umgebung ein (Claude: Projekteinstellungen → Cloud-Umgebung → "
        "Zahnrad → Allowed domains; Wildcards `*.` für Unteradressen; „Allow package managers“ angehakt "
        "lassen). Im Buch zusätzlich `plugins.guide.network: true` setzen. Ohne Freigabe wird nichts gesendet. "
        "GitHub-Actions-Läufe haben offenes Netz und brauchen das nicht."
    )


def fetch(url, timeout=TIMEOUT):
    """Eine Adresse abrufen; Fehler werden als NetworkError mit Host und Freigabe gemeldet."""
    request = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "image/png,application/json;q=0.9,*/*;q=0.1",
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        host = urllib.parse.urlsplit(url).hostname or url
        raise NetworkError(f"{host}: HTTP {error.code}. {blocked_message_for(host)}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        host = urllib.parse.urlsplit(url).hostname or url
        reason = getattr(error, "reason", error)
        raise NetworkError(f"{host}: {reason}. {blocked_message_for(host)}") from None


def blocked_message_for(host):
    key = next((k for k, (h, _) in HOSTS.items() if h == host), None)
    return blocked_message([key] if key else [])


def _tile_url():
    return f"https://{HOSTS['karte'][0]}/0/0/0.png"


def _geocode_url():
    query = urllib.parse.urlencode({"q": "Triest", "format": "jsonv2", "limit": 1})
    return f"https://{HOSTS['geocode'][0]}/search?{query}"


def probe(kind, fetch=fetch):
    """Ein günstiger Probeaufruf je Host. Gibt (ok, Meldung) zurück."""
    if kind not in HOSTS:
        raise ValueError(f"Unbekannter Dienst: {kind}")
    host, label = HOSTS[kind]
    url = _tile_url() if kind == "karte" else _geocode_url()
    try:
        data = fetch(url)
    except NetworkError as error:
        return False, str(error)
    if kind == "karte":
        ok = data[:8] == b"\x89PNG\r\n\x1a\n"
        return ok, f"{host}: {'erreichbar (PNG)' if ok else 'antwortet, aber ohne PNG'}"
    try:
        ok = isinstance(json.loads(data.decode("utf-8")), list)
    except (ValueError, UnicodeDecodeError):
        ok = False
    return ok, f"{host}: {'erreichbar (JSON)' if ok else 'antwortet, aber ohne gültiges JSON'}"


def probe_all(fetch=fetch):
    """[(kind, ok, Meldung)] für alle Hosts; ohne Freigabe, ohne Manuskripttext."""
    return [(kind, *probe(kind, fetch)) for kind in HOSTS]
