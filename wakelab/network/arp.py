import re
import subprocess


MAC_PATTERN = re.compile(r"([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}")


def get_mac_for_ip(ip):
    try:
        result = subprocess.run(
            ["ip", "neigh", "show", ip],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2
        )

        match = MAC_PATTERN.search(result.stdout)

        if match:
            return match.group(0).upper()

    except Exception:
        return ""

    return ""
