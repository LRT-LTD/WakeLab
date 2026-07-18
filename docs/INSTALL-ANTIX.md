# antiX installation

antiX is a first-class WakeLab platform. Install Python 3, venv support,
iputils-ping, iproute2, and nbtscan using the Debian commands in
`INSTALL-DEBIAN.md`, then follow its virtual-environment, configuration, and
initialization steps.

WakeLab requires no systemd unit. Prefer foreground startup for initial
validation:

```sh
. .venv/bin/activate
scripts/run-wol
```

Run `scripts/run-api` in a second terminal with the same environment. For
persistent startup, create two runit service directories whose `run` scripts
change to the WakeLab directory and execute `.venv/bin/python app.py` and
`.venv/bin/python api/app.py`. Alternatively, a locally reviewed SysVinit
script may start and stop those two foreground processes. Run both as a
dedicated unprivileged account, use absolute installation paths in supervisor
scripts, and keep `config.json` and runtime data writable only by that account.
Do not use or require systemd on antiX.
