"""Q229: Geocoding-Vorschläge, suggested und Bestätigung."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN / "scripts"))
import geocode  # noqa: E402


class GeocodeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = Path(self.tmp.name)
        (self.book / "story").mkdir()
        (self.book / "plugins" / "guide").mkdir(parents=True)
        self.write_config()
        self.write_places()

    def write_config(self, network=True):
        (self.book / "ghostwriter.yml").write_text(yaml.safe_dump({"plugins": {"guide": {"network": network}}}), encoding="utf-8")

    def write_places(self):
        (self.book / "story" / "places.yml").write_text(yaml.safe_dump({"places": [
            {"id": "pl-triest", "name": "Triest"},
            {"id": "pl-rovinj", "name": "Rovinj", "position": {"lat": 45.08, "lon": 13.64, "source": "confirmed"}},
            {"id": "pl-pula", "name": "Pula", "position": {"lat": 44.87, "lon": 13.85, "source": "suggested"}},
            {"id": "pl-porec", "name": "Poreč"},
        ]}, allow_unicode=True), encoding="utf-8")

    def fake(self, calls=None):
        def fetch(url):
            if calls is not None:
                calls.append(url)
            return json.dumps([{"lat": "45.6495", "lon": "13.7768",
                                "display_name": "Triest, Italien", "type": "city"}]).encode()
        return fetch

    def test_suggestions_are_only_suggested(self):
        before = (self.book / "story/places.yml").read_text(encoding="utf-8")
        result = geocode.suggestions(self.book, fetch=self.fake(), sleep=lambda seconds: None, today=None)
        self.assertNotIn("error", result)
        self.assertEqual([e["ort"] for e in result["vorschlaege"]], ["pl-triest", "pl-porec"])
        saved = yaml.safe_load((self.book / "plugins/guide/geocoding.yml").read_text(encoding="utf-8"))
        self.assertTrue(all(e["position"]["source"] == "suggested" for e in saved["vorschlaege"]))
        self.assertEqual((self.book / "story/places.yml").read_text(encoding="utf-8"), before)

    def test_refresh_includes_suggested(self):
        result = geocode.suggestions(self.book, refresh=True, fetch=self.fake(), sleep=lambda seconds: None)
        self.assertIn("pl-pula", [e["ort"] for e in result["vorschlaege"]])

    def test_only_and_limit(self):
        calls = []
        result = geocode.suggestions(self.book, only=["pl-triest", "pl-porec"], limit=1,
                                     fetch=self.fake(calls), sleep=lambda seconds: None)
        self.assertEqual([e["ort"] for e in result["vorschlaege"]], ["pl-triest"])
        self.assertEqual(len(calls), 1)

    def test_without_approval_no_network(self):
        self.write_config(network=False)
        calls = []
        result = geocode.suggestions(self.book, fetch=self.fake(calls), sleep=lambda seconds: None)
        self.assertIn("plugins.guide.network", result["error"])
        self.assertEqual(calls, [])
        self.assertFalse((self.book / "plugins/guide/geocoding.yml").exists())

    def test_rate_limit_between_queries(self):
        sleeps = []
        geocode.suggestions(self.book, fetch=self.fake(), sleep=sleeps.append)
        self.assertEqual(sleeps, [1.0])

    def test_search_without_result_is_missing(self):
        result = geocode.suggestions(self.book, only=["pl-triest"], fetch=lambda url: b"[]", sleep=lambda seconds: None)
        self.assertEqual(result["vorschlaege"], [])
        self.assertEqual(result["missing"], ["pl-triest"])

    def write_suggestion(self, place_id="pl-triest"):
        (self.book / "plugins" / "guide" / "geocoding.yml").write_text(yaml.safe_dump({"vorschlaege": [
            {"ort": place_id, "name": "Triest",
             "position": {"lat": 45.6495, "lon": 13.7768, "source": "suggested"},
             "dienst": "nominatim", "abgefragt": "2026-12-14", "treffer": 1,
             "note": "Vorschlag aus dem Ortsnamen; vor dem Druck bestätigen."}
        ]}, allow_unicode=True), encoding="utf-8")

    def test_apply_dry_run_changes_nothing(self):
        self.write_suggestion()
        before = (self.book / "story/places.yml").read_text(encoding="utf-8")
        result = geocode.apply(self.book, "pl-triest")
        self.assertIn("position", result["block"])
        self.assertEqual((self.book / "story/places.yml").read_text(encoding="utf-8"), before)

    def test_apply_confirm_writes_confirmed(self):
        self.write_suggestion()
        result = geocode.apply(self.book, "pl-triest", confirm=True)
        self.assertEqual(result["position"]["source"], "confirmed")
        places = yaml.safe_load((self.book / "story/places.yml").read_text(encoding="utf-8"))["places"]
        triest = next(p for p in places if p["id"] == "pl-triest")
        self.assertEqual(triest["position"]["source"], "confirmed")
        saved = yaml.safe_load((self.book / "plugins/guide/geocoding.yml").read_text(encoding="utf-8"))
        self.assertEqual(saved["vorschlaege"], [])

    def test_apply_refuses_confirmed_without_force(self):
        self.write_suggestion("pl-rovinj")
        result = geocode.apply(self.book, "pl-rovinj")
        self.assertIn("bereits eine bestätigte Position", result["error"])


if __name__ == "__main__":
    unittest.main()
