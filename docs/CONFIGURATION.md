# Configuration

Copy `config.example.json` to `config.json`; the runtime file is ignored. Set your host, gateway, ping target, subnet, and optional broadcast locally. Broadcast can be derived from an IPv4 subnet. `WAKELAB_CONFIG` selects another configuration file and `WAKELAB_DATA_DIR` overrides runtime storage.

The example binds to loopback and has no scan subnet. `scripts/check-config` validates settings without scanning. Never publish your completed runtime configuration.

Process settings are `listen_host`, `api_port`, and `app_port`. Network settings
are `host_ip`, `gateway_ip`, `default_ping_ip`, `default_subnet`,
`default_broadcast`, and `default_wol_port`. Runtime settings include
`data_dir` and `inventory_file`; a null `data_dir` uses the local ignored
`var/` directory. Discovery feature flags and `scan_threads` affect only an
explicitly requested scan. Keep `default_subnet` null until scanning is
intentionally configured.
