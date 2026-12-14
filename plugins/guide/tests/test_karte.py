"""Q229: Übersichtskarte je Kapitel aus bestätigten Ortsfeldern."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from PIL import Image

PLUGIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN / "scripts"))
import karte  # noqa: E402


def tile(url):
    buffer = io.BytesIO()
    Image.new("RGB", (256, 256), "#d9e8f5").save(buffer, "PNG")
    return buffer.getvalue()


class KarteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = Path(self.tmp.name)
        (self.book / "story").mkdir()
        (self.book / "plugins" / "guide").mkdir(parents=True)
        (self.book / "chapters/01/sections").mkdir(parents=True)
        (self.book / "chapters/02/sections").mkdir(parents=True)
        (self.book / "chapters/01/sections/01.md").write_text(
            "Triest [](ort:pl-triest), Rovinj [](ort:pl-rovinj).", encoding="utf-8")
        (self.book / "chapters/02/sections/01.md").write_text("Pula [](ort:pl-pula).", encoding="utf-8")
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

    def write_config(self, network=True):
        (self.book / "ghostwriter.yml").write_text(yaml.safe_dump({
            "project": {"title": "Revierführer Adria"},
            "plugins": {"guide": {"network": network}},
            "structure": {"chapters": [
                {"id": "ch-01", "title": "Kapitel 1", "sections": [
                    {"id": "sec-1", "title": "Triest", "path": "chapters/01/sections/01.md"}]},
                {"id": "ch-02", "title": "Kapitel 2", "sections": [
                    {"id": "sec-2", "title": "Pula", "path": "chapters/02/sections/01.md"}]},
            ]},
        }), encoding="utf-8")

    def test_one_map_per_chapter_with_license(self):
        result = karte.run(self.book, fetch=tile)
        self.assertNotIn("error", result)
        self.assertEqual([e["kapitel"] for e in result["karten"]], ["ch-01"])
        entry = result["karten"][0]
        self.assertEqual(entry["lizenz"], "ODbL 1.0")
        self.assertIs(entry["ai_generated"], False)
        self.assertEqual(entry["orte"], ["pl-triest", "pl-rovinj"])
        self.assertTrue((self.book / entry["pfad"]).is_file())
        saved = yaml.safe_load((self.book / "plugins/guide/karten.yml").read_text(encoding="utf-8"))
        self.assertEqual(saved["karten"][0]["quelle"], "OpenStreetMap")

    def test_png_is_valid_and_sized(self):
        result = karte.run(self.book, width=900, height=700, fetch=tile)
        with Image.open(self.book / result["karten"][0]["pfad"]) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (900, 700))

    def test_without_approval_writes_nothing(self):
        self.write_config(network=False)
        result = karte.run(self.book, fetch=tile)
        self.assertIn("plugins.guide.network", result["error"])
        self.assertFalse((self.book / "plugins/guide/karten.yml").exists())
        self.assertFalse((self.book / "plugins/guide/karten").exists())

    def test_chapter_without_confirmed_positions(self):
        result = karte.run(self.book, chapter="ch-02", fetch=tile)
        self.assertEqual(result["karten"], [])
        self.assertIn("Keine bestätigten Positionen", result["note"])

    def test_chapter_filter(self):
        result = karte.run(self.book, chapter="ch-01", fetch=tile)
        self.assertEqual([e["kapitel"] for e in result["karten"]], ["ch-01"])

    def test_probe_checks_both_hosts(self):
        def fetch(url):
            return tile(url) if "tile.openstreetmap.org" in url else json.dumps([]).encode()
        result = karte.run(self.book, probe=True, fetch=fetch)
        self.assertEqual(len(result["probe"]), 2)
        self.assertTrue(all(ok for _, ok, _ in result["probe"]))

    def test_keeps_other_entries(self):
        (self.book / "plugins" / "guide" / "karten.yml").write_text(yaml.safe_dump({"karten": [
            {"kapitel": "ch-99", "titel": "Alt", "pfad": "plugins/guide/karten/karte-ch-99.png",
             "quelle": "OpenStreetMap", "lizenz": "ODbL 1.0", "ai_generated": False,
             "hinweis": "Nicht zur Navigation."}
        ]}, allow_unicode=True), encoding="utf-8")
        karte.run(self.book, fetch=tile)
        saved = yaml.safe_load((self.book / "plugins/guide/karten.yml").read_text(encoding="utf-8"))
        self.assertEqual([e["kapitel"] for e in saved["karten"]], ["ch-99", "ch-01"])


if __name__ == "__main__":
    unittest.main()
