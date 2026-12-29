"""Ziel WordPress des Plugins publish (#1329, Q588): freigegebene Inhalte per REST-API als Seiten oder Beiträge.

Quelle sind wie bei der Website nur abgeschlossene Abschnitte (`public.show` des Buchs, Abschnittsfreigabe im Kern).
Die Gliederung folgt der Bibliothek: Region → Buch → Kapitel → Abschnitt → Unterabschnitt. Bei `form: seiten`
entsteht sie über Elternseiten, bei `form: beitraege` über verschachtelte Kategorien, denen die von WordPress
zurückgegebene Kennung zugeordnet wird. Je Bibliothek gelten Form, Tiefe und Nummerierung; ein Buch darf mit
`books` abweichen. Ankündigungen sind kurze Beiträge; bei Beiträgen entfallen sie, weil die Beiträge selbst die
Ankündigung sind.

Eigentumsregel (#925, d-014): Der Lauf fasst nur Seiten und Beiträge des eigenen Benutzers im eigenen Teilbaum an.
Ist ein Slug belegt oder gehört eine Seite einem anderen Benutzer, bricht der Lauf mit einer Meldung ab. Zurückgezogenes
kommt in den Papierkorb, nie endgültig weg. Ein Probelauf schreibt nichts.

Grenzen: Bilder im Text werden nicht in die Mediathek übertragen; HTML im Text wird als Text übernommen. Beides nennt
der Lauf. Ein Wechsel von Form oder Tiefe ändert die Adressen; alte Seiten und Beiträge kommen in den Papierkorb,
Kategorien bleiben stehen.

Konfiguration (assistant.yml → plugins.publish.config.targets.wordpress): address, user, region, form, depth, numbers,
announcements, books. Secret (nur als Umgebungsvariable, nie in der Ausgabe): WP_APP_PASSWORD.
"""
import base64
import html
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

from _schnittstelle import FEHLER, OK, WARNUNG, ergebnis, kuerzen, main, schritt

NAME = "wordpress"
SECRET = "WP_APP_PASSWORD"
SEITEN, BEITRAEGE = "seiten", "beitraege"
FORMEN = (SEITEN, BEITRAEGE)
TIEFEN = ("kapitel", "abschnitt", "unterabschnitt")
NAMESPACE = "refs/remotes/origin"
JE_ABFRAGE = 100
MAX_SEITEN = 50
VERSUCHE = 3
VERWALTET = "verwaltet von GhostWriter"


def slug(text, grenze=80):
    """WordPress-Slug: klein, ohne Umlaute, nur a-z, 0-9 und Bindestrich."""
    text = str(text or "").replace("ß", "ss").replace("ẞ", "SS")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return (text[:grenze].rstrip("-") or "teil")


def zahl_slug(number):
    return str(number).replace(".", "-")


class WpFehler(Exception):
    """Fehler der REST-Antwort; `state` sagt, ob es ein Hinweis (Voraussetzung fehlt) oder ein Fehler ist."""

    def __init__(self, message, state=FEHLER):
        super().__init__(message)
        self.state = state


