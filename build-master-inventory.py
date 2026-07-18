#!/usr/bin/env python3

"""
WHAT THIS SCRIPT DOES

Reads existing WakeLab discovery files:

  <data-dir>/scans/lan-scan-latest.xml
  <data-dir>/scans/netbios-structured-latest.txt
  <data-dir>/scans/mdns-structured-latest.txt

Creates:

  <data-dir>/scans/wakelab-master-inventory.txt
  <data-dir>/scans/wakelab-master-inventory.csv
  <data-dir>/scans/wakelab-master-inventory.json

The script:

  - includes every live Nmap host exactly once
  - merges MAC address and vendor information
  - merges NetBIOS names
  - merges resolved mDNS hostnames
  - collects mDNS services per IP address
  - chooses the best available display hostname
  - sorts devices numerically by IP address

It does not perform a network scan.
It does not modify network settings.
It does not alter router DHCP.
"""

from __future__ import annotations

import csv
import ipaddress
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any

from wakelab.config.loader import get_data_dir, load_config


BASE_DIR = get_data_dir(load_config())
SCAN_DIR = BASE_DIR / "scans"

NMAP_XML = SCAN_DIR / "lan-scan-latest.xml"
NETBIOS_FILE = SCAN_DIR / "netbios-structured-latest.txt"
MDNS_FILE = SCAN_DIR / "mdns-structured-latest.txt"

OUTPUT_TEXT = SCAN_DIR / "wakelab-master-inventory.txt"
OUTPUT_CSV = SCAN_DIR / "wakelab-master-inventory.csv"
OUTPUT_JSON = SCAN_DIR / "wakelab-master-inventory.json"


