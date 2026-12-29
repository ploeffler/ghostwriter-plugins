"""Q588 / #1329: Ziel WordPress des Plugins publish.

Geprüft wird der echte Weg gegen eine REST-Attrappe (kein Aufruf an eine echte WordPress-Seite): Anmeldung,
Seiten mit Elternseite und Ankern, Beiträge mit verschachtelten Kategorien, Eigentumsregel, Slug-Kollision,
Papierkorb statt Löschen, Probelauf ohne Schreibzugriff und Meldungen ohne Secret.
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

PLUGIN = Path(__file__).resolve().parents[1]
TARGET = PLUGIN / "targets" / "wordpress.py"
SECRET = "geheim-123"


def core():
    """Kernordner aus GHOSTWRITER_CORE oder dem Nachbarordner."""
    for candidate in (os.environ.get("GHOSTWRITER_CORE"), PLUGIN.parents[2] / "GhostWriter"):
        if candidate and (Path(candidate) / "scripts" / "build_site.py").is_file():
            return Path(candidate)
    return None


# ---------------------------------------------------------------- REST-Attrappe

class FakeWordPress:
    """Minimale WP-REST-Attrappe: Benutzer, Seiten (Elternseite, Status, Papierkorb), Kategorien und Beiträge."""

    def __init__(self, user="redakteur", password=SECRET, echo_password=False):
        self.user, self.password, self.echo_password = user, password, echo_password
        self.pages, self.posts, self.categories = [], [], []
        self.writes = []          # (Methode, Pfad, Körper)
        self.reserved = set()     # Slugs, bei denen WordPress still „-2“ anhängt
        self.redirect_to = ""     # gesetzt: jede Anfrage wird dorthin weitergeleitet
        self.total_override = 0   # gesetzt: X-WP-TotalPages unabhängig von der Zahl der Einträge
        self.force = []           # DELETE-Aufrufe mit force=true (dürfen nicht vorkommen)
        self.naechste = 100
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.port = self.server.server_address[1]

    @property
    def address(self):
        return f"http://127.0.0.1:{self.port}"

    def start(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def add_page(self, slug, parent=0, title=None, author=1, status="publish", content="", order=0):
        page = self._neu("pages", {"slug": slug, "parent": parent, "author": author, "status": status,
                                   "title": title or slug, "content": content, "menu_order": order})
        self.pages.append(page)
        return page

    def add_post(self, slug, categories=(), author=1, status="publish", content="", title=None):
        post = self._neu("posts", {"slug": slug, "author": author, "status": status, "categories": list(categories),
                                   "content": content, "title": title or slug})
        self.posts.append(post)
        return post

    def add_category(self, slug, parent=0, name=None):
        kat = self._neu("categories", {"slug": slug, "parent": parent, "name": name or slug})
        self.categories.append(kat)
        return kat

    def _neu(self, art, daten):
        daten = dict(daten)
        daten["id"] = self.naechste
        daten["link"] = self.address + "/?" + ("page_id" if art == "pages" else "p") + f"={self.naechste}"
        self.naechste += 1
        return daten

    def finde(self, art, slug, parent=None):
        for eintrag in getattr(self, art):
            if eintrag["slug"] == slug and (parent is None or int(eintrag.get("parent", 0)) == int(parent)):
                return eintrag
        return None

    # ---- HTTP
    def _handler(self):
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _antwort(self, code, daten, kopf=None):
                roh = json.dumps(daten, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(roh)))
                for name, wert in (kopf or {}).items():
                    self.send_header(name, str(wert))
                self.end_headers()
                self.wfile.write(roh)

            def _kopf(self):
                return {"id": 1, "name": "Redakteur", "slug": fake.user}

            def _lesen(self):
                laenge = int(self.headers.get("Content-Length") or 0)
                if not laenge:
                    return {}
                try:
                    return json.loads(self.rfile.read(laenge).decode("utf-8"))
                except ValueError:
                    return {}

            def _autorisierung(self):
                import base64
                erwartet = "Basic " + base64.b64encode(f"{fake.user}:{fake.password}".encode()).decode()
                if self.headers.get("Authorization") != erwartet:
                    text = "Nicht angemeldet"
                    if fake.echo_password:
                        import base64
                        try:
                            gegeben = base64.b64decode(self.headers.get("Authorization", "")[6:]).decode()
                        except Exception:
                            gegeben = ""
                        text += f" (Anmeldung {gegeben})"
                    self._antwort(401, {"message": text})
                    return False
                return True

            def _pfad(self):
                teile = urllib.parse.urlsplit(self.path)
                rest = teile.path.replace("/wp-json/wp/v2", "", 1).strip("/")
                return rest.split("/"), urllib.parse.parse_qs(teile.query)

            def _ausgabe(self, art, eintrag):
                eintrag = dict(eintrag)
                titel = eintrag.get("title", eintrag.get("name", ""))
                eintrag["title"] = {"raw": titel, "rendered": titel}
                eintrag["content"] = {"raw": eintrag.get("content", ""), "rendered": eintrag.get("content", "")}
                return eintrag

            def _sicher(self, arbeit):
                try:
                    return arbeit()
                except Exception as exc:   # Attrappe: Fehler sichtbar machen statt Verbindung zu kappen
                    import traceback
                    return self._antwort(500, {"message": f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"})

            def do_GET(self):
                return self._sicher(self._get)

            def _get(self):
                if fake.redirect_to:
                    self.send_response(301)
                    self.send_header("Location", fake.redirect_to)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return None
                if not self._autorisierung():
                    return None
                teile, query = self._pfad()
                if teile == ["users", "me"]:
                    return self._antwort(200, self._kopf())
                if not teile or teile[0] not in ("pages", "posts", "categories"):
                    return self._antwort(404, {"message": "Unbekannt"})
                art = teile[0]
                status = (query.get("status") or ["publish"])[0]
                slugs = query.get("slug")
                parent = query.get("parent")
                kats = query.get("categories")
                page = int((query.get("page") or ["1"])[0])
                pro = int((query.get("per_page") or ["100"])[0])
                treffer = []
                for eintrag in getattr(fake, art):
                    ist = eintrag.get("status", "publish")
                    if status == "any" and ist == "trash":
                        continue
                    if status not in ("any", ist):
                        continue
                    if slugs and eintrag["slug"] not in slugs:
                        continue
                    if parent is not None and int(eintrag.get("parent", 0)) != int(parent[0]):
                        continue
                    if kats:
                        soll = {int(k) for k in kats[0].split(",") if k}
                        if not soll & set(eintrag.get("categories") or []):
                            continue
                    treffer.append(self._ausgabe(art, eintrag))
                gesamt = fake.total_override or ((len(treffer) + pro - 1) // pro)
                if page > max(gesamt, 1):
                    return self._antwort(400, {
                        "code": "rest_post_invalid_page_number",
                        "message": "The page number requested is larger than the number of pages available."})
                start = (page - 1) * pro
                return self._antwort(200, treffer[start:start + pro], {"X-WP-TotalPages": gesamt,
                                                                       "X-WP-Total": len(treffer)})

            def _anhaengen(self, art, daten, artikel):
                neuer = fake._neu(art, daten)
                getattr(fake, artikel).append(neuer)
                return neuer

            def _slug(self, art, slug, parent=None):
                if slug in fake.reserved or fake.finde(art, slug, parent if art == "pages" else None):
                    return slug + "-2"
                return slug

            def do_POST(self):
                return self._sicher(self._post)

            def _post(self):
                if not self._autorisierung():
                    return None
                teile, _ = self._pfad()
                daten = self._lesen()
                fake.writes.append(("POST", self.path, daten))
                art = teile[0] if teile else ""
                if len(teile) == 2 and teile[1].isdigit():
                    for eintrag in getattr(fake, art, []):
                        if int(eintrag["id"]) == int(teile[1]):
                            for key in ("title", "content", "menu_order", "parent", "categories"):
                                if key in daten:
                                    eintrag[key] = daten[key]
                            return self._antwort(200, self._ausgabe(art, eintrag))
                    return self._antwort(404, {"message": "Fehlt"})
                if art == "pages":
                    slug = self._slug("pages", daten.get("slug", ""), daten.get("parent", 0))
                    neu = self._anhaengen("pages", {"slug": slug, "parent": daten.get("parent", 0), "author": 1,
                                                    "status": daten.get("status", "publish"),
                                                    "title": daten.get("title", ""), "content": daten.get("content", ""),
                                                    "menu_order": daten.get("menu_order", 0)}, "pages")
                    return self._antwort(201, self._ausgabe("pages", neu))
                if art == "categories":
                    parent = daten.get("parent", 0)
                    slug = self._slug("categories", daten.get("slug", ""))
                    neu = self._anhaengen("categories", {"slug": slug, "parent": parent,
                                                         "name": daten.get("name", "")}, "categories")
                    return self._antwort(201, self._ausgabe("categories", neu))
                if art == "posts":
                    slug = self._slug("posts", daten.get("slug", ""))
                    neu = self._anhaengen("posts", {"slug": slug, "author": 1, "status": daten.get("status", "publish"),
                                                    "categories": list(daten.get("categories") or []),
                                                    "title": daten.get("title", ""),
                                                    "content": daten.get("content", "")}, "posts")
                    return self._antwort(201, self._ausgabe("posts", neu))
                return self._antwort(404, {"message": "Unbekannt"})

            def do_DELETE(self):
                return self._sicher(self._delete)

            def _delete(self):
                if not self._autorisierung():
                    return None
                teile, query = self._pfad()
                daten = query
                fake.writes.append(("DELETE", self.path, daten))
                if (query.get("force") or ["false"])[0] == "true":
                    fake.force.append(self.path)
                if len(teile) == 2 and teile[1].isdigit():
                    for eintrag in getattr(fake, teile[0], []):
                        if int(eintrag["id"]) == int(teile[1]):
                            eintrag["status"] = "trash"
                            return self._antwort(200, self._ausgabe(teile[0], eintrag))
                return self._antwort(404, {"message": "Fehlt"})

        return Handler


# ---------------------------------------------------------------- Bibliothek mit freigegebenen Abschnitten

SECTION = """---
id: {id}
number: "{number}"
title: "{title}"
status: {status}
approvals:
  section: {approved}
