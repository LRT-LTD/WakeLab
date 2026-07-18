# Security policy

## Reporting a vulnerability

Report suspected vulnerabilities privately through the official repository's
private security-reporting mechanism when it becomes available. If the
official project publishes another private security contact, use only the
contact listed in that official channel. Do not open a public issue containing
an unpatched vulnerability, exploit details, credentials, complete inventories,
or unnecessary network identifiers.

Include the affected version, impact, reproduction steps, and the minimum
sanitized diagnostic information needed to investigate. The project will add
specific response targets when its public reporting channel is established.

## Obtaining and verifying WakeLab

Obtain WakeLab from the official project repository or release channels. An
official release should provide published SHA-256 checksums and should be
cryptographically signed. Verify available checksums and signatures before
installation. The commands and the current implementation status are described
in `docs/RELEASE-VERIFICATION.md`.

The release-signing infrastructure and official public-key distribution are
planned; they are not implemented in this source export. Until they exist, a
file cannot be treated as signed merely because it is labelled official.

Modified or third-party builds are not official WakeLab releases unless the
WakeLab project explicitly identifies them as such. GPL-3.0 permits copying,
modification, and redistribution under its terms; the license itself does not
prevent malware, malicious forks, impersonation, or unsafe modifications.

See `docs/SECURITY.md` for deployment guidance and `docs/BRANDING.md` for
official-release identification guidance.
