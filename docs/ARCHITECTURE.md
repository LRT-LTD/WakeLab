# Architecture

WakeLab has two foreground applications. `app.py` serves the Wake-on-LAN dashboard. `api/app.py` serves the shell, inventory view, Tools data, and read-only API. Their default ports are configurable.

Local `config.json` controls process and network settings. `wakelab/config/loader.py` validates it and resolves a writable data directory. Runtime databases, scans, logs, and generated inventories never belong in source control.

The event database initializes on demand. A missing inventory is a valid empty first-run condition. Scans remain explicit user actions. WakeLab does not change router DHCP and requires no systemd service.
