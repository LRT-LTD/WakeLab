import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from wakelab.config.loader import ConfigError, get_data_dir, load_config
ROOT = Path(__file__).resolve().parents[1]
class ConfigTests(unittest.TestCase):
    def test_example_is_valid_and_loopback_bound(self):
        config = load_config(ROOT / "config.example.json")
        self.assertEqual(config["listen_host"], "127.0.0.1")
        self.assertIsNone(config["default_subnet"])
        self.assertEqual(config["app_version"], "DEV-0.2.2")
    def test_missing_config_has_actionable_error(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "config.example.json"):
                load_config(Path(directory) / "missing.json")
    def test_data_directory_override(self):
        config = json.loads((ROOT / "config.example.json").read_text())
        with patch.dict(os.environ, {"WAKELAB_DATA_DIR": "/tmp/wakelab-test-data"}):
            self.assertEqual(get_data_dir(config), Path("/tmp/wakelab-test-data"))
if __name__ == "__main__":
    unittest.main()
