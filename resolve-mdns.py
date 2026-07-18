#!/usr/bin/env python3

"""
WHAT THIS SCRIPT DOES

Discovers mDNS/DNS-SD services on the local network and resolves:

  IP address
  Hostname
  Service instance name
  Service type
  Port

Creates:

  <data-dir>/scans/mdns-structured-latest.txt

Output format:

  IP|HOSTNAME|SERVICE NAME|SERVICE TYPE|PORT

The script:
  - listens for mDNS advertisements
  - resolves discovered services
  - removes duplicate records
  - sorts output by IP address

It does not change network settings.
It does not alter router DHCP.
"""

from __future__ import annotations

import ipaddress
import os
import socket
import sys
import time
from pathlib import Path
from threading import Lock

from zeroconf import (
    ServiceBrowser,
    ServiceListener,
    ServiceInfo,
    Zeroconf,
)

from wakelab.config.loader import get_data_dir, load_config


BASE_DIR = get_data_dir(load_config())
SCAN_DIR = BASE_DIR / "scans"
OUTPUT_FILE = SCAN_DIR / "mdns-structured-latest.txt"

DISCOVERY_SECONDS = 30

SERVICE_TYPES = [
    "_smb._tcp.local.",
    "_device-info._tcp.local.",
    "_http._tcp.local.",
    "_https._tcp.local.",
    "_ftp._tcp.local.",
    "_ssh._tcp.local.",
    "_workstation._tcp.local.",
    "_googlecast._tcp.local.",
    "_googlezone._tcp.local.",
    "_airplay._tcp.local.",
    "_raop._tcp.local.",
    "_home-assistant._tcp.local.",
    "_hap._tcp.local.",
    "_hue._tcp.local.",
    "_androidtvremote2._tcp.local.",
    "_adb._tcp.local.",
    "_spotify-connect._tcp.local.",
    "_teamviewer._tcp.local.",
    "_vhusb._tcp.local.",
    "_sane-port._tcp.local.",
    "_wd._tcp.local.",
    "_afpovertcp._tcp.local.",
    "_daap._tcp.local.",
    "_dacp._tcp.local.",
]


def clean_name(value: str | None) -> str:
    """Remove the trailing dot and surrounding whitespace."""
    return (value or "").strip().rstrip(".")


def service_instance_name(full_name: str, service_type: str) -> str:
    """Remove the service-type suffix from a full DNS-SD name."""
    suffix = "." + service_type.rstrip(".")

    if full_name.endswith(suffix):
        return full_name[: -len(suffix)]

    return full_name


def resolve_addresses(info: ServiceInfo) -> list[str]:
    """Return valid IPv4 and IPv6 addresses from a service record."""
    resolved: list[str] = []

    for raw_address in info.addresses:
        try:
            if len(raw_address) == 4:
                address = socket.inet_ntop(socket.AF_INET, raw_address)
            elif len(raw_address) == 16:
                address = socket.inet_ntop(socket.AF_INET6, raw_address)
            else:
                continue

            ipaddress.ip_address(address)
            resolved.append(address)

        except (OSError, ValueError):
            continue

    return resolved


class WakeLabListener(ServiceListener):
    """Collect and resolve services announced through mDNS."""

    def __init__(self, zeroconf: Zeroconf) -> None:
        self.zeroconf = zeroconf
        self.records: set[tuple[str, str, str, str, int]] = set()
        self.lock = Lock()

    def add_service(
        self,
        zeroconf: Zeroconf,
        service_type: str,
        name: str,
    ) -> None:
        self._resolve_service(service_type, name)

    def update_service(
        self,
        zeroconf: Zeroconf,
        service_type: str,
        name: str,
    ) -> None:
        self._resolve_service(service_type, name)

    def remove_service(
        self,
        zeroconf: Zeroconf,
        service_type: str,
        name: str,
    ) -> None:
        return

    def _resolve_service(self, service_type: str, name: str) -> None:
        info = self.zeroconf.get_service_info(
            service_type,
            name,
            timeout=3000,
        )

        if info is None:
            return

        hostname = clean_name(info.server)
        instance = clean_name(service_instance_name(name, service_type))
        clean_type = clean_name(service_type)
        port = int(info.port or 0)

        addresses = resolve_addresses(info)

        if not addresses:
            return

        with self.lock:
            for address in addresses:
                self.records.add(
                    (
                        address,
                        hostname or "-",
                        instance or "-",
                        clean_type or "-",
                        port,
                    )
                )


def sort_key(
    record: tuple[str, str, str, str, int],
) -> tuple[int, int, str, str]:
    """Sort IPv4 before IPv6, then numerically by address."""
    address, hostname, instance, _, _ = record
    parsed = ipaddress.ip_address(address)

    return (
        parsed.version,
        int(parsed),
        hostname.lower(),
        instance.lower(),
    )


def main() -> int:
    SCAN_DIR.mkdir(parents=True, exist_ok=True)

    zeroconf = Zeroconf()
    listener = WakeLabListener(zeroconf)
    browsers: list[ServiceBrowser] = []

    print(f"Discovering mDNS services for {DISCOVERY_SECONDS} seconds...")
    print()

    try:
        for service_type in SERVICE_TYPES:
            browsers.append(
                ServiceBrowser(
                    zeroconf,
                    service_type,
                    listener,
                )
            )

        time.sleep(DISCOVERY_SECONDS)

    except KeyboardInterrupt:
        print()
        print("Discovery interrupted by user.")

    finally:
        for browser in browsers:
            browser.cancel()

        zeroconf.close()

    records = sorted(listener.records, key=sort_key)

    temporary = OUTPUT_FILE.with_name(OUTPUT_FILE.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as output:
        for address, hostname, instance, service_type, port in records:
            line = (
                f"{address}|"
                f"{hostname}|"
                f"{instance}|"
                f"{service_type}|"
                f"{port}"
            )

            output.write(line + "\n")
            print(line)

    os.replace(temporary, OUTPUT_FILE)

    print()
    print(f"Resolved mDNS records: {len(records)}")
    print(f"Results written to: {OUTPUT_FILE}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
