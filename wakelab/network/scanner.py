import ipaddress
import time

from eventlog import log_event
from wakelab.config.loader import load_config
from wakelab.network.arp import get_mac_for_ip
from wakelab.network.cache import get_latest_scan, set_latest_scan
from wakelab.network.hostname import populate_nb_cache, resolve_hostname
from wakelab.network.ping import ping_hosts
from wakelab.network.vendor import lookup_vendor


def get_scan_hosts():
    config = load_config()
    subnet = ipaddress.ip_network(
        config["default_subnet"],
        strict=False
    )

    return [str(ip) for ip in subnet.hosts()]


def enrich_hostnames(hosts):
    for host in hosts:
        host["hostname"] = resolve_hostname(host["ip"])
    return hosts


def enrich_mac_addresses(hosts):
    for host in hosts:
        host["mac"] = get_mac_for_ip(host["ip"])
    return hosts


def enrich_vendors(hosts):
    for host in hosts:
        host["vendor"] = lookup_vendor(host.get("mac", ""))
    return hosts


def run_live_scan():
    config = load_config()
    subnet = config["default_subnet"]
    workers = config.get("scan_threads", 64)
    resolve_names = config.get("resolve_hostnames", True)
    resolve_mac = config.get("resolve_mac", True)
    resolve_vendor = config.get("resolve_vendor", True)

    log_event("SCAN", f"Live scan started for {subnet}")

    if resolve_names:
        populate_nb_cache(subnet)

    start = time.perf_counter()

    results = ping_hosts(
        get_scan_hosts(),
        workers=workers
    )

    online_hosts = results["online"]

    if resolve_names:
        online_hosts = enrich_hostnames(online_hosts)

    if resolve_mac:
        online_hosts = enrich_mac_addresses(online_hosts)

    if resolve_vendor:
        online_hosts = enrich_vendors(online_hosts)

    elapsed_total = round(time.perf_counter() - start, 2)

    scan_result = {
        "version": config["app_version"],
        "subnet": subnet,
        "workers": workers,
        "resolve_hostnames": resolve_names,
        "resolve_mac": resolve_mac,
        "resolve_vendor": resolve_vendor,
        "hosts_found": len(online_hosts),
        "elapsed": elapsed_total,
        "online": online_hosts
    }

    set_latest_scan(scan_result)

    log_event(
        "SCAN",
        f"Live scan finished for {subnet}: {len(online_hosts)} hosts found in {elapsed_total} seconds"
    )

    return scan_result


if __name__ == "__main__":
    result = run_live_scan()
    latest = get_latest_scan()

    print("WakeLab Live Network Scan")
    print("Version:", result["version"])
    print("Subnet :", result["subnet"])
    print("Workers:", result["workers"])
    print("Names  :", result["resolve_hostnames"])
    print("MAC    :", result["resolve_mac"])
    print("Vendor :", result["resolve_vendor"])
    print()

    print("===== ONLINE HOSTS =====")
    for host in result["online"]:
        hostname = host.get("hostname", "")
        mac = host.get("mac", "")
        vendor = host.get("vendor", "")
        print(f'{host["ip"]:<16} {hostname:<30} {mac:<18} {vendor:<28} {host["response_ms"]:>7} ms')

    print()
    print("Hosts Found :", result["hosts_found"])
    print("Elapsed     :", result["elapsed"], "seconds")
    print("Cache Time  :", latest["updated_at"])
