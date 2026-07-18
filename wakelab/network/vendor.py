"""Optional, privacy-safe MAC vendor lookup support."""

# Public installations may populate this map from a separately maintained,
# appropriately licensed OUI dataset. WakeLab ships no observed device map.
OUI_MAP: dict[str, str] = {}


def lookup_vendor(mac):
    if not mac:
        return ""

    normalized = mac.upper().replace("-", ":")
    prefix = ":".join(normalized.split(":")[:3])
    return OUI_MAP.get(prefix, "")
