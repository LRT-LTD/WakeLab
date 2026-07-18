import re
import socket
import subprocess

NB_CACHE = {}

HOST_RE = re.compile(r"NetBIOS Name Table for Host (\d+\.\d+\.\d+\.\d+):")
NAME_RE = re.compile(r"^\s*([A-Za-z0-9._-]+)\s+<00>\s+UNIQUE\s*$")


def populate_nb_cache(subnet):
    global NB_CACHE

    NB_CACHE = {}

    try:
        result = subprocess.run(
            ["nbtscan", "-v", subnet],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=30,
        )

        current_ip = None

        for line in result.stdout.splitlines():
            host_match = HOST_RE.search(line)
            if host_match:
                current_ip = host_match.group(1)
                continue

            name_match = NAME_RE.match(line)
            if name_match and current_ip:
                name = name_match.group(1).strip()

                if name and not name.startswith("__MSBROWSE__"):
                    NB_CACHE[current_ip] = name

    except Exception:
        pass


def resolve_hostname(ip):
    try:
        hostname = socket.gethostbyaddr(ip)[0].strip()
        if hostname and hostname != ip:
            return hostname
    except Exception:
        pass

    return NB_CACHE.get(ip, "")