---

# {title}

## Ziel des Abschnitts

Offen.

## Manuskript

{text}
"""


class Library:
    """Einzelbuch-Bibliothek mit Kernskripten aus dem Kern (der echte Weg von `build_site.discover`)."""

    def __init__(self, tmp, kern):
        self.root = Path(tmp) / "bibliothek"
        self.root.mkdir()
        (self.root / "scripts").symlink_to(kern / "scripts", target_is_directory=True)
        self.sections = [
            {"chapter": 1, "number": "1.1", "title": "Erster Abschnitt", "slug": "erster", "approved": True,
             "text": "Ein Absatz mit **fett** und [Link](https://example.org).\n\n"
                     "## Unterpunkt\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n"
                     "- eins\n- zwei\n\n![Bild](https://example.org/bild.png)\n\n> **Merke** Kurz."},
            {"chapter": 1, "number": "1.2", "title": "Zweiter Abschnitt", "slug": "zweiter", "approved": True,
             "text": "Text vor dem feinen Teil.\n\n### Feiner Teil\n\nIm feinen Teil."},
            {"chapter": 2, "number": "2.1", "title": "Nicht freigegeben", "slug": "letzter", "approved": False,
             "text": "Darf nicht erscheinen."},
        ]
        self.write(show=True, subsections=True)

    def write(self, show=True, subsections=True, numbered=None, content=None, description=None):
        chapters = {}
        for sec in self.sections:
            chapters.setdefault(sec["chapter"], []).append(sec)
        struktur = []
        for nummer in sorted(chapters):
            name = "Anfang" if nummer == 1 else "Ende"
            rel = f"chapters/{nummer:02d}-{name.lower()}"
            struktur.append({"title": name, "path": rel, "sections": []})
            (self.root / rel / "sections").mkdir(parents=True, exist_ok=True)
            (self.root / rel / "README.md").write_text(f"# {name}\n\n*Untertitel {name}*\n", encoding="utf-8")
            for sec in chapters[nummer]:
                datei = f"sections/{int(sec['number'].split('.')[1]):02d}-{sec['slug']}.md"
                pfad = self.root / rel / datei
                pfad.write_text(SECTION.format(id=f"sec-{sec['number'].replace('.', '-')}", number=sec["number"],
                                               title=sec["title"], status="approved" if sec["approved"] else "writing",
                                               approved="true" if sec["approved"] else "false", text=sec["text"]),
                                encoding="utf-8")
                text = pfad.read_text(encoding="utf-8")
                manuscript = text.split("\n## Manuskript\n", 1)[1].strip()
                if sec["approved"]:
                    self.approve(f"sec-{sec['number'].replace('.', '-')}", manuscript)
                struktur[-1]["sections"].append({"id": f"sec-{sec['number'].replace('.', '-')}",
                                                 "title": sec["title"], "path": f"{rel}/{datei}"})
        public = {"show": show}
        if content:
            public["content"] = content
        formal = {"format": 1, "project": {"title": "Testbuch", "title_short": "Mittelmeer", "language": "de",
                                           "description_short": description or ""},
                  "public": public,
                  "structure": {"chapters": struktur, "subsections": subsections}}
        if numbered is not None:
            formal["typesetting"] = {"number_headings": numbered}
        (self.root / "ghostwriter.yml").write_text(yaml.safe_dump(formal, allow_unicode=True, sort_keys=False),
                                                   encoding="utf-8")

    def approve(self, section_id, manuscript):
        pfad = self.root / "approvals.yml"
        data = yaml.safe_load(pfad.read_text(encoding="utf-8")) if pfad.is_file() else {"entries": []}
        data.setdefault("entries", []).append({"kind": "section", "id": section_id, "action": "granted",
                                               "note": "content_sha256=" + hashlib.sha256(manuscript.encode()).hexdigest()})
        pfad.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def raw(eintrag):
    inhalt = eintrag.get("content")
    return inhalt.get("raw", "") if isinstance(inhalt, dict) else str(inhalt or "")


def run_target(library, config, apply=False, env=None):
    payload = {"target": "wordpress", "plugin": "publish", "library": str(library.root), "config": config,
               "apply": apply, "core_version": "2.2.0"}
    full = {"PATH": os.environ.get("PATH", ""), "LANG": "C.UTF-8", "PYTHONIOENCODING": "utf-8",
            "GW_PLUGIN": "publish"}
    full.update(env or {})
    run = subprocess.run([sys.executable, "-E", "-s", str(TARGET)], input=json.dumps(payload),
                         capture_output=True, text=True, cwd=PLUGIN, env=full, timeout=180)
    if run.returncode:
        raise AssertionError(f"Ziel endete mit {run.returncode}: {run.stderr}")
    return json.loads(run.stdout)


class FormatTest(unittest.TestCase):
    def setUp(self):
        if not core():
            self.skipTest("Kern nicht gefunden (GHOSTWRITER_CORE)")
        self.plugin = yaml.safe_load((PLUGIN / "plugin.yml").read_text(encoding="utf-8"))

    def test_ziel_angemeldet(self):
        self.assertIn("wordpress", self.plugin["targets"])
        ziel = self.plugin["targets"]["wordpress"]
        self.assertEqual(ziel["script"], "targets/wordpress.py")
        self.assertTrue((PLUGIN / ziel["script"]).is_file())
        self.assertTrue(set(ziel["secrets"]) <= set(self.plugin["secrets"]))
        self.assertIn("WP_APP_PASSWORD", ziel["secrets"])

    def test_feldschema(self):
        fields = self.plugin["targets"]["wordpress"]["fields"]
        Draft202012Validator.check_schema(fields)
        eigenschaften = fields["properties"]
        for name in ("address", "user", "form", "depth", "numbers", "announcements"):
            self.assertIn(name, eigenschaften)
        self.assertEqual(sorted(eigenschaften["form"]["enum"]), ["beitraege", "seiten"])
        self.assertEqual(sorted(eigenschaften["depth"]["enum"]), ["abschnitt", "kapitel", "unterabschnitt"])
        validator = Draft202012Validator(fields)
        self.assertTrue(validator.is_valid({"address": "https://blog.example.org", "user": "redakteur"}))
        self.assertFalse(validator.is_valid({"address": "http://blog.example.org", "user": "redakteur"}))


class ZielTest(unittest.TestCase):
    def setUp(self):
        self.kern = core()
        if not self.kern:
            self.skipTest("Kern nicht gefunden (GHOSTWRITER_CORE)")
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = Library(self.tmp.name, self.kern)
        self.fake = FakeWordPress().start()

    def tearDown(self):
        self.fake.stop()
        self.tmp.cleanup()

    def config(self, **werte):
        basis = {"address": self.fake.address, "user": "redakteur"}
        basis.update(werte)
        return basis

    def env(self):
        return {"WP_APP_PASSWORD": SECRET}

    def test_ohne_secret_gelb(self):
        out = run_target(self.lib, self.config())
        self.assertEqual(out["state"], "warnung")
        self.assertIn("WP_APP_PASSWORD", out["message"])

    def test_http_adresse_ist_rot(self):
        out = run_target(self.lib, {"address": "http://blog.example.org", "user": "redakteur"},
                         env=self.env())
        self.assertEqual(out["state"], "fehler")
        self.assertIn("https", out["message"])

    def test_probelauf_schreibt_nichts(self):
        out = run_target(self.lib, self.config(), env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIn("nichts geschrieben", out["message"])
        self.assertEqual(self.fake.writes, [])
        self.assertEqual(self.fake.pages, [])

    def test_veroeffentlichen_legt_seiten_mit_ankern(self):
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertTrue(self.fake.pages)
        page = self.fake.finde("pages", "1-anfang")
        self.assertIsNotNone(page, [p["slug"] for p in self.fake.pages])
        self.assertIn('<h2 id="1-1-erster-abschnitt">1.1 Erster Abschnitt</h2>', raw(page))
        self.assertIn("<table>", raw(page))
        self.assertIn("verwaltet von GhostWriter", raw(page))
        self.assertIsNone(self.fake.finde("pages", "2-ende"))
        self.assertNotIn("Darf nicht erscheinen", json.dumps(self.fake.pages, ensure_ascii=False))
        self.assertIsNotNone(self.fake.finde("pages", "mittelmeer"))
        self.assertIsNotNone(self.fake.finde("pages", "buch"))
        self.assertEqual(self.fake.force, [])

    def test_fremde_regionsseite_bricht_ab(self):
        self.fake.add_page("mittelmeer", parent=0, author=2)
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "fehler")
        self.assertIn("anderen Benutzer", out["message"])
        self.assertEqual([w for w in self.fake.writes if w[0] != "GET"], [])

    def test_belegter_slug_bricht_ab(self):
        self.fake.reserved.add("1-anfang")
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "fehler")
        self.assertIn("Slug", out["message"])

    def test_zurueckgezogenes_kommt_in_den_papierkorb(self):
        out = run_target(self.lib, self.config(depth="abschnitt"), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIsNotNone(self.fake.finde("pages", "1-2-zweiter-abschnitt"))
        # Freigabe zurückgezogen: die Abschnittsseite verschwindet beim nächsten Lauf in den Papierkorb.
        self.lib.sections[1]["approved"] = False
        self.lib.write()
        out = run_target(self.lib, self.config(depth="abschnitt"), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertEqual(self.fake.finde("pages", "1-2-zweiter-abschnitt")["status"], "trash")
        self.assertEqual(self.fake.force, [])

    def test_geheimnis_steht_nie_in_der_meldung(self):
        fake = FakeWordPress(password="anderes", echo_password=True).start()
        try:
            out = run_target(self.lib, {"address": fake.address, "user": "redakteur"}, env=self.env())
        finally:
            fake.stop()
        self.assertEqual(out["state"], "warnung")
        self.assertNotIn(SECRET, json.dumps(out, ensure_ascii=False))
        self.assertIn("***", out["message"])

    def test_beitraege_mit_verschachtelten_kategorien(self):
        out = run_target(self.lib, self.config(form="beitraege", depth="abschnitt"), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIsNone(self.fake.finde("pages", "mittelmeer"))
        kat_region = self.fake.finde("categories", "mittelmeer")
        kat_buch = self.fake.finde("categories", "mittelmeer-buch")
        kat_kapitel = self.fake.finde("categories", "mittelmeer-buch-anfang")
        self.assertEqual((kat_buch["parent"], kat_kapitel["parent"]), (kat_region["id"], kat_buch["id"]))
        beitrag = self.fake.finde("posts", "mittelmeer-1-1-erster-abschnitt")
        self.assertIsNotNone(beitrag, [p["slug"] for p in self.fake.posts])
        self.assertEqual(beitrag["categories"], [kat_region["id"], kat_buch["id"], kat_kapitel["id"]])
        self.assertIn("<table>", raw(beitrag))
        self.assertEqual([p for p in self.fake.posts if p["slug"].startswith("neu-")], [])
        self.assertIsNone(self.fake.finde("posts", "mittelmeer-2-1-nicht-freigegeben"))

    def test_unterabschnitt_ohne_feingliederung_bleibt_abschnitt(self):
        self.lib.write(subsections=False)
        out = run_target(self.lib, self.config(depth="unterabschnitt"), env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIn("Feingliederung", out["message"])

    def test_nummern_aus(self):
        out = run_target(self.lib, self.config(depth="abschnitt", numbers="nein"), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        seite = self.fake.finde("pages", "1-1-erster-abschnitt")
        self.assertEqual(seite["title"], "Erster Abschnitt")

    def test_ankuendigung_je_buch_und_keine_wiederholung(self):
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        neu = [p for p in self.fake.posts if p["slug"].startswith("neu-")]
        self.assertEqual(len(neu), 1, [p["slug"] for p in neu])
        kat = self.fake.finde("categories", "mittelmeer-neu")
        self.assertIn(kat["id"], neu[0]["categories"])
        # Zweiter Lauf ohne Änderung: keine zweite Ankündigung, nichts geändert.
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIn("0 geändert", out["message"])
        self.assertEqual(len([p for p in self.fake.posts if p["slug"].startswith("neu-")]), 1)

    def test_ausnahme_je_buch(self):
        out = run_target(self.lib, self.config(books={"mittelmeer": {"form": "beitraege", "depth": "abschnitt"}}), apply=True,
                         env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIsNone(self.fake.finde("pages", "mittelmeer"))
        self.assertIsNotNone(self.fake.finde("categories", "mittelmeer"))
        self.assertIsNotNone(self.fake.finde("posts", "mittelmeer-1-1-erster-abschnitt"))

    def test_unterabschnitte_als_eigene_seiten(self):
        out = run_target(self.lib, self.config(depth="unterabschnitt"), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        seite = self.fake.finde("pages", "1-2-zweiter-abschnitt")
        self.assertIsNotNone(seite)
        self.assertIn("Text vor dem feinen Teil", raw(seite))
        self.assertNotIn("Im feinen Teil", raw(seite))
        fein = self.fake.finde("pages", "1-2-1-feiner-teil")
        self.assertIsNotNone(fein, [p["slug"] for p in self.fake.pages])
        self.assertEqual(fein["parent"], seite["id"])

    def test_von_hand_angelegte_seite_bleibt(self):
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        region = self.fake.finde("pages", "mittelmeer")
        hand = self.fake.add_page("impressum", parent=region["id"], author=1, content="von Hand gepflegt")
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertEqual(self.fake.finde("pages", "impressum")["status"], "publish")
        self.assertEqual(hand["status"], "publish")

    def test_inhalt_listing_nur_buchseite(self):
        self.lib.write(content="listing", description="Nur ein Eintrag")
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIsNotNone(self.fake.finde("pages", "buch"))
        self.assertIn("Nur ein Eintrag", raw(self.fake.finde("pages", "buch")))
        self.assertIsNone(self.fake.finde("pages", "1-anfang"))
        self.assertNotIn("Ein Absatz mit", json.dumps(self.fake.pages, ensure_ascii=False))

    def test_inhalt_excerpt_nur_erstes_kapitel(self):
        self.lib.sections[2]["approved"] = True
        self.lib.write(content="excerpt")
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIsNotNone(self.fake.finde("pages", "1-anfang"))
        self.assertIsNone(self.fake.finde("pages", "2-ende"))
        self.assertIn("1.1 Erster Abschnitt", raw(self.fake.finde("pages", "1-anfang")))

    def test_inhalt_edition_und_unbekannt_uebergehen(self):
        for wert in ("edition", "irgendwas"):
            with self.subTest(wert=wert):
                self.lib.write(content=wert)
                out = run_target(self.lib, self.config(), apply=True, env=self.env())
                self.assertEqual(out["state"], "warnung", out)
                self.assertIn(wert, out["message"])
                self.assertEqual(self.fake.pages, [])

    def test_inhalt_draft_bleibt_bei_freigaben(self):
        self.lib.write(content="draft")
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIsNone(self.fake.finde("pages", "2-ende"))
        self.assertNotIn("Darf nicht erscheinen", json.dumps(self.fake.pages, ensure_ascii=False))

    def test_handseite_als_region_bricht_ab(self):
        self.fake.add_page("mittelmeer", parent=0, author=1, content="von Hand gepflegt")
        out = run_target(self.lib, self.config(), env=self.env())
        self.assertEqual(out["state"], "fehler")
        self.assertIn("von Hand", out["message"])
        self.assertEqual(self.fake.writes, [])

    def test_handseite_im_teilbaum_bricht_ab(self):
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        seite = self.fake.finde("pages", "1-anfang")
        seite["content"] = "<p>von Hand gepflegt</p>"   # Kennung entfernt: gilt als Handarbeit
        out = run_target(self.lib, self.config(), env=self.env())
        self.assertEqual(out["state"], "fehler")
        self.assertIn("von Hand", out["message"])

    def test_letztes_buch_zurueckgezogen_raeumt_auf(self):
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.lib.write(show=False)
        trocken = run_target(self.lib, self.config(), env=self.env())
        self.assertEqual(trocken["state"], "ok", trocken)
        self.assertIn("würden in den Papierkorb", trocken["message"])
        self.assertNotIn("DELETE", [w[0] for w in self.fake.writes])
        out = run_target(self.lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIn("Keine Bücher mehr", out["message"])
        self.assertEqual(self.fake.finde("pages", "1-anfang")["status"], "trash")
        self.assertEqual(self.fake.finde("pages", "mittelmeer")["status"], "publish")
        self.assertEqual(self.fake.force, [])

    def test_keine_buch_branches_bricht_ab(self):
        leer = Path(self.tmp.name) / "leer"
        leer.mkdir()
        (leer / "ghostwriter.yml").write_text("format: 1\nproject:\n  title: Leer\n", encoding="utf-8")
        (leer / "scripts").symlink_to(self.kern / "scripts", target_is_directory=True)
        subprocess.run(["git", "init", "-q"], cwd=leer, check=True)
        leer_lib = type("Leer", (), {"root": leer})()
        out = run_target(leer_lib, self.config(), apply=True, env=self.env())
        self.assertEqual(out["state"], "warnung")
        self.assertIn("Keine Buch-Branches gefunden", out["message"])
        self.assertEqual(self.fake.writes, [])

    def test_mehr_als_hundert_eintraege_gehen_weiter(self):
        for i in range(101):
            self.fake.add_page(f"seite-{i}", parent=0)
        out = run_target(self.lib, self.config(), env=self.env())
        self.assertEqual(out["state"], "ok", out)

    def test_zu_viele_seiten_brechen_ab(self):
        self.fake.total_override = 51
        out = run_target(self.lib, self.config(), env=self.env())
        self.assertEqual(out["state"], "fehler")
        self.assertIn("Obergrenze", out["message"])

    def test_weiterleitung_wird_gemeldet(self):
        self.fake.redirect_to = "https://blog.example.org/"
        out = run_target(self.lib, self.config(), env=self.env())
        self.assertEqual(out["state"], "warnung")
        self.assertIn("leitet weiter", out["message"])
        self.assertIn("https://blog.example.org/", out["message"])

    def test_probelauf_nennt_den_papierkorb(self):
        out = run_target(self.lib, self.config(depth="abschnitt"), apply=True, env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.lib.sections[1]["approved"] = False
        self.lib.write()
        trocken = run_target(self.lib, self.config(depth="abschnitt"), env=self.env())
        self.assertEqual(trocken["state"], "ok", trocken)
        self.assertIn("1 würden in den Papierkorb kommen", trocken["message"])
        self.assertNotIn("DELETE", [w[0] for w in self.fake.writes])

    def test_bild_ist_eine_grenze(self):
        out = run_target(self.lib, self.config(), env=self.env())
        self.assertEqual(out["state"], "ok", out)
        self.assertIn("Bild", out["message"])


if __name__ == "__main__":
    unittest.main()
