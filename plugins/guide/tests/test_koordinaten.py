"""Q228: Umrechnung Dezimalgrad ↔ Grad/Dezimalminuten."""
import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import koordinaten  # noqa: E402


class KoordinatenTest(unittest.TestCase):
    def test_nautical_example(self):
        self.assertEqual(koordinaten.to_text(45.6433, 13.7583), "45°38,6′ N 013°45,5′ E")

    def test_south_and_west(self):
        self.assertEqual(koordinaten.to_text(-33.865, -151.209), "33°51,9′ S 151°12,5′ W")

    def test_profiles(self):
        self.assertEqual(koordinaten.to_text(45.6433, 13.7583, profile="revier"), "45°38,6′ N 013°45,5′ E")
        self.assertEqual(koordinaten.to_text(45.6433, 13.7583, profile="wandern"), "45°38,6′ N 13°45,5′ E")
        self.assertEqual(koordinaten.to_text(45.6433, 13.7583, profile="rad"), "45°38,6′ N 13°45,5′ E")
        self.assertEqual(koordinaten.to_text(45.6433, 13.7583, profile="stadt"), "45°38,6′ N 13°45,5′ E")
        with self.assertRaises(ValueError):
            koordinaten.to_text(45.0, 13.0, profile="unbekannt")

    def test_rounding_at_minute_boundary(self):
        self.assertEqual(koordinaten.to_text(45.99999, 13.0), "46°00,0′ N 013°00,0′ E")
        self.assertEqual(koordinaten.to_text(45.999, 13.0), "45°59,9′ N 013°00,0′ E")

    def test_parse_and_roundtrip(self):
        for lat, lon in [(45.6433, 13.7583), (-33.865, 151.209), (0.5, -0.5), (89.999, -179.999)]:
            shown = koordinaten.to_text(lat, lon)
            back = koordinaten.from_text(shown)
            self.assertEqual(koordinaten.to_text(*back), shown)

    def test_parse_accepts_dot_and_short_degrees(self):
        self.assertEqual(koordinaten.from_text("45°38.6′ N 13°45.5′ E")[0], 45 + 38.6 / 60)
        self.assertAlmostEqual(koordinaten.from_text("45°38,6′ N 13°45,5′ E")[1], 13 + 45.5 / 60)

    def test_parse_rejects_invalid(self):
        for value in ("45°38,6′ N", "45°60,0′ N 013°00,0′ E", "45°38,6′ N 13°45,5′ N", "keine Koordinate"):
            with self.assertRaises(ValueError):
                koordinaten.from_text(value)

    def test_cli(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(koordinaten.main(["45.6433", "13.7583"]), 0)
            self.assertEqual(koordinaten.main(["--reverse", "45°38,6′ N 013°45,5′ E"]), 0)
            self.assertEqual(koordinaten.main(["45.6433"]), 2)


if __name__ == "__main__":
    unittest.main()