class _KeineWeiterleitung(urllib.request.HTTPRedirectHandler):
    """Weiterleitungen nicht folgen: urllib schickt den Authorization-Kopf sonst an das neue Ziel."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise WpFehler(f"Die Adresse leitet weiter nach {newurl}; bitte diese Adresse eintragen.", WARNUNG)


class Wp:
    """Kleiner REST-Client: nur HTTPS (Ausnahme 127.0.0.1 für Tests), Anwendungspasswort als Basic-Auth,
    Meldungen ohne Secret, keine Weiterleitungen, Wiederholung bei 429 und 5xx mit wachsender Wartezeit."""

    def __init__(self, address, user, password, timeout=30):
        address = str(address or "").strip().rstrip("/")
        teile = urllib.parse.urlsplit(address)
        if teile.scheme != "https" and teile.hostname not in ("127.0.0.1", "localhost"):
            raise WpFehler("Die Adresse muss mit https:// beginnen (nur 127.0.0.1 ist für Tests ohne TLS erlaubt).")
        if not teile.hostname:
            raise WpFehler("Die Adresse ist keine gültige Webadresse.")
        self.basis = address + "/wp-json/wp/v2"
        self.geheim = str(password or "")
        token = base64.b64encode(f"{user}:{self.geheim}".encode("utf-8")).decode("ascii")
        self.kopf = {"Authorization": "Basic " + token, "Content-Type": "application/json",
                     "Accept": "application/json", "User-Agent": "GhostWriter-publish"}
        self.timeout = timeout
        self.opener = urllib.request.build_opener(_KeineWeiterleitung())

    def maskiere(self, text):
        text = str(text or "")
        if self.geheim:
            text = text.replace(self.geheim, "***")
        return re.sub(r"(?i)basic\s+[A-Za-z0-9+/=]+", "Basic ***", text)

    def anfrage(self, method, pfad, params=None, daten=None):
        return self.anfrage_voll(method, pfad, params, daten)[0]

    def anfrage_voll(self, method, pfad, params=None, daten=None):
        """Wie `anfrage`, gibt zusätzlich die Antwortköpfe zurück (für `X-WP-TotalPages`)."""
        sauber = {k: v for k, v in (params or {}).items() if v is not None}
        url = self.basis + pfad + (("?" + urllib.parse.urlencode(sauber, doseq=True)) if sauber else "")
        koerper = json.dumps(daten, ensure_ascii=False).encode("utf-8") if daten is not None else None
        letzter = ""
        for versuch in range(VERSUCHE):
            req = urllib.request.Request(url, data=koerper, method=method, headers=self.kopf)
            try:
                with self.opener.open(req, timeout=self.timeout) as antwort:
                    roh = antwort.read().decode("utf-8", "replace")
                    return (json.loads(roh) if roh.strip() else {}), dict(antwort.headers)
            except urllib.error.HTTPError as exc:
                roh = exc.read().decode("utf-8", "replace")[:400]
                try:
                    meldung = json.loads(roh).get("message") or roh
                except (ValueError, TypeError, AttributeError):
                    meldung = roh
                letzter = self.maskiere(f"WordPress antwortet {exc.code}: {kuerzen(meldung, 200)}")
                if exc.code in (401, 403):
                    raise WpFehler(letzter + " – Benutzer und Anwendungspasswort prüfen; Sicherheits-Plugins können "
                                              "Anwendungspasswörter abschalten.", WARNUNG) from None
                if exc.code in (429, 500, 502, 503, 504) and versuch + 1 < VERSUCHE:
                    time.sleep(2 ** versuch)
                    continue
                raise WpFehler(letzter) from None
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                letzter = self.maskiere(f"WordPress ist nicht erreichbar ({type(exc).__name__}: {exc})")
                if versuch + 1 < VERSUCHE:
                    time.sleep(2 ** versuch)
                    continue
                raise WpFehler(letzter) from None
        raise WpFehler(letzter or "WordPress antwortet nicht.")

    def alle(self, pfad, params=None):
        """Alle Einträge einer Liste. WordPress nennt die Seitensumme in `X-WP-TotalPages`; ohne diesen Kopf
        (fremde REST-Schicht) gilt: eine volle Seite bedeutet eine weitere. Mehr als `MAX_SEITEN` Seiten sind ein
        Fehler, kein stilles Abschneiden (bei genau 100 Einträgen antwortet WordPress sonst mit 400)."""
        out, seite, gesamt = [], 1, None
        while True:
            teil, kopf = self.anfrage_voll("GET", pfad, {**(params or {}), "per_page": JE_ABFRAGE, "page": seite})
            if not isinstance(teil, list):
                return out
            out.extend(teil)
            if gesamt is None:
                roh = str(next((v for k, v in kopf.items() if k.lower() == "x-wp-totalpages"), "") or "").strip()
                if roh.isdigit():
                    gesamt = int(roh)
                    if gesamt > MAX_SEITEN:
                        raise WpFehler(f"WordPress meldet {gesamt} Seiten; die Obergrenze liegt bei "
                                       f"{MAX_SEITEN * JE_ABFRAGE} Einträgen. Nichts geändert – bitte den Teilbaum "
                                       "verkleinern oder die Obergrenze im Programm anheben.")
            if gesamt is not None:
                if seite >= gesamt:
                    return out
            elif len(teil) < JE_ABFRAGE:
                return out
            elif seite >= MAX_SEITEN:
                raise WpFehler(f"Mehr als {MAX_SEITEN * JE_ABFRAGE} Einträge ohne Seitensumme; nichts geändert.")
            seite += 1


# ---------------------------------------------------------------- Markdown → HTML (ohne fremde Pakete)

BILD = re.compile(r"!\[[^\]]*\]\([^)]*\)")
ROH_HTML = re.compile(r"(?m)^\s*<(?:/?[a-zA-Z][^>]*)>")


def _inline(text, zaehler):
    """Zeileninhalt zu HTML: Code, Links, fett und kursiv; Bilder werden gezählt und übergangen."""
    def ohne_bild(_m):
        zaehler["bilder"] = zaehler.get("bilder", 0) + 1
        return ""

    text = BILD.sub(ohne_bild, text)
    text = html.escape(text, quote=False)
    codes = []

    def code(m):
        codes.append(html.escape(m.group(1), quote=False))
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", code, text)

    def link(m):
        label, ziel = m.group(1), m.group(2).replace("&amp;", "&")
        if not re.match(r"(?i)^(https?://|mailto:|#|/)", ziel):
            return label
        return f'<a href="{html.escape(ziel, quote=True)}">{label}</a>'

    text = re.sub(r"\[([^\]]+)\]\((?:<)?([^)\s>]+)(?:>)?\)", link, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"(?<!_)_([^_\n]+)_(?!_)", r"<em>\1</em>", text)
    text = re.sub(r"~~(.+?)~~", r"<del>\1</del>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codes[int(m.group(1))]}</code>", text)


def _tabelle(zeilen, zaehler):
    kopf = [z.strip() for z in zeilen[0].strip().strip("|").split("|")]
    th = "".join(f"<th>{_inline(z, zaehler)}</th>" for z in kopf)
    rows = []
    for zeile in zeilen[2:]:
        zellen = [z.strip() for z in zeile.strip().strip("|").split("|")]
        rows.append("<tr>" + "".join(f"<td>{_inline(z, zaehler)}</td>" for z in zellen) + "</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def _liste(zeilen, i, zaehler):
    """Liste rekursiv nach Einrückung; gibt (html, nächste Zeile) zurück. Folgestriche gehören zum letzten Punkt."""
    def eintrag(zeile):
        return re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$", zeile)

    def ab(einzug):
        nonlocal i
        art, punkte = None, []
        while i < len(zeilen):
            m = eintrag(zeilen[i])
            if m:
                tiefe = len(m.group(1).replace("\t", "    "))
                if tiefe < einzug:
                    break
                if tiefe > einzug:
                    unter, i = ab(tiefe)
                    if punkte:
                        punkte[-1] = (punkte[-1][0], punkte[-1][1] + unter)
                    continue
                neu = "ol" if m.group(2)[0].isdigit() else "ul"
                if art is None:
                    art = neu
                if neu != art:
                    break
                punkte.append((_inline(m.group(3), zaehler), ""))
                i += 1
                continue
            if punkte and zeilen[i].strip() and zeilen[i].startswith(("  ", "\t")):
                text, unter = punkte[-1]
                punkte[-1] = (text + " " + _inline(zeilen[i].strip(), zaehler), unter)
                i += 1
                continue
            break
        return f"<{art or 'ul'}>" + "".join(f"<li>{text}{unter}</li>" for text, unter in punkte) + f"</{art or 'ul'}>", i

    return ab(len(eintrag(zeilen[i]).group(1).replace("\t", "    ")))


def _block(zeilen, verschiebung, zaehler):
    """Absätze, Überschriften, Listen, Zitate, Tabellen und Code; alles andere wird Absatztext."""
    out, i = [], 0
    while i < len(zeilen):
        zeile = zeilen[i]
        if not zeile.strip():
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", zeile)
        if m:
            stufe = min(6, len(m.group(1)) + verschiebung)
            out.append(f'<h{stufe} id="{html.escape(slug(m.group(2)), quote=True)}">'
                       f"{_inline(m.group(2), zaehler)}</h{stufe}>")
            i += 1
            continue
        if re.match(r"^\s*(```|~~~)", zeile):
            fence = zeile.strip()[:3]
            i += 1
            code = []
            while i < len(zeilen) and not zeilen[i].strip().startswith(fence):
                code.append(zeilen[i])
                i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(code), quote=False) + "</code></pre>")
            continue
        if re.match(r"^\s*(?:\*\s*\*\s*\*|(?:---+|___+))\s*$", zeile):
            out.append("<hr>")
            i += 1
            continue
        if zeile.lstrip().startswith(">"):
            zitat = []
            while i < len(zeilen) and zeilen[i].lstrip().startswith(">"):
                zitat.append(re.sub(r"^\s*>\s?", "", zeilen[i]))
                i += 1
            out.append("<blockquote>" + _block(zitat, verschiebung, zaehler) + "</blockquote>")
            continue
        if zeile.strip().startswith("|") and i + 1 < len(zeilen) and re.match(r"^\s*\|[\s:|-]+\|\s*$", zeilen[i + 1]):
            tabelle = []
            while i < len(zeilen) and zeilen[i].strip().startswith("|"):
                tabelle.append(zeilen[i])
                i += 1
            out.append(_tabelle(tabelle, zaehler))
            continue
        if re.match(r"^\s*(?:[-*+]|\d+[.)])\s+", zeile):
            markup, i = _liste(zeilen, i, zaehler)
            out.append(markup)
            continue
        absatz = []
        while i < len(zeilen) and zeilen[i].strip() and not re.match(
                r"^(#{1,6}\s|>\s?|\s*(?:```|~~~)|\s*\||\s*(?:---+|___+|\*\s*\*\s*\*)\s*$)", zeilen[i]) and not re.match(
                r"^\s*(?:[-*+]|\d+[.)])\s+", zeilen[i]):
            absatz.append(zeilen[i].strip())
            i += 1
        if absatz:
            out.append("<p>" + _inline(" ".join(absatz), zaehler) + "</p>")
    return "".join(out)


def html_aus_markdown(text, verschiebung=1):
    """Freigegebenes Markdown als sicheres HTML. Gibt (html, grenzen) zurück; `grenzen` nennt Bilder und HTML im Text."""
    zaehler = {}
    roh = len(ROH_HTML.findall(text or ""))
    markup = _block(str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"), verschiebung, zaehler)
    grenzen = []
    if zaehler.get("bilder"):
        grenzen.append(f"{zaehler['bilder']} Bild(er) im Text nicht übertragen")
    if roh:
        grenzen.append(f"{roh} Zeile(n) HTML im Text als Text übernommen")
    return markup, grenzen


# ---------------------------------------------------------------- Freigegebene Inhalte aus dem Kern

class Kern:
    """Liest die Bibliothek mit den Kernskripten: Buch-Branches, Freigaben, Abschnittstexte. Übernommen werden nur
    abgeschlossene Abschnitte, unabhängig von `public.content` der Website."""

    def __init__(self, library):
        self.library = Path(library).resolve()
        scripte = self.library / "scripts"
        if not (scripte / "build_site.py").is_file():
            raise WpFehler("Die Bibliothek hat keine Kernskripte (scripts/build_site.py fehlt); Programmstand aktualisieren.")
        sys.path.insert(0, str(scripte))
        import build_site  # noqa: E402
        import assemble  # noqa: E402
        from render_view import number_headings  # noqa: E402
        self.build_site, self.assemble, self.number_headings = build_site, assemble, number_headings
        self.grenzen = []

    def buecher(self):
        """({buecher}, {weggelassen, unfreigegeben, uebergangen}) aus den Buch-Branches; nur `public.show: true`.

        `public.content` gilt auch hier (build_site.py): `approved` und `draft` = nur abgeschlossene Abschnitte,
        `excerpt` = dieselbe Auswahl wie die Website (nur das erste Kapitel mit Text), `listing` = nur Buchseite ohne
        Text. `edition` (Stand der letzten Auflage) kann dieses Ziel nicht sauber lesen und übergeht das Buch; ein
        unbekannter Wert ebenso. Nie geht der volle Text eines Buchs ohne Freigabe ins Netz."""
        with tempfile.TemporaryDirectory() as work:
            config, entries = self.build_site.discover(self.library, NAMESPACE, work)
            self.konfig = config
            if not entries:
                raise WpFehler("Keine Buch-Branches gefunden; nichts geändert. Bitte prüfen, ob der Klon vollständig ist "
                               "(`refs/remotes/origin/buch/*`) und ob die Bibliothek Bücher hat.", WARNUNG)
            buecher, weggelassen, unfreigegeben, uebergangen = [], 0, 0, 0
            for eintrag in entries:
                base, bcfg = self.assemble.load(eintrag["dir"])
                pub = self.build_site.public_block(bcfg)
                if pub.get("show") is not True:
                    weggelassen += 1
                    continue
                project = bcfg.get("project") or {}
                titel = project.get("title") or project.get("working_title") or eintrag["slug"]
                roh = pub.get("content")
                mode = "approved" if roh in (None, "", "approved", "draft") else str(roh)
                if mode not in ("approved", "excerpt", "listing"):
                    self.grenzen.append(f"{titel}: Inhalt „{roh}“ wird nicht veröffentlicht, Buch übergangen")
                    uebergangen += 1
                    continue
                feingliederung = bool(((bcfg.get("structure") or {}).get("subsections")))
                buch = {"slug": eintrag["slug"], "title": titel, "mode": mode,
                        "short": str(project.get("description_short") or ""),
                        "description": str(project.get("description") or ""),
                        "numbered": self.number_headings(bcfg), "chapters": []}
                for ci, chapter in (enumerate(((bcfg.get("structure") or {}).get("chapters") or []), start=1)
                                    if mode != "listing" else ()):
                    try:
                        subtitle, _ = self.assemble.readme_parts(base, chapter)
                    except (OSError, yaml.YAMLError, KeyError):
                        subtitle = ""
                    sections = []
                    for si, section in enumerate(chapter.get("sections") or [], start=1):
                        sichtbar = section.get("public") if isinstance(section.get("public"), bool) else chapter.get("public")
                        if sichtbar is False or not section.get("path"):
                            continue
                        try:
                            head, _, _, manuscript = self.assemble.section_file(base, section)
                        except (OSError, yaml.YAMLError, KeyError, AttributeError):
                            continue
                        if not manuscript.strip() or not self.assemble.section_approved(base, section, head, manuscript):
                            unfreigegeben += 1
                            continue
                        sections.append(self._abschnitt(ci, si, section, head,
                                                        self.build_site.clean_markdown(manuscript), feingliederung))
                    if sections:
                        buch["chapters"].append({"number": ci, "title": chapter.get("title") or f"Kapitel {ci}",
                                                 "subtitle": subtitle, "sections": sections})
                        if mode == "excerpt":   # wie die Website: nur das erste Kapitel mit Text
                            break
                if mode == "listing" or buch["chapters"]:
                    buecher.append(buch)
            return buecher, {"weggelassen": weggelassen, "unfreigegeben": unfreigegeben,
                             "uebergangen": uebergangen}

    def _abschnitt(self, ci, si, section, head, text, feingliederung=False):
        title = head.get("title") or section.get("title") or f"Abschnitt {ci}.{si}"
        number = f"{ci}.{si}"
        intro, unterabschnitte = text, []
        if feingliederung and re.search(r"(?m)^###\s+", text):
            teile = re.split(r"(?m)^###\s+", text)
            intro = teile[0].strip()
            for k, teil in enumerate(teile[1:], start=1):
                lines = teil.split("\n")
                u_titel = lines[0].strip()
                markup, grenzen = html_aus_markdown("\n".join(lines[1:]).strip())
                self.grenzen.extend(f"{title} (Unterabschnitt {u_titel}): {x}" for x in grenzen)
                unterabschnitte.append({"number": f"{number}.{k}", "title": u_titel,
                                        "anchor": f"{zahl_slug(number)}-{k}-{slug(u_titel)}", "markup": markup})
        markup, grenzen = html_aus_markdown(intro)
        self.grenzen.extend(f"{title}: {x}" for x in grenzen)
        return {"number": number, "title": title, "anchor": f"{zahl_slug(number)}-{slug(title)}",
                "text": intro, "markup": markup, "subsections": unterabschnitte, "grenzen": grenzen}


# ---------------------------------------------------------------- Lauf

class Lauf:
    def __init__(self, wp, apply, cfg, region_slug, region_titel):
        self.wp, self.apply, self.cfg = wp, apply, cfg
        self.region_slug, self.region_titel = region_slug, region_titel
        self.region_id = None
        self.ich = None
        self.schritte, self.grenzen, self.warnungen = [], [], []
        self.angelegt = self.geaendert = self.gleich = self.papierkorb = 0
        self.kategorien = {}
        self.beitrag_ids, self.ankuendigung_ids = set(), set()
        self.ankuendigungen = []
        self.ankuendigung_kat = None
        self.seiten_soll = set()
        self.formen = {}

    # ---- Einstellungen
    def einstellung(self, buch, key, vorgabe):
        books = self.cfg.get("books") if isinstance(self.cfg.get("books"), dict) else {}
        werte = books.get(buch["slug"]) if isinstance(books.get(buch["slug"]), dict) else {}
        wert = werte.get(key)
        return wert if wert not in (None, "") else self.cfg.get(key, vorgabe)

    def form(self, buch):
        wert = self.einstellung(buch, "form", SEITEN)
        return wert if wert in FORMEN else SEITEN

    def tiefe(self, buch):
        wert = self.einstellung(buch, "depth", "kapitel")
        if wert not in TIEFEN:
            wert = "kapitel"
        if wert == "unterabschnitt" and not any(s["subsections"] for c in buch["chapters"] for s in c["sections"]):
            self.grenzen.append(f"{buch['title']}: keine Feingliederung, Tiefe bleibt bei „abschnitt“")
            wert = "abschnitt"
        return wert

    def nummern(self, buch):
        wert = self.einstellung(buch, "numbers", "buch")
        if wert == "ja":
            return True
        return False if wert == "nein" else bool(buch["numbered"])

    def titel(self, buch, number, title):
        return f"{number} {title}".strip() if self.nummern(buch) else title

    def fuss(self):
        return f'<p class="gw-verwaltet">{VERWALTET} ({html.escape(self.region_titel, quote=False)})</p>'

    # ---- Seiten
    def seite_finden(self, slug_, parent):
        treffer = self.wp.alle("/pages", {"slug": slug_, "parent": parent, "status": "any", "context": "edit"})
        return treffer[0] if treffer else None

    @staticmethod
    def _titel_text(seite):
        title = seite.get("title")
        return str(title.get("raw") or title.get("rendered") or "") if isinstance(title, dict) else str(title or "")

    def seite_sichern(self, slug_, titel, parent, body, order, hat_kinder=False):
        if parent is None:   # Elternseite ist im Probelauf nur geplant
            self.angelegt += 1
            return {"id": None, "link": "", "created": True, "changed": True}
        gefunden = self.seite_finden(slug_, parent)
        if gefunden:
            if gefunden.get("author") != self.ich:
                raise WpFehler(f"Die Seite „{slug_}“ gehört einem anderen Benutzer; der Lauf fasst nur eigene Seiten an.")
            ist = str((gefunden.get("content") or {}).get("raw") or "")
            if VERWALTET not in ist:
                raise WpFehler(f"Die Seite „{slug_}“ wurde von Hand angelegt (Hinweis „{VERWALTET}“ fehlt); der Lauf "
                               "ändert nur eigene verwaltete Seiten.")
            neu = body + self.fuss()
            if hat_kinder:   # das Inhaltsverzeichnis der Elternseite kommt erst nach den Kindern
                gleich = ist.startswith(body) and VERWALTET in ist
            else:
                gleich = ist.strip() == neu.strip()
            if gleich and self._titel_text(gefunden) == titel:
                self.gleich += 1
                return {"id": gefunden["id"], "link": gefunden.get("link", ""), "created": False, "changed": False}
            self.geaendert += 1
            link = gefunden.get("link", "")
            if self.apply:
                antwort = self.wp.anfrage("POST", f"/pages/{gefunden['id']}",
                                          daten={"title": titel, "content": neu, "menu_order": order})
                self._slug_pruefen(antwort, slug_)
                link = antwort.get("link", link)
            return {"id": gefunden["id"], "link": link, "created": False, "changed": True}
        self.angelegt += 1
        if not self.apply:
            return {"id": None, "link": "", "created": True, "changed": True}
        antwort = self.wp.anfrage("POST", "/pages", daten={"title": titel, "slug": slug_, "parent": parent,
                                                           "content": body + self.fuss(), "status": "publish",
                                                           "menu_order": order})
        self._slug_pruefen(antwort, slug_)
        return {"id": antwort["id"], "link": antwort.get("link", ""), "created": True, "changed": True}

    def _slug_pruefen(self, antwort, slug_):
        if str(antwort.get("slug") or "") != slug_:
            raise WpFehler(f"WordPress hat den Slug „{slug_}“ in „{antwort.get('slug')}“ geändert; die Adresse ist "
                           "belegt. Nichts weiter geändert – bitte die Region prüfen oder die belegende Seite entfernen.")

    def seiten_baum(self, knoten, parent, ergebnisse, pfad=()):
        """Inhalt sichern, Kinder sichern, dann das Inhaltsverzeichnis der Elternseite nachziehen."""
        pfad = pfad + (knoten["slug"],)
        rec = self.seite_sichern(knoten["slug"], knoten["title"], parent, knoten["body"], knoten.get("order", 0),
                                 hat_kinder=bool(knoten["children"]))
        ergebnisse[pfad] = rec
        kinder = []
        for kind in knoten["children"]:
            kinder.append((kind["title"], self.seiten_baum(kind, rec["id"], ergebnisse, pfad)))
        if kinder and self.apply and rec["id"]:
            links = "".join(f'<li><a href="{html.escape(k["link"], quote=True)}">{html.escape(t, quote=False)}</a></li>'
                            for t, k in kinder if k["link"])
            if links:
                neu = knoten["body"] + f"<ul>{links}</ul>" + self.fuss()
                ist = self.seite_finden(knoten["slug"], parent)
                if ist and str((ist.get("content") or {}).get("raw") or "").strip() != neu.strip():
                    self.wp.anfrage("POST", f"/pages/{rec['id']}", daten={"content": neu})
                    rec["changed"] = True
        return rec

    # ---- Kategorien und Beiträge
    def kategorie(self, pfad, name, parent):
        key = "/".join(pfad)
        if key in self.kategorien:
            return self.kategorien[key]
        slug_ = slug("-".join(pfad))
        treffer = self.wp.alle("/categories", {"slug": slug_, "parent": parent, "context": "edit"})
        if treffer:
            if int(treffer[0].get("parent") or 0) != int(parent or 0):
                raise WpFehler(f"Die Kategorie „{slug_}“ gehört nicht zum eigenen Baum; der Lauf fasst nur eigene "
                               "Kategorien an.")
            self.kategorien[key] = treffer[0]["id"]
            return treffer[0]["id"]
        if not self.apply:
            self.kategorien[key] = None
            return None
        antwort = self.wp.anfrage("POST", "/categories", daten={"name": name, "slug": slug_, "parent": parent or 0})
        if str(antwort.get("slug") or "") != slug_:
            raise WpFehler(f"WordPress hat den Kategorie-Slug „{slug_}“ in „{antwort.get('slug')}“ geändert; die "
                           "Adresse ist belegt. Nichts weiter geändert.")
        self.kategorien[key] = antwort["id"]
        return antwort["id"]

    def beitrag_sichern(self, slug_, titel, kategorien, body):
        treffer = self.wp.alle("/posts", {"slug": slug_, "status": "any", "context": "edit"})
        eigene = {k for k in self.kategorien.values() if k}
        if treffer:
            gefunden = treffer[0]
            if gefunden.get("author") != self.ich:
                raise WpFehler(f"Der Beitrag „{slug_}“ gehört einem anderen Benutzer; der Lauf fasst nur eigene "
                               "Beiträge an.")
            if not (set(gefunden.get("categories") or []) & eigene):
                raise WpFehler(f"Der Beitrag „{slug_}“ liegt nicht in den eigenen Kategorien; der Lauf fasst nur den "
                               "eigenen Teilbaum an.")
            ist = str((gefunden.get("content") or {}).get("raw") or "")
            if VERWALTET not in ist:
                raise WpFehler(f"Der Beitrag „{slug_}“ wurde von Hand angelegt (Hinweis „{VERWALTET}“ fehlt); der Lauf "
                               "ändert nur eigene verwaltete Beiträge.")
            if ist.strip() == (body + self.fuss()).strip():
                self.gleich += 1
                rec = {"id": gefunden["id"], "link": gefunden.get("link", ""), "created": False, "changed": False}
            else:
                self.geaendert += 1
                link = gefunden.get("link", "")
                if self.apply:
                    antwort = self.wp.anfrage("POST", f"/posts/{gefunden['id']}",
                                              daten={"title": titel, "content": body + self.fuss(),
                                                     "categories": [k for k in kategorien if k]})
                    link = antwort.get("link", link)
                rec = {"id": gefunden["id"], "link": link, "created": False, "changed": True}
        else:
            self.angelegt += 1
            if not self.apply:
                rec = {"id": None, "link": "", "created": True, "changed": True}
            else:
                antwort = self.wp.anfrage("POST", "/posts", daten={"title": titel, "slug": slug_,
                                                                   "content": body + self.fuss(), "status": "publish",
                                                                   "categories": [k for k in kategorien if k]})
                if str(antwort.get("slug") or "") != slug_:
                    raise WpFehler(f"WordPress hat den Slug „{slug_}“ in „{antwort.get('slug')}“ geändert; die Adresse "
                                   "ist belegt. Nichts weiter geändert.")
                rec = {"id": antwort["id"], "link": antwort.get("link", ""), "created": True, "changed": True}
        if rec["id"]:
            self.beitrag_ids.add(rec["id"])
        return rec

    # ---- Ankündigungen
    def ankuendigung(self, titel, link, slug_):
        if not self.apply or not link:
            return
        slug_ = f"{slug_}-{time.strftime('%Y-%m-%d', time.gmtime())}"
        treffer = self.wp.alle("/posts", {"slug": slug_, "status": "any", "context": "edit"})
        if treffer:
            inhalt = str((treffer[0].get("content") or {}).get("raw") or "")
            if treffer[0].get("author") != self.ich:
                raise WpFehler(f"Der Ankündigungsbeitrag „{slug_}“ gehört einem anderen Benutzer; nichts geändert.")
            if VERWALTET not in inhalt:
                raise WpFehler(f"Der Ankündigungsbeitrag „{slug_}“ wurde von Hand angelegt (Hinweis „{VERWALTET}“ "
                               "fehlt); nichts geändert.")
            self.ankuendigung_ids.add(treffer[0]["id"])
            return
        if self.ankuendigung_kat is None:
            region_kat = self.kategorie([self.region_slug], self.region_titel, 0)
            self.ankuendigung_kat = self.kategorie([self.region_slug, "neu"], f"Neu in {self.region_titel}", region_kat)
        body = f'<p><a href="{html.escape(link, quote=True)}">{html.escape(link, quote=False)}</a></p>' + self.fuss()
        antwort = self.wp.anfrage("POST", "/posts", daten={"title": titel, "slug": slug_, "content": body,
                                                           "status": "publish", "categories": [self.ankuendigung_kat]})
        self.ankuendigung_ids.add(antwort["id"])

    # ---- Aufräumen: nur eigener Teilbaum und eigener Benutzer; Papierkorb statt Löschen
    def aufraeumen(self):
        """Zurückgezogenes in den Papierkorb. Im Probelauf zählt der Lauf nur, was hineinkäme (nichts wird geändert)."""
        if self.region_id:
            alle = self.wp.alle("/pages", {"status": "any", "context": "edit"})
            kinder = {}
            for p in alle:
                kinder.setdefault(int(p.get("parent") or 0), []).append(p)
            eigene, stapel = set(), [self.region_id]
            while stapel:
                for kind in kinder.get(stapel.pop(), []):
                    if kind.get("author") == self.ich and kind["id"] not in eigene:
                        eigene.add(kind["id"])
                        stapel.append(kind["id"])
            verwaltet = {p["id"]: VERWALTET in str((p.get("content") or {}).get("raw") or "") for p in alle}
            for pid in sorted(eigene - self.seiten_soll):
                if not verwaltet.get(pid):
                    continue
                if self.apply:
                    self.wp.anfrage("DELETE", f"/pages/{pid}", params={"force": "false"})
                self.papierkorb += 1
        kats = self.wp.alle("/categories", {"context": "edit"})
        wurzel = next((k for k in kats if str(k.get("slug")) == self.region_slug and int(k.get("parent") or 0) == 0), None)
        if not wurzel:
            return
        kinder, stapel, baum = {}, [wurzel["id"]], {wurzel["id"]}
        for k in kats:
            kinder.setdefault(int(k.get("parent") or 0), []).append(k)
        while stapel:
            for kind in kinder.get(stapel.pop(), []):
                if kind["id"] not in baum:
                    baum.add(kind["id"])
                    stapel.append(kind["id"])
        neu = {k["id"] for k in kats if k["id"] in baum and str(k.get("slug", "")).startswith(f"{self.region_slug}-neu")}
        ids = sorted(baum - neu - {wurzel["id"]})
        gesehen = set()
        for i in range(0, len(ids), 50):
            for p in self.wp.alle("/posts", {"categories": ",".join(str(k) for k in ids[i:i + 50]),
                                             "status": "any", "context": "edit"}):
                if p["id"] in gesehen or p.get("author") != self.ich:
                    continue
                gesehen.add(p["id"])
                if set(p.get("categories") or []) & neu:
                    continue
                if VERWALTET not in str((p.get("content") or {}).get("raw") or ""):
                    continue
                if p["id"] not in self.beitrag_ids:
                    if self.apply:
                        self.wp.anfrage("DELETE", f"/posts/{p['id']}", params={"force": "false"})
                    self.papierkorb += 1


# ---------------------------------------------------------------- Ziel

def run(ctx):
    library = Path(ctx.get("library") or ".").resolve()
    cfg = ctx.get("config") if isinstance(ctx.get("config"), dict) else {}
    apply = bool(ctx.get("apply"))
    steps = []
    adresse, benutzer = str(cfg.get("address") or "").strip(), str(cfg.get("user") or "").strip()
    if not adresse or not benutzer:
        return ergebnis(WARNUNG, "Adresse oder Benutzer fehlt: im Ziel „WordPress“ die Adresse (https://…) und den "
                                 "Benutzer eintragen.", steps)
    geheim = os.environ.get(SECRET, "")
    if not geheim:
        return ergebnis(WARNUNG, f"Kein Anwendungspasswort in der Umgebung: Secret {SECRET} anlegen "
                                 "(WordPress → Benutzer → Anwendungspasswörter).", steps)
    wp = Wp(adresse, benutzer, geheim)
    try:
        kern = Kern(library)
        buecher, statistik = kern.buecher()
        titel = (kern.konfig.get("project") or {}).get("title_short") or \
            (kern.konfig.get("project") or {}).get("title") or library.name
        region_slug = slug(str(cfg.get("region") or "").strip() or titel)
        lauf = Lauf(wp, apply, cfg, region_slug, str(titel))
        lauf.grenzen.extend(kern.grenzen)
        lauf.ich = int(wp.anfrage("GET", "/users/me").get("id") or 0)
        steps.append(schritt("Anmeldung", OK, f"Angemeldet als Benutzer {lauf.ich}."))

        vorhanden = wp.alle("/pages", {"slug": region_slug, "parent": 0, "status": "any", "context": "edit"})
        if vorhanden:
            if vorhanden[0].get("author") != lauf.ich:
                raise WpFehler(f"Die Regionsseite „{region_slug}“ gehört einem anderen Benutzer. Der Lauf ändert nichts "
                               "(Eigentumsregel #925).")
            if VERWALTET not in str((vorhanden[0].get("content") or {}).get("raw") or ""):
                raise WpFehler(f"Die Regionsseite „{region_slug}“ wurde von Hand angelegt (Hinweis „{VERWALTET}“ fehlt). "
                               "Der Lauf ändert nur eigene verwaltete Seiten; bitte eine andere Region wählen oder die "
                               "Seite umbenennen.")
            lauf.region_id = vorhanden[0]["id"]
        if wp.alle("/posts", {"slug": region_slug, "status": "any", "context": "edit"}):
            raise WpFehler(f"Der Slug „{region_slug}“ ist durch einen Beitrag belegt. Bitte eine freie Region wählen.")

        region = {"slug": region_slug, "title": lauf.region_titel, "body": "", "children": []}
        formen = {}
        for buch in buecher:
            form, tiefe = lauf.form(buch), lauf.tiefe(buch)
            formen[form] = formen.get(form, 0) + 1
            if form == BEITRAEGE:
                _beitraege(lauf, buch, tiefe)
            else:
                region["children"].append(_seiten_knoten(lauf, buch, tiefe))
        if region["children"]:
            ergebnisse = {}
            rec = lauf.seiten_baum(region, 0, ergebnisse)
            lauf.region_id = rec["id"]
            lauf.seiten_soll = {v["id"] for v in ergebnisse.values() if v.get("id")}
            _ankuendigungs_plan(lauf, region, ergebnisse)
        lauf.formen = formen
        lauf.aufraeumen()
        if not buecher:
            # Auch ohne Buch bleibt der Rückzug: was einmal veröffentlicht war, kommt in den Papierkorb.
            if not lauf.papierkorb:
                nachricht = ("Kein Buch mit `public.show: true` und freigegebenen Abschnitten; nichts zu "
                             "veröffentlichen.")
                if lauf.grenzen:
                    nachricht += " Grenze: " + "; ".join(sorted(set(lauf.grenzen))) + "."
                return ergebnis(WARNUNG, kuerzen(nachricht, 900), steps)
            steps.append(schritt("Papierkorb", OK, f"{lauf.papierkorb} Inhalte {_papierkorb_text(apply)}."))
            return ergebnis(OK, kuerzen(f"Keine Bücher mehr in der Auswahl: {lauf.papierkorb} Inhalte "
                                        f"{_papierkorb_text(apply)}.", 900), steps)
        _ankuendigungen(lauf)
        teile = []
        if statistik["weggelassen"]:
            teile.append(f"{statistik['weggelassen']} Buch/Bücher ohne public.show")
        if statistik["unfreigegeben"]:
            teile.append(f"{statistik['unfreigegeben']} nicht freigegebene Abschnitte")
        if statistik.get("uebergangen"):
            teile.append(f"{statistik['uebergangen']} Buch/Bücher mit anderem public.content")
        if teile:
            lauf.grenzen.append(" und ".join(teile) + " übergangen")
        if lauf.papierkorb:
            steps.append(schritt("Papierkorb", OK, f"{lauf.papierkorb} zurückgezogene Inhalte "
                                                   f"{_papierkorb_text(apply)}."))
        for form, anzahl in sorted(formen.items()):
            steps.append(schritt("Seiten" if form == SEITEN else "Beiträge", OK,
                                 f"{anzahl} Buch/Bücher als {'Seiten' if form == SEITEN else 'Beiträge'}."))
        if lauf.grenzen:
            steps.append(schritt("Grenzen", WARNUNG, "; ".join(sorted(set(lauf.grenzen)))))
        zahlen = (f"{lauf.angelegt} angelegt, {lauf.geaendert} geändert, {lauf.gleich} unverändert, "
                  f"{lauf.papierkorb} " + ("in den Papierkorb" if apply else "würden in den Papierkorb kommen"))
        nachricht = (f"{'veröffentlicht' if apply else 'Probelauf, nichts geschrieben'}: {zahlen}; "
                     f"{len(buecher)} Buch/Bücher in der Region „{lauf.region_titel}“.")
        if lauf.grenzen:
            nachricht += " Grenze: " + "; ".join(sorted(set(lauf.grenzen))) + "."
        if lauf.warnungen:
            nachricht += " Warnung: " + "; ".join(lauf.warnungen) + "."
        return ergebnis(WARNUNG if lauf.warnungen else OK, kuerzen(nachricht, 900), steps)
    except WpFehler as exc:
        return ergebnis(exc.state, wp.maskiere(str(exc)), steps)


def _papierkorb_text(apply):
    return "in den Papierkorb gelegt" if apply else "würden in den Papierkorb kommen"


def _seiten_knoten(lauf, buch, tiefe):
    """Buch → Kapitel → Abschnitt → Unterabschnitt als Seitenknoten (Elternseite über `children`)."""
    buch_slug = slug(buch["slug"])
    if buch_slug == lauf.region_slug:
        buch_slug = "buch"
    buch_knoten = {"slug": buch_slug, "title": buch["title"], "children": [], "order": 0,
                   "body": (f"<p>{html.escape(buch['short'] or buch['description'], quote=False)}</p>"
                            if (buch["short"] or buch["description"]) else "")}
    for chapter in buch["chapters"]:
        kap = {"slug": slug(f"{chapter['number']}-{chapter['title']}"),
               "title": lauf.titel(buch, chapter["number"], chapter["title"]),
               "body": (f"<p>{html.escape(chapter['subtitle'], quote=False)}</p>" if chapter["subtitle"] else ""),
               "children": [], "order": int(chapter["number"])}
        buch_knoten["children"].append(kap)
        if tiefe == "kapitel":
            kap["body"] += _abschnitte_als_html(lauf, buch, chapter)
            continue
        for nr, section in enumerate(chapter["sections"], start=1):
            sec = {"slug": slug(f"{zahl_slug(section['number'])}-{section['title']}"),
                   "title": lauf.titel(buch, section["number"], section["title"]), "body": section["markup"],
                   "children": [], "order": nr}
            kap["children"].append(sec)
            if tiefe == "unterabschnitt":
                for unter_nr, unter in enumerate(section["subsections"], start=1):
                    sec["children"].append({"slug": slug(f"{zahl_slug(unter['number'])}-{unter['title']}"),
                                            "title": lauf.titel(buch, unter["number"], unter["title"]),
                                            "body": unter["markup"], "children": [], "order": unter_nr})
    return buch_knoten


def _abschnitte_als_html(lauf, buch, chapter):
    out = []
    for section in chapter["sections"]:
        out.append(f'<h2 id="{html.escape(section["anchor"], quote=True)}">'
                   f'{html.escape(lauf.titel(buch, section["number"], section["title"]), quote=False)}</h2>')
        out.append(section["markup"])
        for unter in section["subsections"]:
            out.append(f'<h3 id="{html.escape(unter["anchor"], quote=True)}">'
                       f'{html.escape(lauf.titel(buch, unter["number"], unter["title"]), quote=False)}</h3>')
            out.append(unter["markup"])
    return "".join(out)


def _beitraege(lauf, buch, tiefe):
    """Region → Buch → Kapitel → Abschnitt als verschachtelte Kategorien; je Teil ein Beitrag."""
    buch_slug = slug(buch["slug"])
    if buch_slug == lauf.region_slug:
        buch_slug = "buch"
    region_kat = lauf.kategorie([lauf.region_slug], lauf.region_titel, 0)
    buch_kat = lauf.kategorie([lauf.region_slug, buch_slug], buch["title"], region_kat)
    if buch["mode"] == "listing":   # nur Eintrag: ein Beitrag je Buch, ohne Kapitel
        body = (f"<p>{html.escape(buch['short'] or buch['description'], quote=False)}</p>"
                if (buch["short"] or buch["description"]) else "")
        lauf.beitrag_sichern(slug(f"{buch['slug']}-buch"), buch["title"], [region_kat, buch_kat], body)
        return
    for chapter in buch["chapters"]:
        k_titel = lauf.titel(buch, chapter["number"], chapter["title"])
        if tiefe == "kapitel":
            body = (f"<p>{html.escape(chapter['subtitle'], quote=False)}</p>" if chapter["subtitle"] else "") \
                + _abschnitte_als_html(lauf, buch, chapter)
            lauf.beitrag_sichern(slug(f"{buch['slug']}-{zahl_slug(chapter['number'])}-{chapter['title']}"),
                                 k_titel, [region_kat, buch_kat], body)
            continue
        kap_kat = lauf.kategorie([lauf.region_slug, buch_slug, chapter["title"]], k_titel, buch_kat)
        for section in chapter["sections"]:
            s_titel = lauf.titel(buch, section["number"], section["title"])
            s_slug = slug(f"{buch['slug']}-{zahl_slug(section['number'])}-{section['title']}")
            if tiefe == "abschnitt":
                lauf.beitrag_sichern(s_slug, s_titel, [region_kat, buch_kat, kap_kat], section["markup"])
                continue
            sec_kat = lauf.kategorie([lauf.region_slug, buch_slug, chapter["title"], section["title"]],
                                     s_titel, kap_kat)
            if section["text"].strip():
                lauf.beitrag_sichern(s_slug, s_titel, [region_kat, buch_kat, kap_kat, sec_kat], section["markup"])
            for unter in section["subsections"]:
                lauf.beitrag_sichern(slug(f"{buch['slug']}-{zahl_slug(unter['number'])}-{unter['title']}"),
                                     lauf.titel(buch, unter["number"], unter["title"]),
                                     [region_kat, buch_kat, kap_kat, sec_kat], unter["markup"])


def _ankuendigungs_plan(lauf, region, ergebnisse):
    """Merkt an, was neu ist: ein neues Buch einmal, sonst jedes neue oder erweiterte Kapitel."""
    for buch_knoten in region["children"]:
        bpath = (lauf.region_slug, buch_knoten["slug"])
        buch_rec = ergebnisse.get(bpath)
        if not buch_rec:
            continue
        if buch_rec["created"]:
            lauf.ankuendigungen.append({"titel": f"Neu in {lauf.region_titel}: {buch_knoten['title']}",
                                        "link": buch_rec["link"],
                                        "slug_": f"neu-{lauf.region_slug}-{buch_knoten['slug']}"})
            continue
        for kap in buch_knoten["children"]:
            rec = ergebnisse.get(bpath + (kap["slug"],))
            if rec and (rec["created"] or rec["changed"]):
                wort = "Neu" if rec["created"] else "Erweitert"
                lauf.ankuendigungen.append({"titel": f"{wort} in {lauf.region_titel}: {kap['title']}",
                                            "link": rec["link"],
                                            "slug_": f"neu-{lauf.region_slug}-{buch_knoten['slug']}-{kap['slug']}"})


def _ankuendigungen(lauf):
    if not lauf.apply or lauf.cfg.get("announcements") is False:
        return
    if lauf.formen and lauf.formen.get(BEITRAEGE) and not lauf.formen.get(SEITEN):
        lauf.schritte.append(schritt("Ankündigungen", OK, "Bei Beiträgen entfallen eigene Ankündigungen; die Beiträge "
                                                           "selbst sind die Ankündigung."))
        return
    for eintrag in lauf.ankuendigungen:
        try:
            lauf.ankuendigung(**eintrag)
        except WpFehler as exc:
            lauf.warnungen.append(f"Ankündigung nicht angelegt ({exc})")
    if lauf.ankuendigungen:
        lauf.schritte.append(schritt("Ankündigungen", OK if not lauf.warnungen else WARNUNG,
                                     f"{len(lauf.ankuendigungen)} Ankündigung(en) geprüft."))


if __name__ == "__main__":
    raise SystemExit(main(sys.modules[__name__]))
