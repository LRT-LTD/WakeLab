"""Load and validate local WakeLab configuration."""

from __future__ import annotations

import ipaddress
import json
import os
from pathlib import Path
from typing import Any

from wakelab.version import VERSION


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"


class ConfigError(ValueError):
    """Raised when WakeLab configuration is missing or invalid."""


def config_path() -> Path:
    """Return the configured local configuration path."""
    override = os.environ.get("WAKELAB_CONFIG", "").strip()
    return Path(override).expanduser() if override else DEFAULT_CONFIG_PATH


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load and validate configuration without scanning the network."""
    selected = path or config_path()

    try:
        with selected.open("r", encoding="utf-8") as handle:
            config = json.load(handle)
    except FileNotFoundError as exc:
        raise ConfigError(
            f"Configuration not found: {selected}. "
            "Copy config.example.json to config.json and edit it."
        ) from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Unable to load configuration: {exc}") from exc

    validate_config(config)
    config["app_version"] = VERSION
    return config


def validate_config(config: dict[str, Any], require_network: bool = False) -> None:
    """Validate safe process settings and optional network topology."""
    if not isinstance(config, dict):
        raise ConfigError("Configuration root must be a JSON object")

    for key in ("api_port", "app_port", "default_wol_port"):
        value = config.get(key)
        if not isinstance(value, int) or not 1 <= value <= 65535:
            raise ConfigError(f"{key} must be an integer from 1 to 65535")

    threads = config.get("scan_threads", 64)
    if not isinstance(threads, int) or not 1 <= threads <= 512:
        raise ConfigError("scan_threads must be an integer from 1 to 512")

    for key in ("host_ip", "gateway_ip", "default_ping_ip", "default_broadcast"):
        value = config.get(key)
        if value not in (None, ""):
            try:
                ipaddress.ip_address(value)
            except ValueError as exc:
                raise ConfigError(f"{key} is not a valid IP address") from exc

    subnet = config.get("default_subnet")
    if subnet not in (None, ""):
        try:
            ipaddress.ip_network(subnet, strict=False)
        except ValueError as exc:
            raise ConfigError("default_subnet is not a valid network") from exc

    if require_network and not subnet:
        raise ConfigError(
            "default_subnet must be configured before a network scan"
        )


def get_data_dir(config: dict[str, Any]) -> Path:
    """Return the writable runtime-data directory."""
    override = os.environ.get("WAKELAB_DATA_DIR", "").strip()
    configured = config.get("data_dir")
    value = override or configured
    return Path(value).expanduser() if value else PROJECT_ROOT / "var"


def derive_broadcast(config: dict[str, Any]) -> str | None:
    """Return an explicit or subnet-derived IPv4 broadcast address."""
    explicit = config.get("default_broadcast")
    if explicit:
        return str(explicit)

    subnet = config.get("default_subnet")
    if not subnet:
        return None

    network = ipaddress.ip_network(subnet, strict=False)
    return str(network.broadcast_address) if network.version == 4 else None
