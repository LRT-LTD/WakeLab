#!/usr/bin/env python3
import re
import socket

def normalize_mac(mac):
    mac = mac.strip().replace("-", ":").lower()

    if not re.match(r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$", mac):
        raise ValueError("Invalid MAC address. Use AA:BB:CC:DD:EE:FF")

    return mac.replace(":", "")

def send_magic_packet(mac, broadcast=None, port=9):
    if not broadcast:
        raise ValueError("A configured broadcast address is required")

    mac_hex = normalize_mac(mac)
    packet = bytes.fromhex("ff" * 6 + mac_hex * 16)

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(packet, (broadcast, int(port)))

    return {
        "ok": True,
        "mac": mac,
        "broadcast": broadcast,
        "port": int(port)
    }
