#!/usr/bin/env python3

"""
WHAT THIS SCRIPT DOES

Starts the WakeLab read-only REST API.

Inventory source:
  <data-dir>/scans/wakelab-master-inventory.json

Default listener:
  configured by local config.json

Available endpoints:
  GET /
  GET /api/status
  GET /api/config
  GET /api/summary
  GET /api/devices
  GET /api/devices?name=example-host
  GET /api/devices?vendor=example-vendor
  GET /api/devices?service=smb
  GET /api/device/192.0.2.10
  GET /api/vendors
  GET /api/services
  GET /api/wol
  GET /api/network-map

The server:
  - reads existing inventory data
  - reloads the JSON file when it changes
  - returns JSON responses
  - does not perform network scans
  - does not send Wake-on-LAN packets
  - does not modify router DHCP
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import mimetypes
import os
import signal
import sys
import threading
import time
from collections import defaultdict
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from wakelab.config.loader import get_data_dir, load_config
from wakelab.version import VERSION

CONFIG = load_config()
DEFAULT_HOST = CONFIG["listen_host"]
DEFAULT_PORT = CONFIG["api_port"]

BASE_DIR = PROJECT_ROOT
INVENTORY_FILE = (
    get_data_dir(CONFIG)
    / "scans"
    / CONFIG.get("inventory_file", "wakelab-master-inventory.json")
)


def utc_timestamp() -> str:
    """Return the current UTC time in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def clean_text(value: Any) -> str:
    """Convert a value to a trimmed string."""
    if value is None:
        return ""

    return str(value).strip()


def natural_ip_key(value: str) -> tuple[int, int]:
    """Sort valid IP addresses numerically."""
    try:
        parsed = ipaddress.ip_address(value)
        return parsed.version, int(parsed)
    except ValueError:
        return 99, 0


def has_usable_mac(device: dict[str, Any]) -> bool:
    """
    Return True when a device has a valid unicast MAC address.

    WakeLab treats this only as a Wake-on-LAN candidate.
    Actual hardware WoL support is not guaranteed.
    """
    mac = clean_text(device.get("mac"))

    if not mac or mac == "-":
        return False

    parts = mac.replace("-", ":").split(":")

    if len(parts) != 6:
        return False

    try:
        octets = [int(part, 16) for part in parts]
    except ValueError:
        return False

    if any(octet < 0 or octet > 255 for octet in octets):
        return False

    if all(octet == 0 for octet in octets):
        return False

    # Multicast MAC addresses are not valid WoL target addresses.
    if octets[0] & 1:
        return False

    return True


