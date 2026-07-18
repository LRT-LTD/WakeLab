from datetime import datetime

_latest_scan = None


def set_latest_scan(scan_result):
    global _latest_scan

    _latest_scan = {
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "result": scan_result
    }

    return _latest_scan


def get_latest_scan():
    return _latest_scan


def clear_latest_scan():
    global _latest_scan
    _latest_scan = None
