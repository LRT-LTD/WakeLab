# Inventory

Inventory is generated runtime data and must never be committed. The API accepts a schema-versioned JSON document under the configured data directory. First run creates an empty device list. Nmap XML, NetBIOS, and mDNS inputs are optional private discovery artifacts used by `build-master-inventory.py`.
