#!/usr/bin/env python3
import platform
import subprocess
import time

def ping_host(ip, timeout=1):
    system = platform.system().lower()

    if system == "windows":
        cmd = ["ping", "-n", "1", "-w", str(timeout * 1000), ip]
    else:
        cmd = ["ping", "-c", "1", "-W", str(timeout), ip]

    start = time.time()

    result = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    elapsed_ms = round((time.time() - start) * 1000, 2)

    return {
        "ip": ip,
        "online": result.returncode == 0,
        "response_ms": elapsed_ms
    }
