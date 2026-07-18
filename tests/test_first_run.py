import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
import importlib.util
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
class FirstRunTests(unittest.TestCase):
    def test_empty_runtime_initialization_without_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            config = json.loads((ROOT / "config.example.json").read_text())
            config_path = temporary / "config.json"
            data_dir = temporary / "data"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            environment = os.environ.copy()
            environment.update({"WAKELAB_CONFIG": str(config_path), "WAKELAB_DATA_DIR": str(data_dir), "PYTHONDONTWRITEBYTECODE": "1"})
            subprocess.run([sys.executable, str(ROOT / "scripts" / "init-runtime")], cwd=ROOT, env=environment, check=True, capture_output=True, text=True)
            database = data_dir / "database" / "wakelab.db"
            inventory = data_dir / "scans" / "wakelab-master-inventory.json"
            self.assertTrue(database.is_file())
            self.assertEqual(json.loads(inventory.read_text())["devices"], [])
            self.assertTrue((data_dir / "logs").is_dir())
            with sqlite3.connect(database) as connection:
                count = connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            self.assertEqual(count, 0)
            self.assertTrue(inventory.is_file())

    def test_configuration_checker_uses_isolated_config(self):
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            config_path = temporary / "config.json"
            config_path.write_text(
                (ROOT / "config.example.json").read_text(), encoding="utf-8"
            )
            environment = os.environ.copy()
            environment.update(
                {
                    "WAKELAB_CONFIG": str(config_path),
                    "WAKELAB_DATA_DIR": str(temporary / "data"),
                    "PYTHONDONTWRITEBYTECODE": "1",
                }
            )
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "check-config")],
                cwd=ROOT,
                env=environment,
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Configuration is valid", result.stdout)
            self.assertIn("Network scanning remains user initiated", result.stdout)

    def test_api_empty_state_on_isolated_loopback_port(self):
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            config = json.loads((ROOT / "config.example.json").read_text())
            config_path = temporary / "config.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            data_dir = temporary / "data"
            scan_dir = data_dir / "scans"
            scan_dir.mkdir(parents=True)
            (scan_dir / "wakelab-master-inventory.json").write_text(
                json.dumps({"schema_version": 1, "devices": []}),
                encoding="utf-8",
            )
            environment = {"WAKELAB_CONFIG": str(config_path), "WAKELAB_DATA_DIR": str(data_dir)}
            with patch.dict(os.environ, environment):
                spec = importlib.util.spec_from_file_location("clean_api", ROOT / "api" / "app.py")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                server = module.WakeLabHTTPServer(("127.0.0.1", 0), module.WakeLabAPIHandler)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    port = server.server_address[1]
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status") as response:
                        status = json.load(response)
                    self.assertEqual(status["status"], "running")
                    self.assertEqual(status["device_count"], 0)
                    self.assertTrue(status["inventory_loaded"])
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/config") as response:
                        public_config = json.load(response)
                    self.assertEqual(public_config["app_port"], 8088)
                    json_endpoints = (
                        "/api/summary",
                        "/api/devices",
                        "/api/vendors",
                        "/api/services",
                        "/api/wol",
                        "/api/network-map",
                    )
                    for endpoint in json_endpoints:
                        with self.subTest(endpoint=endpoint):
                            with urllib.request.urlopen(
                                f"http://127.0.0.1:{port}{endpoint}"
                            ) as response:
                                self.assertEqual(response.status, 200)
                                json.load(response)
                    for endpoint in ("/", "/inventory"):
                        with self.subTest(endpoint=endpoint):
                            with urllib.request.urlopen(
                                f"http://127.0.0.1:{port}{endpoint}"
                            ) as response:
                                self.assertEqual(response.status, 200)
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=2)

    def test_flask_dashboard_on_isolated_loopback_port(self):
        from werkzeug.serving import make_server

        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            config = json.loads((ROOT / "config.example.json").read_text())
            config_path = temporary / "config.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            environment = {
                "WAKELAB_CONFIG": str(config_path),
                "WAKELAB_DATA_DIR": str(temporary / "data"),
            }
            with patch.dict(os.environ, environment):
                spec = importlib.util.spec_from_file_location(
                    "clean_flask_app", ROOT / "app.py"
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                server = make_server("127.0.0.1", 0, module.app)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    port = server.server_port
                    with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/"
                    ) as response:
                        body = response.read().decode("utf-8")
                        self.assertEqual(response.status, 200)
                    self.assertIn("WakeLab", body)
                    self.assertIn("DEV-0.2.2", body)
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=2)
if __name__ == "__main__":
    unittest.main()
