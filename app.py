from flask import Flask, render_template, request

from eventlog import get_recent_events, init_db, log_event
from pingcheck import ping_host
from wakelab.config.loader import derive_broadcast, load_config, validate_config
from wakelab.network.cache import get_latest_scan
from wakelab.network.scanner import run_live_scan
from wakelab.version import VERSION
from wol import send_magic_packet


config = load_config()
config["app_version"] = VERSION
config["default_broadcast"] = derive_broadcast(config) or ""
app = Flask(__name__)


def render_dashboard(result=None):
    init_db()
    return render_template(
        "dashboard.html",
        config=config,
        events=get_recent_events(10),
        result=result,
        latest_scan=get_latest_scan(),
    )


@app.route("/")
def dashboard():
    return render_dashboard()


@app.route("/ping", methods=["POST"])
def ping():
    ip = request.form.get("ip", "").strip()
    result = None

    if ip:
        result = ping_host(ip)
        status = "ONLINE" if result["online"] else "OFFLINE"
        log_event("PING", f"{ip} is {status}, response {result['response_ms']} ms")

    return render_dashboard(result=result)


@app.route("/wake", methods=["POST"])
def wake():
    mac = request.form.get("mac", "").strip()
    broadcast = request.form.get(
        "broadcast",
        derive_broadcast(config) or "",
    ).strip()
    port = request.form.get("port", str(config["default_wol_port"])).strip()

    try:
        result = send_magic_packet(mac, broadcast, port)
        log_event("WAKE", f"Magic Packet sent to {mac} via {broadcast}:{port}")
    except Exception as error:
        result = {"ok": False, "error": str(error)}
        log_event("ERROR", f"Wake failed for {mac}: {error}")

    return render_dashboard(result=result)


@app.route("/scan", methods=["POST"])
def scan():
    validate_config(config, require_network=True)
    result = run_live_scan()
    return render_dashboard(
        result={
            "ok": True,
            "type": "live_scan",
            "hosts_found": result["hosts_found"],
            "elapsed": result["elapsed"],
            "subnet": result["subnet"],
        }
    )


if __name__ == "__main__":
    app.run(
        host=config["listen_host"],
        port=int(config["app_port"]),
        debug=False,
    )
