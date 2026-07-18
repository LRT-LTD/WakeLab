import json
import re
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
class PrivacyAndStructureTests(unittest.TestCase):
    def test_example_contains_no_private_topology(self):
        text = (ROOT / "config.example.json").read_text()
        self.assertNotRegex(text, r"\b10\.")
        self.assertNotRegex(text, r"\b192\.168\.")
        self.assertNotRegex(text, r"\b172\.(1[6-9]|2\d|3[01])\.")
        config = json.loads(text)
        self.assertIsNone(config["host_ip"])
        self.assertIsNone(config["gateway_ip"])
    def test_source_is_path_portable(self):
        for path in ROOT.rglob("*"):
            if path.is_file() and ".git" not in path.parts:
                text = path.read_text(encoding="utf-8", errors="ignore")
                private_path = "/" + "opt" + "/" + "wakelab"
                self.assertNotIn(private_path, text, str(path))
    def test_tools_views_and_endpoints(self):
        shell = (ROOT / "web" / "wol-shell.html").read_text()
        mappings = {"status": "/api/status", "summary": "/api/summary", "services": "/api/services", "network": "/api/network-map", "wol": "/api/wol", "api": "/api"}
        self.assertEqual(len(re.findall(r'data-view="', shell)), 6)
        for view, endpoint in mappings.items():
            self.assertIn(f'{view}: "{endpoint}"', shell)
        self.assertIn("fallbackCopyText", shell)
        self.assertIn('fetchJson("/api/config")', shell)
    def test_direct_python_dependencies_are_declared(self):
        requirements = (ROOT / "requirements.txt").read_text().lower()
        self.assertIn("flask", requirements)
        self.assertIn("zeroconf", requirements)
if __name__ == "__main__":
    unittest.main()
