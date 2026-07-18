# Debian installation

Install the required operating-system packages:

```sh
sudo apt update
sudo apt install python3 python3-venv python3-pip iputils-ping iproute2 nbtscan
```

Nmap is optional and is used only when generating inventory input explicitly.
From the WakeLab source directory:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
cp config.example.json config.json
scripts/check-config
scripts/init-runtime
```

Edit `config.json` before enabling network features. With the virtual
environment active, run `scripts/run-wol` and `scripts/run-api` in separate
foreground terminals first. Those scripts deliberately do not install or
register a service.

LAN exposure is opt-in. Review `SECURITY.md` and `PORTS.md` before changing the loopback bind.
