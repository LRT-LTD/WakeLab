# Test plan

- Configuration example parses and uses privacy-safe defaults.
- Missing configuration gives an actionable error.
- Empty first-run database and inventory initialize without scanning.
- No scan starts automatically.
- Dashboard, inventory, and all six Tools sections load.
- API endpoint mappings and clipboard fallback remain present.
- Paths are portable and runtime data stays ignored.
- antiX operation requires no systemd service.
- Privacy scans contain no unexplained environment-specific values.
