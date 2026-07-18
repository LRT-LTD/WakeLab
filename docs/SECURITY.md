# Deployment security

WakeLab is intended for a trusted local environment. It does not provide authentication or TLS. The example binds to loopback; LAN exposure is an explicit operator decision. Do not expose WakeLab directly to the public internet. Restrict firewall access, protect local configuration and runtime data, and review reverse-proxy authentication before remote use.

Wake-on-LAN, ping, ARP neighbor inspection, NetBIOS, mDNS, and scanning reveal network information. Keep all outputs private. WakeLab never needs to change router DHCP.

Obtain release artifacts through the official project repository or release
channels and verify published checksums and signatures where available. See
`../SECURITY.md` for vulnerability reporting and
`RELEASE-VERIFICATION.md` for verification commands. GPL-3.0 governs the
source code but does not make third-party builds trustworthy or prevent
malicious modifications.
