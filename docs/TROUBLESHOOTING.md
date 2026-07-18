# Troubleshooting

Run `scripts/check-config` first. Confirm the runtime user can write the configured data directory and that `ping`, `ip`, and `nbtscan` are available. An empty inventory is normal before discovery. If the embedded dashboard is unavailable, verify the configured application port and bind address.

Run both applications from an activated virtual environment so Flask and
zeroconf are available. A missing `config.json` is expected immediately after
cloning; copy the example and keep the completed local file untracked. If a
port is busy, choose unused local ports in `config.json` rather than stopping
an unrelated service. WakeLab does not run a scan during initialization or
startup.
