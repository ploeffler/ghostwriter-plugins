"""Q227: Prüfung für Guide-Einheiten und Pläne."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN / "checks" / "einheit.py"


class GuideCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = Path(self.tmp.name)
        (self.book / "story").mkdir()
        (self.book / "plugins" / "guide").mkdir(parents=True)
        (self.book / "ghostwriter.yml").write_text(yaml.safe_dump({
            "publication": {"rights": "Alle Rechte vorbehalten. Nicht zur Navigation."},
            "structure": {"chapters": [{"id": "ch-02", "title": "Kapitel 2", "sections": [
                {"id": "sec-02-02", "title": "Triest", "path": "chapters/02/sections/02.md"}]}]},
        }), encoding="utf-8")
        (self.book / "chapters" / "02" / "sections").mkdir(parents=True)
        (self.book / "chapters/02/sections/02.md").write_text(
            "Anfahrt nach Triest [](ort:pl-triest).", encoding="utf-8")
        (self.book / "story" / "places.yml").write_text(yaml.safe_dump({"places": [
            {"id": "pl-triest", "name": "Triest", "position": {"lat": 45.64, "lon": 13.76, "source": "confirmed"}},
            {"id": "pl-rovinj", "name": "Rovinj", "position": {"lat": 45.08, "lon": 13.64, "source": "confirmed"}},
        ]}), encoding="utf-8")
        (self.book / "plugins" / "guide" / "einheiten.yml").write_text(yaml.safe_dump({"einheiten": [
            {"titel": "Triest", "ort": "pl-triest", "koordinate": "45°38,6′ N 013°45,5′ E", "koordinate_bestaetigt": True},
            {"titel": "Rovinj", "ort": "pl-rovinj", "koordinate": "45°04,8′ N 013°38,4′ E", "koordinate_bestaetigt": True},
        ]}), encoding="utf-8")
        units_path = self.book / "plugins/guide/einheiten.yml"
        units = yaml.safe_load(units_path.read_text())
        for unit in units["einheiten"]:
            unit.update(ansteuerung="Nur Testdaten", liegeplaetze=["Testliegeplatz"],
                        wassertiefen="Unbekannt; vor Ort prüfen", versorgung="Unbekannt",
                        formalitaeten="Vor Ort prüfen")
        units_path.write_text(yaml.safe_dump(units))
        (self.book / "plugins" / "guide" / "plaene.yml").write_text(yaml.safe_dump({"plaene": [
            {"id": "karte-triest", "titel": "Karte Triest", "pfad": "plaene/triest.md",
             "quelle": "OpenStreetMap", "lizenz": "CC BY-SA 4.0", "ai_generated": False,
             "hinweis": "Nicht zur Navigation."}
        ]}), encoding="utf-8")
        (self.book / "plaene").mkdir()
        (self.book / "plaene" / "triest.md").write_text("Karte. Nicht zur Navigation.", encoding="utf-8")

    def run_check(self):
        run = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps({"check": "einheit", "scope": "project", "book": str(self.book)}),
                             capture_output=True, text=True, cwd=PLUGIN)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_valid_fixture(self):
        self.assertEqual(self.run_check()["errors"], [])

    def test_required_profile_field_missing(self):
        path = self.book / "plugins/guide/einheiten.yml"
        data = yaml.safe_load(path.read_text())
        del data["einheiten"][0]["ansteuerung"]
        path.write_text(yaml.safe_dump(data))
        self.assertTrue(any("Ansteuerung“ fehlt" in e for e in self.run_check()["errors"]))

    def test_invalid_confirmed_position_is_error(self):
        path = self.book / "story/places.yml"
        for value in (None, float("nan"), float("inf"), 91, True):
            with self.subTest(value=value):
                data = yaml.safe_load(path.read_text())
                data["places"][0]["position"]["lat"] = value
                path.write_text(yaml.safe_dump(data))
                self.assertTrue(any("pl-triest" in e for e in self.run_check()["errors"]))

    def test_invalid_minutes_are_error(self):
        path = self.book / "plugins/guide/einheiten.yml"
        data = yaml.safe_load(path.read_text())
        data["einheiten"][0]["koordinate"] = "45°99,0′ N 013°45,5′ E"
        path.write_text(yaml.safe_dump(data))
        self.assertTrue(any("WGS84" in e for e in self.run_check()["errors"]))

    def test_missing_units_is_error(self):
        (self.book / "plugins/guide/einheiten.yml").unlink()
        self.assertTrue(any("einheiten.yml" in e for e in self.run_check()["errors"]))

    def test_worked_example_passes_check_and_export(self):
        book = PLUGIN / "examples/revier"
        run = subprocess.run([sys.executable, str(SCRIPT)],
                             input=json.dumps({"scope": "edition", "book": str(book)}),
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["errors"], [])
        export = subprocess.run([sys.executable, str(PLUGIN / "exports/gpx.py")],
                                input=json.dumps({"book": str(book)}), capture_output=True, text=True)
        self.assertEqual(export.returncode, 0, export.stderr)
        result = json.loads(export.stdout)
        self.assertEqual([f["path"] for f in result["files"]], ["kapitel-ch-02.gpx"])
        self.assertIn("Nicht zur Navigation", result["files"][0]["content"])

    def test_missing_coordinate(self):
        data = yaml.safe_load((self.book / "plugins/guide/einheiten.yml").read_text())
        del data["einheiten"][0]["koordinate"]
        (self.book / "plugins/guide/einheiten.yml").write_text(yaml.safe_dump(data))
        self.assertTrue(any("Koordinate fehlt" in e for e in self.run_check()["errors"]))

    def test_unconfirmed_coordinate(self):
        data = yaml.safe_load((self.book / "plugins/guide/einheiten.yml").read_text())
        data["einheiten"][0]["koordinate_bestaetigt"] = False
        (self.book / "plugins/guide/einheiten.yml").write_text(yaml.safe_dump(data))
        self.assertTrue(any("nicht als bestätigt" in e for e in self.run_check()["errors"]))

    def test_ai_plan(self):
        data = yaml.safe_load((self.book / "plugins/guide/plaene.yml").read_text())
        data["plaene"][0]["ai_generated"] = True
        (self.book / "plugins/guide/plaene.yml").write_text(yaml.safe_dump(data))
        self.assertTrue(any("KI-erzeugte" in e for e in self.run_check()["errors"]))

    def test_plan_without_license(self):
        data = yaml.safe_load((self.book / "plugins/guide/plaene.yml").read_text())
        del data["plaene"][0]["lizenz"]
        (self.book / "plugins/guide/plaene.yml").write_text(yaml.safe_dump(data))
        self.assertTrue(any("Lizenz fehlt" in e for e in self.run_check()["errors"]))

    def test_missing_notice_in_imprint(self):
        (self.book / "ghostwriter.yml").write_text(yaml.safe_dump({"publication": {"rights": "Alle Rechte vorbehalten."}}))
        self.assertTrue(any("Impressum" in e for e in self.run_check()["errors"]))

    def test_unit_without_place(self):
        data = yaml.safe_load((self.book / "plugins/guide/einheiten.yml").read_text())
        del data["einheiten"][0]["ort"]
        (self.book / "plugins/guide/einheiten.yml").write_text(yaml.safe_dump(data))
        self.assertTrue(any("Ort fehlt" in e for e in self.run_check()["errors"]))

    def test_place_in_text_without_confirmed_position(self):
        places = yaml.safe_load((self.book / "story/places.yml").read_text())["places"]
        places.append({"id": "pl-pula", "name": "Pula", "position": {"lat": 44.87, "lon": 13.85, "source": "suggested"}})
        (self.book / "story/places.yml").write_text(yaml.safe_dump({"places": places}))
        (self.book / "chapters/02/sections/02.md").write_text("Weiter nach Pula [](ort:pl-pula).", encoding="utf-8")
        errors = self.run_check()["errors"]
        self.assertTrue(any("pl-pula" in e and "im Text hat keine bestätigte Position" in e for e in errors))

    def test_map_without_source_and_license(self):
        data = yaml.safe_load((self.book / "plugins/guide/plaene.yml").read_text())
        data["plaene"][0]["art"] = "karte"
        del data["plaene"][0]["quelle"]
        del data["plaene"][0]["lizenz"]
        (self.book / "plugins/guide/plaene.yml").write_text(yaml.safe_dump(data))
        errors = self.run_check()["errors"]
        self.assertTrue(any("Quelle fehlt" in e for e in errors))
        self.assertTrue(any("Lizenz fehlt" in e for e in errors))

    def test_invalid_art(self):
        data = yaml.safe_load((self.book / "plugins/guide/plaene.yml").read_text())
        data["plaene"][0]["art"] = "plan3d"
        (self.book / "plugins/guide/plaene.yml").write_text(yaml.safe_dump(data))
        self.assertTrue(any("art“ muss plan oder karte" in e for e in self.run_check()["errors"]))


    def test_generated_map_without_license(self):
        (self.book / "plugins/guide/karten").mkdir()
        (self.book / "plugins/guide/karten/karte-ch-02.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (self.book / "plugins/guide/karten.yml").write_text(yaml.safe_dump({"karten": [
            {"kapitel": "ch-02", "titel": "Karte Kapitel 2", "pfad": "plugins/guide/karten/karte-ch-02.png",
             "quelle": "OpenStreetMap", "ai_generated": False, "hinweis": "Nicht zur Navigation."}
        ]}, allow_unicode=True), encoding="utf-8")
        errors = self.run_check()["errors"]
        self.assertTrue(any("Lizenz fehlt" in e for e in errors))

    def test_generated_map_ai_is_error(self):
        (self.book / "plugins/guide/karten").mkdir()
        (self.book / "plugins/guide/karten/karte-ch-02.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (self.book / "plugins/guide/karten.yml").write_text(yaml.safe_dump({"karten": [
            {"kapitel": "ch-02", "titel": "Karte Kapitel 2", "pfad": "plugins/guide/karten/karte-ch-02.png",
             "quelle": "OpenStreetMap", "lizenz": "ODbL 1.0", "ai_generated": True,
             "hinweis": "Nicht zur Navigation."}
        ]}, allow_unicode=True), encoding="utf-8")
        self.assertTrue(any("KI-erzeugte" in e for e in self.run_check()["errors"]))

    def test_generated_map_with_unconfirmed_place(self):
        places = yaml.safe_load((self.book / "story/places.yml").read_text(encoding="utf-8"))["places"]
        places.append({"id": "pl-pula", "name": "Pula", "position": {"lat": 44.87, "lon": 13.85, "source": "suggested"}})
        (self.book / "story/places.yml").write_text(yaml.safe_dump({"places": places}, allow_unicode=True), encoding="utf-8")
        (self.book / "plugins/guide/karten").mkdir()
        (self.book / "plugins/guide/karten/karte-ch-02.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (self.book / "plugins/guide/karten.yml").write_text(yaml.safe_dump({"karten": [
            {"kapitel": "ch-02", "titel": "Karte Kapitel 2", "pfad": "plugins/guide/karten/karte-ch-02.png",
             "quelle": "OpenStreetMap", "lizenz": "ODbL 1.0", "ai_generated": False,
             "hinweis": "Nicht zur Navigation.", "orte": ["pl-pula"]}
        ]}, allow_unicode=True), encoding="utf-8")
        errors = self.run_check()["errors"]
        self.assertTrue(any("pl-pula" in e and "keine bestätigte Position" in e for e in errors))

    def test_geocoding_suggestions_are_a_hint(self):
        (self.book / "plugins/guide/geocoding.yml").write_text(yaml.safe_dump({"vorschlaege": [
            {"ort": "pl-pula", "name": "Pula",
             "position": {"lat": 44.87, "lon": 13.85, "source": "suggested"},
             "dienst": "nominatim", "abgefragt": "2026-12-14", "treffer": 1}
        ]}, allow_unicode=True), encoding="utf-8")
        result = self.run_check()
        self.assertEqual(result["errors"], [])
        self.assertTrue(any("Geocoding-Vorschläge" in h for h in result["hints"]))


if __name__ == "__main__":
    unittest.main()
