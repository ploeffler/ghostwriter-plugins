"""Q228: GPX-Export je Kapitel."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

import yaml

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN / "exports" / "gpx.py"
NS = {"gpx": "http://www.topografix.com/GPX/1/1"}


class GpxExportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = Path(self.tmp.name)
        (self.book / "story").mkdir()
        (self.book / "plugins" / "guide").mkdir(parents=True)
        (self.book / "chapters" / "01" / "sections").mkdir(parents=True)
        (self.book / "chapters" / "02" / "sections").mkdir(parents=True)
        (self.book / "chapters/01/sections/01.md").write_text(
            "Triest [](ort:pl-triest), Pula [](ort:pl-pula), Rovinj [](ort:pl-rovinj).", encoding="utf-8")
        (self.book / "chapters/02/sections/01.md").write_text("Rovinj [](ort:pl-rovinj).", encoding="utf-8")
        self.write_config()
        (self.book / "story" / "places.yml").write_text(yaml.safe_dump({"places": [
            {"id": "pl-triest", "name": "Triest", "position": {"lat": 45.64, "lon": 13.76, "source": "confirmed"}},
            {"id": "pl-rovinj", "name": "Rovinj", "position": {"lat": 45.08, "lon": 13.64, "source": "confirmed"}},
            {"id": "pl-pula", "name": "Pula", "position": {"lat": 44.87, "lon": 13.85, "source": "suggested"}},
        ]}), encoding="utf-8")
        (self.book / "plugins" / "guide" / "einheiten.yml").write_text(yaml.safe_dump({"einheiten": [
            {"titel": "Triest", "ort": "pl-triest", "koordinate": "45°38,4′ N 013°45,6′ E", "koordinate_bestaetigt": True},
            {"titel": "Rovinj", "ort": "pl-rovinj", "koordinate": "45°04,8′ N 013°38,4′ E", "koordinate_bestaetigt": True},
            {"titel": "Pula", "ort": "pl-pula", "koordinate": "44°52,2′ N 013°51,0′ E", "koordinate_bestaetigt": False},
        ]}), encoding="utf-8")

    def write_config(self, chapters=True):
        structure = {"chapters": [
            {"id": "ch-01", "title": "Kapitel 1", "sections": [
                {"id": "sec-1", "title": "Triest", "path": "chapters/01/sections/01.md"}]},
            {"id": "ch-02", "title": "Kapitel 2", "sections": [
                {"id": "sec-2", "title": "Rovinj", "path": "chapters/02/sections/01.md"}]},
        ]} if chapters else {}
        (self.book / "ghostwriter.yml").write_text(yaml.safe_dump({
            "project": {"title": "Revierführer Adria"},
            "structure": structure,
        }), encoding="utf-8")

    def run_export(self, fields=None):
        run = subprocess.run([sys.executable, str(SCRIPT)],
                             input=json.dumps({"export": "gpx", "plugin": "guide", "fields": fields or {},
                                               "book": str(self.book)}),
                             capture_output=True, text=True, cwd=PLUGIN)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def waypoints(self, content):
        root = ET.fromstring(content)
        return [(w.get("lat"), w.get("lon"), w.findtext("gpx:name", namespaces=NS))
                for w in root.findall("gpx:wpt", NS)]

    def test_one_file_per_chapter_in_book_order(self):
        result = self.run_export()
        self.assertEqual([f["path"] for f in result["files"]], ["kapitel-ch-01.gpx", "kapitel-ch-02.gpx"])
        first = self.waypoints(result["files"][0]["content"])
        self.assertEqual([w[2] for w in first], ["Triest", "Rovinj"])
        self.assertEqual(first[0][0], "45.64")
        self.assertEqual(first[0][1], "13.76")
        second = self.waypoints(result["files"][1]["content"])
        self.assertEqual([w[2] for w in second], ["Rovinj"])

    def test_only_confirmed_positions(self):
        result = self.run_export()
        text = "".join(f["content"] for f in result["files"])
        self.assertNotIn("Pula", text)
        self.assertIn("ohne Bestätigung ausgelassen", result["note"])

    def test_invalid_confirmed_coordinates_never_exported(self):
        path = self.book / "story/places.yml"
        for value in (float("nan"), float("inf"), -91, True, None):
            with self.subTest(value=value):
                data = yaml.safe_load(path.read_text())
                data["places"][0]["position"]["lat"] = value
                path.write_text(yaml.safe_dump(data))
                result = self.run_export({"geojson": True})
                content = "".join(f["content"] for f in result["files"])
                self.assertNotIn("Triest", content)
                self.assertNotIn("NaN", content)
                self.assertNotIn("Infinity", content)

    def test_geojson_optional(self):
        result = self.run_export({"geojson": True})
        names = [f["path"] for f in result["files"]]
        self.assertEqual(names, ["kapitel-ch-01.gpx", "kapitel-ch-01.geojson",
                                 "kapitel-ch-02.gpx", "kapitel-ch-02.geojson"])
        data = json.loads(result["files"][1]["content"])
        self.assertEqual(data["type"], "FeatureCollection")
        self.assertEqual([f["properties"]["name"] for f in data["features"]], ["Triest", "Rovinj"])
        self.assertEqual(data["features"][0]["geometry"]["coordinates"], [13.76, 45.64])

    def test_without_chapters_falls_back_to_units(self):
        self.write_config(chapters=False)
        result = self.run_export()
        self.assertEqual([f["path"] for f in result["files"]], ["kapitel-einheiten.gpx"])
        self.assertEqual([w[2] for w in self.waypoints(result["files"][0]["content"])], ["Triest", "Rovinj"])

    def test_no_confirmed_position_writes_nothing(self):
        (self.book / "story" / "places.yml").write_text(yaml.safe_dump({"places": [
            {"id": "pl-triest", "name": "Triest", "position": {"lat": 45.64, "lon": 13.76, "source": "suggested"}},
            {"id": "pl-rovinj", "name": "Rovinj", "position": {"lat": 45.08, "lon": 13.64, "source": "suggested"}},
            {"id": "pl-pula", "name": "Pula", "position": {"lat": 44.87, "lon": 13.85, "source": "suggested"}},
        ]}), encoding="utf-8")
        result = self.run_export()
        self.assertEqual(result["files"], [])
        self.assertIn("keine Dateien", result["note"])


if __name__ == "__main__":
    unittest.main()
