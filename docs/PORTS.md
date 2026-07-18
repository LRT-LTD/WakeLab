# Ports

The read-only API and shell default to TCP 8080. The Wake-on-LAN Flask application defaults to TCP 8088. Wake-on-LAN packets default to UDP port 9. All are configurable. Tests must use isolated ephemeral ports and must not interfere with existing services.
