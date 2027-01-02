"""Q612 (#829): Einklinkstellen der Website – Seitenleiste „Hafen-Steckbrief“ und GPX als Download.

Geprüft wird die Rückgabe der beiden Skripte nach der Schnittstelle aus docs/PLUGINS.md im Kern:
JSON auf stdin, JSON auf stdout, nur bestätigte Positionen, kein Netz, nichts geschrieben.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parents[1]
SIDEBAR = PLUGIN / "site" / "steckbrief.py"
DOWNLOADS = PLUGIN / "site" / "downloads.py"


class SiteCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.book = Path(tmp.name)
        (self.book / "story").mkdir()
        (self.book / "plugins" / "guide").mkdir(parents=True)
        (self.book / "chapters" / "01" / "sections").mkdir(parents=True)
        (self.book / "chapters" / "02" / "sections").mkdir(parents=True)
        (self.book / "chapters/01/sections/01.md").write_text(
            "# Triest\n\nTriest [](ort:pl-triest), Pula [](ort:pl-pula).\n", encoding="utf-8")
        (self.book / "chapters/02/sections/01.md").write_text("# Ohne Ort\n\nNur Text.\n", encoding="utf-8")
        (self.book / "story" / "places.yml").write_text(yaml.safe_dump({"places": [
            {"id": "pl-triest", "name": "Triest", "position": {"lat": 45.6433, "lon": 13.7583, "source": "confirmed"}},
            {"id": "pl-pula", "name": "Pula", "position": {"lat": 44.87, "lon": 13.85, "source": "suggested"}},
        ]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
        (self.book / "plugins" / "guide" / "einheiten.yml").write_text(yaml.safe_dump({"einheiten": [
            {"titel": "Hafen Triest", "ort": "pl-triest", "koordinate_bestaetigt": True, "funkkanal": "Kanal 17",
             "liegeplaetze": ["Unbekannt"], "wassertiefen": "Unbekannt; kein Tiefennachweis.",
             "formalitaeten": "Amtliche Angaben vor Ort prüfen.", "stand": "Saison 2026"},
            {"titel": "Bucht Pula", "ort": "pl-pula", "koordinate": "44°52,2′ N 013°51,0′ E"},
        ]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
        self.write_config()

    def write_config(self, profile="revier"):
        config = {"project": {"title": "Testrevier"}, "structure": {"chapters": [
            {"id": "ch-01-anreise", "number": 1, "title": "Anreise", "sections": [
                {"id": "sec-01-01", "number": "1.1", "title": "Triest", "path": "chapters/01/sections/01.md"}]},
            {"id": "ch-02-vor-ort", "number": 2, "title": "Vor Ort", "sections": [
                {"id": "sec-02-01", "number": "2.1", "title": "Ohne Ort", "path": "chapters/02/sections/01.md"}]},
        ]}, "plugins": {"guide": {"profile": profile}}}
        (self.book / "ghostwriter.yml").write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False),
                                                   encoding="utf-8")

    def call(self, script, payload):
        """Das Skript wie der Kern aufrufen: JSON auf stdin, JSON auf stdout."""
        payload = dict({"root": str(self.book)}, **payload)
        run = subprocess.run([sys.executable, str(script)], input=json.dumps(payload), capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def sidebar(self, sections=("sec-01-01", "sec-02-01"), language="de"):
        return self.call(SIDEBAR, {"site": "sidebar", "plugin": "guide", "language": language,
                                   "sections": [{"id": sid} for sid in sections]})


class SidebarTest(SiteCase):
    def test_steckbrief_je_einheit_im_abschnitt(self):
        items = self.sidebar()["items"]
        self.assertEqual([i["title"] for i in items], ["Hafen Triest", "Bucht Pula"])
        self.assertEqual([i["sections"] for i in items], [["sec-01-01"], ["sec-01-01"]])
        triest = dict(tuple(row) for row in items[0]["rows"])
        self.assertEqual(triest["Position"], "45°38,6′ N 013°45,5′ E")   # bestätigt, Schreibweise Profil revier
        self.assertEqual(triest["Funkkanal"], "Kanal 17")
        self.assertEqual(triest["Liegeplätze"], "Unbekannt")
        self.assertEqual(triest["Stand"], "Saison 2026")

    def test_unbestaetigte_position_wird_benannt(self):
        """Ein vorgeschlagener Ort erscheint nicht als sichere Position, der Block sagt es."""
        pula = dict(tuple(row) for row in self.sidebar()["items"][1]["rows"])
        self.assertEqual(pula["Position"], "nicht bestätigt")
        self.assertNotIn("44°52,2", json.dumps(pula, ensure_ascii=False))

    def test_abschnitt_ohne_ortsverweis_ohne_block(self):
        self.assertEqual(self.sidebar(sections=("sec-02-01",))["items"], [])

    def test_abschnitt_ohne_gezeigte_seite_ohne_block(self):
        """Nur was auf der Website steht, bekommt einen Block – die Auswahl kommt aus dem Kern."""
        self.assertEqual(self.sidebar(sections=())["items"], [])

    def test_sprache_der_seite(self):
        english = self.sidebar(language="en")["items"]
        self.assertEqual(dict(tuple(row) for row in english[0]["rows"])["Radio"], "Kanal 17")

    def test_profil_bestimmt_die_schreibweise(self):
        self.write_config(profile="wandern")
        rows = dict(tuple(row) for row in self.sidebar()["items"][0]["rows"])
        self.assertEqual(rows["Position"], "45°38,6′ N 13°45,5′ E")      # ohne führende Null

    def test_kaputtes_json_liefert_leere_liste(self):
        run = subprocess.run([sys.executable, str(SIDEBAR)], input="kein JSON", capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), {"items": []})


class DownloadsTest(SiteCase):
    def setUp(self):
        super().setUp()
        self.exports = self.book / "exports" / "guide"
        self.exports.mkdir(parents=True)
        (self.exports / "kapitel-ch-01-anreise.gpx").write_text("<gpx/>", encoding="utf-8")
        (self.exports / "kapitel-ch-02-vor-ort.gpx").write_text("<gpx/>", encoding="utf-8")
        (self.exports / "kapitel-ch-02-vor-ort.geojson").write_text("{}", encoding="utf-8")
        (self.exports / "notizen.txt").write_text("nicht nennen", encoding="utf-8")

    def test_nennt_die_exports_mit_kapiteltitel_als_label(self):
        files = self.call(DOWNLOADS, {"site": "downloads", "plugin": "guide", "language": "de"})["files"]
        self.assertEqual([f["path"] for f in files],
                         ["kapitel-ch-01-anreise.gpx", "kapitel-ch-02-vor-ort.gpx", "kapitel-ch-02-vor-ort.geojson"])
        self.assertEqual(files[0]["label"], "GPX · Anreise")          # Titel des Kapitels, nicht der Dateiname
        self.assertEqual(files[1]["label"], "GPX · Vor Ort")
        self.assertEqual(files[2]["label"], "GeoJSON · Vor Ort")
        self.assertEqual(files[1]["description"], "Nur bestätigte Positionen")

    def test_ohne_kapiteltitel_bleibt_der_dateiname(self):
        (self.exports / "kapitel-99-anhang.gpx").write_text("<gpx/>", encoding="utf-8")
        files = {f["path"]: f for f in self.call(DOWNLOADS, {"language": "de"})["files"]}
        self.assertEqual(files["kapitel-99-anhang.gpx"]["label"], "GPX · 99-anhang")

    def test_ohne_export_leer(self):
        (self.exports / "kapitel-ch-01-anreise.gpx").unlink()
        (self.exports / "kapitel-ch-02-vor-ort.gpx").unlink()
        (self.exports / "kapitel-ch-02-vor-ort.geojson").unlink()
        self.assertEqual(self.call(DOWNLOADS, {"language": "de"})["files"], [])

    def test_schreibt_nichts(self):
        before = sorted(p.name for p in self.exports.iterdir())
        self.call(DOWNLOADS, {"language": "de"})
        self.assertEqual(sorted(p.name for p in self.exports.iterdir()), before)


class DeclarationTest(unittest.TestCase):
    def test_plugin_erklaert_beide_stellen_und_die_art(self):
        data = yaml.safe_load((PLUGIN / "plugin.yml").read_text(encoding="utf-8"))
        self.assertEqual(data["version"], "0.5.0")
        self.assertIn("site", data["kinds"])
        self.assertIn("site", data["capabilities"]["scripts"])
        self.assertEqual(sorted(data["site"]), ["downloads", "sidebar"])
        for name, stelle in data["site"].items():
            self.assertTrue((PLUGIN / stelle["script"]).is_file(), name)
            self.assertTrue(stelle["title"]["de"] and stelle["title"]["en"], name)

    def test_mindestkernversion_bleibt(self):
        """Die Stellen brauchen keinen neueren Kern; die Anhebung folgt erst mit dem Release."""
        data = yaml.safe_load((PLUGIN / "plugin.yml").read_text(encoding="utf-8"))
        self.assertEqual(data["ghostwriter"], ">=1.9")


if __name__ == "__main__":
    unittest.main()