def atomic_write_text(path: Path, value: str) -> None:
    """Replace a text output only after its complete content is written."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(value, encoding="utf-8")
    os.replace(temporary, path)


SERVICE_LABELS = {
    "_smb._tcp.local": "SMB",
    "_device-info._tcp.local": "Device Info",
    "_http._tcp.local": "HTTP",
    "_https._tcp.local": "HTTPS",
    "_ftp._tcp.local": "FTP",
    "_ssh._tcp.local": "SSH",
    "_workstation._tcp.local": "Workstation",
    "_googlecast._tcp.local": "Google Cast",
    "_googlezone._tcp.local": "Google Zone",
    "_airplay._tcp.local": "AirPlay",
    "_raop._tcp.local": "AirPlay Audio",
    "_home-assistant._tcp.local": "Home Assistant",
    "_hap._tcp.local": "HomeKit",
    "_hue._tcp.local": "Philips Hue",
    "_androidtvremote2._tcp.local": "Android TV",
    "_adb._tcp.local": "ADB",
    "_spotify-connect._tcp.local": "Spotify Connect",
    "_teamviewer._tcp.local": "TeamViewer",
    "_vhusb._tcp.local": "VirtualHere",
    "_sane-port._tcp.local": "SANE Scanner",
    "_wd._tcp.local": "WD Service",
    "_afpovertcp._tcp.local": "AFP",
    "_daap._tcp.local": "DAAP",
    "_dacp._tcp.local": "DACP",
}


def clean(value: str | None) -> str:
    """Return a safely stripped string."""
    return (value or "").strip()


def strip_local(hostname: str) -> str:
    """Remove a trailing .local suffix from an mDNS hostname."""
    value = clean(hostname)

    if value.lower().endswith(".local"):
        value = value[:-6]

    return value.rstrip(".")


def valid_ipv4(value: str) -> bool:
    """Return True when value is a valid IPv4 address."""
    try:
        return ipaddress.ip_address(value).version == 4
    except ValueError:
        return False


def looks_like_uuid(value: str) -> bool:
    """Detect UUID-style or opaque hexadecimal hostnames."""
    candidate = strip_local(value)

    patterns = (
        r"^[0-9a-f]{32}$",
        r"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$",
        r"^[0-9a-f]{36,}$",
        r"^[0-9a-f]{16,}-hap$",
    )

    return any(
        re.fullmatch(pattern, candidate, flags=re.IGNORECASE)
        for pattern in patterns
    )


def looks_like_ip_hostname(value: str) -> bool:
    """Detect hostnames such as 192-168-0-128."""
    candidate = strip_local(value)

    return bool(
        re.fullmatch(
            r"\d{1,3}-\d{1,3}-\d{1,3}-\d{1,3}",
            candidate,
        )
    )


def hostname_quality(value: str) -> int:
    """
    Score mDNS hostname quality.

    Higher scores are preferred.
    """
    candidate = strip_local(value)

    if not candidate:
        return -100

    lowered = candidate.lower()

    if lowered in {"none", "localhost", "linux"}:
        return -50

    if looks_like_uuid(candidate):
        return -20

    if looks_like_ip_hostname(candidate):
        return -10

    if lowered.startswith("android-"):
        return 20

    if candidate.lower().startswith("antix-"):
        return 80

    if any(
        word in lowered
        for word in (
            "debian",
            "raspberry",
            "diskstation",
            "slimstation",
            "ranger",
            "lrt-",
            "hp-",
        )
    ):
        return 100

    return 50


def service_instance_to_name(
    service_instance: str,
    service_type: str,
) -> str:
    """
    Extract a possible human-friendly device name from an mDNS
    service instance.
    """
    instance = clean(service_instance)
    service = clean(service_type)

    suffix = "." + service.rstrip(".")

    if instance.endswith(suffix):
        instance = instance[: -len(suffix)]

    instance = instance.strip()

    ignored_prefixes = (
        "iTunes_Ctrl_",
        "VirtualHere USB Sharing",
        "SpotifyConnect",
        "Home-",
        "Home",
        "0.",
    )

    if not instance:
        return ""

    if instance.startswith(ignored_prefixes):
        return ""

    if service == "_googlecast._tcp.local":
        if instance.startswith("Google-Nest-Mini-"):
            return "Google-Nest-Mini"

        if instance.startswith("Google-Home-"):
            return "Google-Home"

        if instance.startswith("BRAVIA-4K-GB-"):
            return "BRAVIA-4K-GB"

    if service == "_androidtvremote2._tcp.local":
        return instance

    if service == "_hue._tcp.local":
        return instance

    if service == "_device-info._tcp.local":
        return instance

    if service == "_smb._tcp.local":
        return instance

    if service == "_workstation._tcp.local":
        instance = re.sub(r"\s+\[[0-9A-Fa-f:]+\]$", "", instance)
        return instance

    return ""


def load_nmap(path: Path) -> dict[str, dict[str, Any]]:
    """Load all live IPv4 hosts from Nmap XML."""
    tree = ET.parse(path)
    root = tree.getroot()

    devices: dict[str, dict[str, Any]] = {}

    for host_element in root.findall("host"):
        status = host_element.find("status")

        if status is None or status.get("state") != "up":
            continue

        ipv4 = ""
        mac = "-"
        vendor = "-"

        for address in host_element.findall("address"):
            address_type = clean(address.get("addrtype"))
            address_value = clean(address.get("addr"))

            if address_type == "ipv4" and valid_ipv4(address_value):
                ipv4 = address_value

            elif address_type == "mac" and address_value:
                mac = address_value.upper()
                vendor = clean(address.get("vendor")) or "-"

        if not ipv4:
            continue

        devices[ipv4] = {
            "ip": ipv4,
            "preferred_name": "-",
            "netbios_name": "-",
            "mdns_name": "-",
            "mac": mac,
            "vendor": vendor,
            "services": [],
            "service_details": [],
            "name_source": "-",
        }

    return devices


def load_netbios(path: Path) -> dict[str, str]:
    """Load NetBIOS names from pipe-delimited nbtscan output."""
    names: dict[str, str] = {}

    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            line = raw_line.rstrip("\r\n")

            if not line:
                continue

            fields = line.split("|")

            if len(fields) < 5:
                print(
                    f"WARNING: Skipping malformed NetBIOS line "
                    f"{line_number}",
                    file=sys.stderr,
                )
                continue

            ip_address = clean(fields[0])
            primary = clean(fields[1])
            alternate = clean(fields[3])

            if not valid_ipv4(ip_address):
                continue

            if primary:
                names[ip_address] = primary

            elif alternate and alternate != "<unknown>":
                names[ip_address] = alternate

    return names


def load_mdns(
    path: Path,
) -> tuple[
    dict[str, list[str]],
    dict[str, set[str]],
    dict[str, list[dict[str, Any]]],
    dict[str, list[str]],
]:
    """
    Load resolved mDNS records.

    Returns:
      hostnames by IP
      service labels by IP
      detailed service records by IP
      candidate friendly names derived from service instances
    """
    hostnames: dict[str, list[str]] = defaultdict(list)
    services: dict[str, set[str]] = defaultdict(set)
    service_details: dict[str, list[dict[str, Any]]] = defaultdict(list)
    instance_names: dict[str, list[str]] = defaultdict(list)

    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            line = raw_line.rstrip("\r\n")

            if not line:
                continue

            fields = line.split("|")

            if len(fields) < 5:
                print(
                    f"WARNING: Skipping malformed mDNS line "
                    f"{line_number}",
                    file=sys.stderr,
                )
                continue

            ip_address = clean(fields[0])
            hostname = clean(fields[1])
            service_instance = clean(fields[2])
            service_type = clean(fields[3])
            port_text = clean(fields[4])

            if not valid_ipv4(ip_address):
                continue

            try:
                port = int(port_text)
            except ValueError:
                port = 0

            if hostname and hostname not in hostnames[ip_address]:
                hostnames[ip_address].append(hostname)

            service_label = SERVICE_LABELS.get(
                service_type,
                service_type,
            )

            services[ip_address].add(service_label)

            service_details[ip_address].append(
                {
                    "instance": service_instance,
                    "type": service_type,
                    "label": service_label,
                    "port": port,
                }
            )

            derived_name = service_instance_to_name(
                service_instance,
                service_type,
            )

            if (
                derived_name
                and derived_name not in instance_names[ip_address]
            ):
                instance_names[ip_address].append(derived_name)

    return hostnames, services, service_details, instance_names


def choose_mdns_name(
    hostnames: list[str],
    instance_names: list[str],
) -> str:
    """Choose the best useful name from mDNS data."""
    candidates: list[tuple[int, str]] = []

    for hostname in hostnames:
        plain = strip_local(hostname)
        candidates.append((hostname_quality(plain), plain))

    for instance_name in instance_names:
        candidates.append((90, strip_local(instance_name)))

    candidates = [
        (score, value)
        for score, value in candidates
        if value and score >= 0
    ]

    if not candidates:
        return "-"

    candidates.sort(
        key=lambda item: (
            item[0],
            len(item[1]),
            item[1].lower(),
        ),
        reverse=True,
    )

    return candidates[0][1]


def merge_inventory() -> list[dict[str, Any]]:
    """Merge all discovery sources into one record per live Nmap host."""
    required_files = (NMAP_XML, NETBIOS_FILE, MDNS_FILE)

    missing_files = [
        str(path)
        for path in required_files
        if not path.is_file()
    ]

    if missing_files:
        print("ERROR: Required input files are missing:", file=sys.stderr)

        for missing_file in missing_files:
            print(f"  {missing_file}", file=sys.stderr)

        raise SystemExit(1)

    devices = load_nmap(NMAP_XML)
    netbios_names = load_netbios(NETBIOS_FILE)

    (
        mdns_hostnames,
        mdns_services,
        mdns_service_details,
        mdns_instance_names,
    ) = load_mdns(MDNS_FILE)

    for ip_address, device in devices.items():
        netbios_name = netbios_names.get(ip_address, "-")

        mdns_name = choose_mdns_name(
            mdns_hostnames.get(ip_address, []),
            mdns_instance_names.get(ip_address, []),
        )

        if netbios_name != "-":
            preferred_name = netbios_name
            name_source = "NetBIOS"

        elif mdns_name != "-":
            preferred_name = mdns_name
            name_source = "mDNS"

        else:
            preferred_name = "-"
            name_source = "-"

        device["preferred_name"] = preferred_name
        device["netbios_name"] = netbios_name
        device["mdns_name"] = mdns_name
        device["name_source"] = name_source
        device["services"] = sorted(
            mdns_services.get(ip_address, set()),
            key=str.casefold,
        )
        device["service_details"] = sorted(
            mdns_service_details.get(ip_address, []),
            key=lambda item: (
                str(item["label"]).casefold(),
                int(item["port"]),
                str(item["instance"]).casefold(),
            ),
        )

    return sorted(
        devices.values(),
        key=lambda device: ipaddress.ip_address(device["ip"]),
    )


def write_text(devices: list[dict[str, Any]]) -> None:
    """Write the human-readable inventory."""
    header = (
        f"{'IP ADDRESS':<15} "
        f"{'PREFERRED NAME':<25} "
        f"{'NETBIOS':<20} "
        f"{'MDNS':<24} "
        f"{'MAC ADDRESS':<18} "
        f"{'VENDOR':<40} "
        f"SERVICES"
    )

    separator = (
        f"{'-' * 15} "
        f"{'-' * 25} "
        f"{'-' * 20} "
        f"{'-' * 24} "
        f"{'-' * 18} "
        f"{'-' * 40} "
        f"{'-' * 40}"
    )

    lines = [header, separator]

    for device in devices:
        services = ", ".join(device["services"]) or "-"

        lines.append(
            f"{device['ip']:<15} "
            f"{device['preferred_name']:<25} "
            f"{device['netbios_name']:<20} "
            f"{device['mdns_name']:<24} "
            f"{device['mac']:<18} "
            f"{device['vendor']:<40} "
            f"{services}"
        )

    atomic_write_text(
        OUTPUT_TEXT,
        "\n".join(lines) + "\n",
    )


def write_csv(devices: list[dict[str, Any]]) -> None:
    """Write the CSV inventory."""
    temporary = OUTPUT_CSV.with_name(OUTPUT_CSV.name + ".tmp")
    with temporary.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as handle:
        writer = csv.writer(handle)

        writer.writerow(
            [
                "ip_address",
                "preferred_name",
                "name_source",
                "netbios_name",
                "mdns_name",
                "mac_address",
                "vendor",
                "services",
            ]
        )

        for device in devices:
            writer.writerow(
                [
                    device["ip"],
                    device["preferred_name"],
                    device["name_source"],
                    device["netbios_name"],
                    device["mdns_name"],
                    device["mac"],
                    device["vendor"],
                    "; ".join(device["services"]),
                ]
            )

    os.replace(temporary, OUTPUT_CSV)


def write_json(devices: list[dict[str, Any]]) -> None:
    """Write the complete JSON inventory."""
    payload = {
        "schema_version": 1,
        "device_count": len(devices),
        "devices": devices,
    }

    atomic_write_text(
        OUTPUT_JSON,
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
    )


def main() -> int:
    """Build all master inventory outputs."""
    SCAN_DIR.mkdir(parents=True, exist_ok=True)

    devices = merge_inventory()

    write_text(devices)
    write_csv(devices)
    write_json(devices)

    named_devices = sum(
        1
        for device in devices
        if device["preferred_name"] != "-"
    )

    netbios_devices = sum(
        1
        for device in devices
        if device["netbios_name"] != "-"
    )

    mdns_devices = sum(
        1
        for device in devices
        if device["mdns_name"] != "-"
    )

    devices_with_services = sum(
        1
        for device in devices
        if device["services"]
    )

    print("========================================")
    print("WakeLab Master Inventory Complete")
    print("========================================")
    print()
    print(f"Live devices             : {len(devices)}")
    print(f"Devices with names       : {named_devices}")
    print(f"Devices with NetBIOS     : {netbios_devices}")
    print(f"Devices with mDNS        : {mdns_devices}")
    print(f"Devices with services    : {devices_with_services}")
    print()
    print(f"Text inventory           : {OUTPUT_TEXT}")
    print(f"CSV inventory            : {OUTPUT_CSV}")
    print(f"JSON inventory           : {OUTPUT_JSON}")
    print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
