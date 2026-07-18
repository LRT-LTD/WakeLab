# Release verification

Release verification helps detect corrupted, incomplete, or substituted
artifacts. It does not prove that software is safe, and a checksum alone does
not establish who published a file.

## Current and planned status

This repository documents SHA-256 generation and verification now. Official
release artifacts should be accompanied by a `SHA256SUMS` file.

Cryptographic release signing, trusted signer-key management, publication of an
official public key or certificate, key rotation, and revocation procedures are
planned. They are not implemented in this source export. No unsigned artifact
should be described as cryptographically verified.

## Generate SHA-256 checksums

On Linux, run this from the directory containing the release artifacts:

```sh
sha256sum wakelab-release.tar.gz > SHA256SUMS
```

For multiple artifacts, list each explicit filename in the command. Review the
generated file before publication and publish it through the official release
channel.

## Verify on Linux

Place the artifact and official `SHA256SUMS` file in the same directory, then
run:

```sh
sha256sum --check SHA256SUMS
```

Proceed only when the expected artifact reports `OK` and the checksum file was
obtained from the official channel.

## Verify on Windows PowerShell

Calculate the artifact hash:

```powershell
Get-FileHash -Algorithm SHA256 .\wakelab-release.tar.gz
```

Compare the complete hexadecimal hash with the corresponding entry in the
official `SHA256SUMS` file. PowerShell comparison can also be performed
explicitly after copying the expected hash from that file:

```powershell
$actual = (Get-FileHash -Algorithm SHA256 .\wakelab-release.tar.gz).Hash
$expected = "PASTE_THE_OFFICIAL_SHA256_VALUE_HERE"
$actual -eq $expected
```

The result must be `True`. Obtain both the checksum file and any signing key
only through documented official channels.

## Planned signing workflow

The planned workflow is:

1. Build release artifacts from an approved release revision in a controlled
   environment.
2. Generate `SHA256SUMS` over the final artifacts.
3. Sign `SHA256SUMS` with the designated project release key, producing a
   detached signature such as `SHA256SUMS.asc`.
4. Publish artifacts, checksums, and the detached signature together.
5. Publish the verification key and fingerprint through an independent,
   documented official channel.
6. Verify the signature first, then verify each artifact against
   `SHA256SUMS`.

A possible future OpenPGP implementation would use commands such as:

```sh
gpg --armor --detach-sign SHA256SUMS
gpg --verify SHA256SUMS.asc SHA256SUMS
```

These commands describe the planned mechanism only. They do not establish an
official signer, key, fingerprint, or signed-release process today.
