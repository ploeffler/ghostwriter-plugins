"""Q229: Netzfreigabe, Hostliste und Probeaufruf."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN / "scripts"))
import net  # noqa: E402


class NetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = Path(self.tmp.name)

    def write_config(self, guide):
        (self.book / "ghostwriter.yml").write_text(yaml.safe_dump({"plugins": {"guide": guide}}), encoding="utf-8")

    def test_approved_only_with_true(self):
        self.write_config({})
        self.assertFalse(net.approved(self.book))
        self.write_config({"network": True})
        self.assertTrue(net.approved(self.book))
        self.write_config({"network": "ja"})
        self.assertFalse(net.approved(self.book))

    def test_blocked_message_names_hosts_and_place(self):
        message = net.blocked_message()
        self.assertIn("tile.openstreetmap.org", message)
        self.assertIn("nominatim.openstreetmap.org", message)
        self.assertIn("plugins.guide.network", message)
        self.assertIn("Allowed domains", message)

    def test_probe_tile(self):
        ok, message = net.probe("karte", lambda url: b"\x89PNG\r\n\x1a\nrest")
        self.assertTrue(ok)
        self.assertIn("tile.openstreetmap.org", message)

    def test_probe_geocode(self):
        ok, message = net.probe("geocode", lambda url: b'[{"lat": "45.6", "lon": "13.7"}]')
        self.assertTrue(ok)
        self.assertIn("nominatim.openstreetmap.org", message)

    def test_probe_reports_error(self):
        def fail(url):
            raise net.NetworkError("gesperrt")
        ok, message = net.probe("karte", fail)
        self.assertFalse(ok)
        self.assertIn("gesperrt", message)


if __name__ == "__main__":
    unittest.main()