class InventoryStore:
    """Thread-safe, automatically reloading inventory store."""

    def __init__(self, inventory_path: Path) -> None:
        self.inventory_path = inventory_path
        self.lock = threading.RLock()

        self.last_mtime_ns: int | None = None
        self.last_loaded_at: str | None = None
        self.last_error: str | None = None

        self.schema_version: int | None = None
        self.devices: list[dict[str, Any]] = []
        self.devices_by_ip: dict[str, dict[str, Any]] = {}

        self.load(force=True)

    def load(self, force: bool = False) -> bool:
        """
        Load or reload the inventory.

        Returns True when new data was loaded.
        """
        with self.lock:
            try:
                stat_result = self.inventory_path.stat()
            except FileNotFoundError:
                self.last_error = None
                self.last_mtime_ns = None
                self.schema_version = None
                self.devices = []
                self.devices_by_ip = {}
                return False
            except OSError as exc:
                self.last_error = (
                    f"Unable to inspect inventory file: {exc}"
                )
                return False

            current_mtime_ns = stat_result.st_mtime_ns

            if (
                not force
                and self.last_mtime_ns == current_mtime_ns
            ):
                return False

            try:
                with self.inventory_path.open(
                    "r",
                    encoding="utf-8",
                ) as handle:
                    payload = json.load(handle)
            except (OSError, json.JSONDecodeError) as exc:
                self.last_error = (
                    f"Unable to load inventory JSON: {exc}"
                )
                return False

            raw_devices = payload.get("devices", [])

            if not isinstance(raw_devices, list):
                self.last_error = (
                    "Inventory JSON field 'devices' is not a list"
                )
                return False

            cleaned_devices: list[dict[str, Any]] = []
            devices_by_ip: dict[str, dict[str, Any]] = {}

            for raw_device in raw_devices:
                if not isinstance(raw_device, dict):
                    continue

                ip_address = clean_text(raw_device.get("ip"))

                try:
                    ipaddress.ip_address(ip_address)
                except ValueError:
                    continue

                device = dict(raw_device)

                device["ip"] = ip_address
                device["preferred_name"] = (
                    clean_text(device.get("preferred_name")) or "-"
                )
                device["netbios_name"] = (
                    clean_text(device.get("netbios_name")) or "-"
                )
                device["mdns_name"] = (
                    clean_text(device.get("mdns_name")) or "-"
                )
                device["mac"] = (
                    clean_text(device.get("mac")) or "-"
                )
                device["vendor"] = (
                    clean_text(device.get("vendor")) or "-"
                )
                device["name_source"] = (
                    clean_text(device.get("name_source")) or "-"
                )

                services = device.get("services", [])

                if not isinstance(services, list):
                    services = []

                device["services"] = sorted(
                    {
                        clean_text(service)
                        for service in services
                        if clean_text(service)
                    },
                    key=str.casefold,
                )

                service_details = device.get(
                    "service_details",
                    [],
                )

                if not isinstance(service_details, list):
                    service_details = []

                device["service_details"] = service_details
                device["wol_candidate"] = has_usable_mac(device)

                cleaned_devices.append(device)
                devices_by_ip[ip_address] = device

            cleaned_devices.sort(
                key=lambda item: natural_ip_key(item["ip"])
            )

            self.schema_version = payload.get("schema_version")
            self.devices = cleaned_devices
            self.devices_by_ip = devices_by_ip
            self.last_mtime_ns = current_mtime_ns
            self.last_loaded_at = utc_timestamp()
            self.last_error = None

            return True

    def refresh_if_changed(self) -> None:
        """Reload the file only when its modification time changes."""
        self.load(force=False)

    def snapshot(self) -> list[dict[str, Any]]:
        """Return a copy of the current device list."""
        self.refresh_if_changed()

        with self.lock:
            return [dict(device) for device in self.devices]

    def get_device(self, ip_address: str) -> dict[str, Any] | None:
        """Return one device by exact IP address."""
        self.refresh_if_changed()

        with self.lock:
            device = self.devices_by_ip.get(ip_address)
            return dict(device) if device is not None else None

    def status(self) -> dict[str, Any]:
        """Return inventory and API status information."""
        self.refresh_if_changed()

        with self.lock:
            inventory_exists = self.inventory_path.is_file()

            try:
                file_size = self.inventory_path.stat().st_size
            except OSError:
                file_size = None

            return {
                "status": (
                    "running"
                    if self.last_error is None
                    else "degraded"
                ),
                "version": VERSION,
                "inventory_loaded": self.last_mtime_ns is not None,
                "inventory_file": str(self.inventory_path),
                "inventory_exists": inventory_exists,
                "inventory_size_bytes": file_size,
                "inventory_schema_version": self.schema_version,
                "device_count": len(self.devices),
                "last_loaded_at": self.last_loaded_at,
                "last_error": self.last_error,
                "server_time": utc_timestamp(),
            }


STORE = InventoryStore(INVENTORY_FILE)


class WakeLabAPIHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the WakeLab API."""

    server_version = f"WakeLabAPI/{VERSION}"
    sys_version = ""

    def log_message(
        self,
        format_string: str,
        *args: Any,
    ) -> None:
        """Write a compact request log."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        client = self.client_address[0]

        sys.stdout.write(
            f"{timestamp} "
            f"{client} "
            f"{format_string % args}\n"
        )
        sys.stdout.flush()

    def send_json(
        self,
        payload: Any,
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        """Send one JSON response."""
        encoded = json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
        ).encode("utf-8")

        self.send_response(status.value)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8",
        )
        self.send_header(
            "Content-Length",
            str(len(encoded)),
        )
        self.send_header(
            "Cache-Control",
            "no-store",
        )
        self.send_header(
            "Access-Control-Allow-Origin",
            "*",
        )
        self.send_header(
            "Access-Control-Allow-Methods",
            "GET, OPTIONS",
        )
        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type",
        )
        self.end_headers()

        self.wfile.write(encoded)

    def send_error_json(
        self,
        status: HTTPStatus,
        message: str,
        details: Any | None = None,
    ) -> None:
        """Send a consistent JSON error response."""
        payload: dict[str, Any] = {
            "error": status.phrase,
            "message": message,
            "status": status.value,
        }

        if details is not None:
            payload["details"] = details

        self.send_json(payload, status=status)

    def do_OPTIONS(self) -> None:
        """Handle browser CORS preflight requests."""
        self.send_response(HTTPStatus.NO_CONTENT.value)
        self.send_header(
            "Access-Control-Allow-Origin",
            "*",
        )
        self.send_header(
            "Access-Control-Allow-Methods",
            "GET, OPTIONS",
        )
        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type",
        )
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        """Route HTTP GET requests."""
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)

        if path == "/":
            self.route_dashboard()
            return

        if path in {"/inventory", "/inventory/"}:
            self.route_inventory_dashboard()
            return

        if path in {"/api", "/api/"}:
            self.route_root()
            return

        if path == "/api/status":
            self.send_json(STORE.status())
            return

        if path == "/api/config":
            self.route_public_config()
            return

        if path == "/api/summary":
            self.route_summary()
            return

        if path == "/api/devices":
            self.route_devices(query)
            return

        if path.startswith("/api/device/"):
            ip_address = path.removeprefix("/api/device/")
            self.route_device(ip_address)
            return

        if path == "/api/vendors":
            self.route_vendors()
            return

        if path == "/api/services":
            self.route_services()
            return

        if path == "/api/wol":
            self.route_wol()
            return

        if path == "/api/network-map":
            self.route_network_map()
            return

        self.send_error_json(
            HTTPStatus.NOT_FOUND,
            f"Unknown endpoint: {path}",
        )


    def serve_html_file(
        self,
        html_file: Path,
        description: str,
    ) -> None:
        """Serve an existing HTML file without changing API data."""
        try:
            encoded = html_file.read_bytes()
        except OSError as exc:
            self.send_error_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                f"{description} could not be loaded",
                details=str(exc),
            )
            return

        self.send_response(HTTPStatus.OK.value)
        self.send_header(
            "Content-Type",
            "text/html; charset=utf-8",
        )
        self.send_header(
            "Content-Length",
            str(len(encoded)),
        )
        self.send_header(
            "Cache-Control",
            "no-store",
        )
        self.end_headers()
        self.wfile.write(encoded)

    def route_inventory_dashboard(self) -> None:
        """Serve the optional WakeLab inventory module."""
        self.serve_html_file(
            BASE_DIR / "web" / "inventory.html",
            "WakeLab inventory dashboard",
        )


    def route_dashboard(self) -> None:
        """Serve the tabbed shell containing the original WOL application."""
        self.serve_html_file(
            BASE_DIR / "web" / "wol-shell.html",
            "WakeLab WOL dashboard shell",
        )


    def route_root(self) -> None:
        """Describe the API and available endpoints."""
        self.send_json(
            {
                "application": "WakeLab API",
                "version": VERSION,
                "read_only": True,
                "inventory": str(INVENTORY_FILE),
                "endpoints": {
                    "status": "/api/status",
                    "config": "/api/config",
                    "summary": "/api/summary",
                    "devices": "/api/devices",
                    "device": "/api/device/<ip>",
                    "vendors": "/api/vendors",
                    "services": "/api/services",
                    "wol_candidates": "/api/wol",
                    "network_map": "/api/network-map",
                },
                "device_filters": {
                    "name": "/api/devices?name=example-host",
                    "vendor": "/api/devices?vendor=example-vendor",
                    "service": "/api/devices?service=smb",
                },
            }
        )

    def route_public_config(self) -> None:
        """Return non-sensitive browser configuration."""
        self.send_json(
            {
                "version": VERSION,
                "app_port": CONFIG["app_port"],
            }
        )

    def route_summary(self) -> None:
        """Return high-level inventory statistics."""
        devices = STORE.snapshot()

        named_devices = sum(
            1
            for device in devices
            if device.get("preferred_name") != "-"
        )

        netbios_devices = sum(
            1
            for device in devices
            if device.get("netbios_name") != "-"
        )

        mdns_devices = sum(
            1
            for device in devices
            if device.get("mdns_name") != "-"
        )

        service_devices = sum(
            1
            for device in devices
            if device.get("services")
        )

        mac_devices = sum(
            1
            for device in devices
            if device.get("mac") != "-"
        )

        wol_candidates = sum(
            1
            for device in devices
            if device.get("wol_candidate")
        )

        unnamed_devices = len(devices) - named_devices

        self.send_json(
            {
                "devices": len(devices),
                "named_devices": named_devices,
                "unnamed_devices": unnamed_devices,
                "devices_with_mac": mac_devices,
                "netbios_devices": netbios_devices,
                "mdns_devices": mdns_devices,
                "devices_with_services": service_devices,
                "wol_candidates": wol_candidates,
                "generated_at": utc_timestamp(),
            }
        )

    def route_devices(
        self,
        query: dict[str, list[str]],
    ) -> None:
        """Return the complete or filtered device list."""
        devices = STORE.snapshot()

        name_filter = clean_text(
            query.get("name", [""])[0]
        ).casefold()

        vendor_filter = clean_text(
            query.get("vendor", [""])[0]
        ).casefold()

        service_filter = clean_text(
            query.get("service", [""])[0]
        ).casefold()

        filtered: list[dict[str, Any]] = []

        for device in devices:
            if name_filter:
                searchable_names = " ".join(
                    [
                        clean_text(device.get("preferred_name")),
                        clean_text(device.get("netbios_name")),
                        clean_text(device.get("mdns_name")),
                    ]
                ).casefold()

                if name_filter not in searchable_names:
                    continue

            if vendor_filter:
                vendor = clean_text(
                    device.get("vendor")
                ).casefold()

                if vendor_filter not in vendor:
                    continue

            if service_filter:
                services = [
                    clean_text(service).casefold()
                    for service in device.get("services", [])
                ]

                if not any(
                    service_filter in service
                    for service in services
                ):
                    continue

            filtered.append(device)

        self.send_json(
            {
                "count": len(filtered),
                "filters": {
                    "name": name_filter or None,
                    "vendor": vendor_filter or None,
                    "service": service_filter or None,
                },
                "devices": filtered,
            }
        )

    def route_device(self, ip_address: str) -> None:
        """Return a single device by IP address."""
        try:
            ipaddress.ip_address(ip_address)
        except ValueError:
            self.send_error_json(
                HTTPStatus.BAD_REQUEST,
                "Invalid IP address",
                details=ip_address,
            )
            return

        device = STORE.get_device(ip_address)

        if device is None:
            self.send_error_json(
                HTTPStatus.NOT_FOUND,
                "Device not found",
                details=ip_address,
            )
            return

        self.send_json(device)

    def route_vendors(self) -> None:
        """Group devices by hardware vendor."""
        devices = STORE.snapshot()
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

        for device in devices:
            vendor = clean_text(device.get("vendor")) or "-"
            grouped[vendor].append(device)

        vendors = []

        for vendor in sorted(grouped, key=str.casefold):
            vendor_devices = grouped[vendor]

            vendors.append(
                {
                    "vendor": vendor,
                    "count": len(vendor_devices),
                    "devices": [
                        {
                            "ip": device["ip"],
                            "preferred_name": device[
                                "preferred_name"
                            ],
                            "mac": device["mac"],
                        }
                        for device in vendor_devices
                    ],
                }
            )

        self.send_json(
            {
                "vendor_count": len(vendors),
                "vendors": vendors,
            }
        )

    def route_services(self) -> None:
        """Group devices by discovered service label."""
        devices = STORE.snapshot()
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

        for device in devices:
            for service in device.get("services", []):
                grouped[service].append(device)

        services = []

        for service in sorted(grouped, key=str.casefold):
            service_devices = grouped[service]

            services.append(
                {
                    "service": service,
                    "device_count": len(service_devices),
                    "devices": [
                        {
                            "ip": device["ip"],
                            "preferred_name": device[
                                "preferred_name"
                            ],
                        }
                        for device in service_devices
                    ],
                }
            )

        self.send_json(
            {
                "service_count": len(services),
                "services": services,
            }
        )

    def route_wol(self) -> None:
        """
        Return Wake-on-LAN candidates.

        A candidate has a syntactically valid unicast MAC address.
        This does not prove that the device firmware/NIC supports WoL.
        """
        candidates = [
            device
            for device in STORE.snapshot()
            if device.get("wol_candidate")
        ]

        self.send_json(
            {
                "count": len(candidates),
                "note": (
                    "Candidates have usable MAC addresses. "
                    "Hardware Wake-on-LAN support is not yet verified."
                ),
                "devices": candidates,
            }
        )

    def route_network_map(self) -> None:
        """Return compact device records for a future network map."""
        devices = STORE.snapshot()

        nodes = [
            {
                "id": device["ip"],
                "ip": device["ip"],
                "label": (
                    device["preferred_name"]
                    if device["preferred_name"] != "-"
                    else device["ip"]
                ),
                "hostname": device["preferred_name"],
                "mac": device["mac"],
                "vendor": device["vendor"],
                "services": device["services"],
                "wol_candidate": device["wol_candidate"],
            }
            for device in devices
        ]

        self.send_json(
            {
                "network": CONFIG.get("default_subnet") or "Not configured",
                "node_count": len(nodes),
                "nodes": nodes,
                "edges": [],
            }
        )


class WakeLabHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server with clean socket reuse."""

    daemon_threads = True
    allow_reuse_address = True


def parse_arguments() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        description="WakeLab read-only REST API"
    )

    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"Listening address (default: {DEFAULT_HOST})",
    )

    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Listening port (default: {DEFAULT_PORT})",
    )

    parser.add_argument(
        "--inventory",
        type=Path,
        default=INVENTORY_FILE,
        help=(
            "Path to wakelab-master-inventory.json "
            f"(default: {INVENTORY_FILE})"
        ),
    )

    return parser.parse_args()


def main() -> int:
    """Start the API server."""
    global STORE

    arguments = parse_arguments()

    if arguments.port < 1 or arguments.port > 65535:
        print(
            "ERROR: Port must be between 1 and 65535",
            file=sys.stderr,
        )
        return 1

    STORE = InventoryStore(arguments.inventory)

    try:
        server = WakeLabHTTPServer(
            (arguments.host, arguments.port),
            WakeLabAPIHandler,
        )
    except OSError as exc:
        print(
            f"ERROR: Unable to listen on "
            f"{arguments.host}:{arguments.port}: {exc}",
            file=sys.stderr,
        )
        return 1

    stop_event = threading.Event()

    def request_shutdown(
        signum: int,
        frame: Any,
    ) -> None:
        """Stop the server after SIGINT or SIGTERM."""
        del frame

        if stop_event.is_set():
            return

        stop_event.set()

        print()
        print(f"Received signal {signum}; stopping WakeLab API...")

        threading.Thread(
            target=server.shutdown,
            daemon=True,
        ).start()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)

    status = STORE.status()

    print("========================================")
    print("WakeLab API")
    print("========================================")
    print()
    print(f"Version            : {VERSION}")
    print(f"Inventory          : {arguments.inventory}")
    print(f"Inventory status   : {status['status']}")
    print(f"Devices loaded     : {status['device_count']}")
    print(f"Listening address  : {arguments.host}")
    print(f"Listening port     : {arguments.port}")
    print()
    print(f"Local URL          : http://127.0.0.1:{arguments.port}/")
    print("Press Ctrl+C to stop.")
    print()

    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()

    print("WakeLab API stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
