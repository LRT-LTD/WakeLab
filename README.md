# WakeLab

WakeLab is a lightweight, systemd-free-friendly Wake-on-LAN and live LAN operations dashboard. It combines a Flask Wake-on-LAN application with a read-only inventory API and Tools interface.

## Safety defaults

- Binds to loopback until the operator chooses LAN exposure.
- Ships with no configured subnet, gateway, host, broadcast, device inventory, or scan data.
- Never changes router DHCP.
- Performs scans only after an explicit user action and valid local configuration.

## Quick start

1. Install Python 3.10 or newer, venv support, `ping`, `ip`, and `nbtscan`.
2. Run `python3 -m venv .venv` and `. .venv/bin/activate`.
3. Run `python -m pip install -r requirements.txt`.
4. Copy `config.example.json` to the ignored `config.json`.
5. Edit the network fields for your own LAN.
6. Run `scripts/check-config`, then `scripts/init-runtime`.
7. With the virtual environment active, start `scripts/run-wol` and
   `scripts/run-api` in separate terminals.

See `docs/INSTALL-DEBIAN.md` or `docs/INSTALL-ANTIX.md` for platform details. Ports, exposure, and first-run behavior are documented under `docs/`.

## Project status

Current development release: DEV-0.2.2. Review `docs/SECURITY.md` before exposing WakeLab beyond a trusted host.

## License and release authenticity

WakeLab source code is licensed under the GNU General Public License version 3
(GPL-3.0). See `LICENSE` for the complete terms.

Before installing a published release, verify its SHA-256 checksums and, when
official signing infrastructure is available, its cryptographic signature.
See `docs/RELEASE-VERIFICATION.md` and `docs/BRANDING.md`. Modified builds and
third-party forks must not imply that they are official WakeLab releases.
