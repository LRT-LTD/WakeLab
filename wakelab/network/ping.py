import concurrent.futures
import time

from pingcheck import ping_host


def ping_hosts(hosts, workers=64):
    online = []

    start = time.perf_counter()

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(ping_host, host): host
            for host in hosts
        }

        for future in concurrent.futures.as_completed(futures):
            try:
                result = future.result()

                if result["online"]:
                    online.append(result)

            except Exception:
                pass

    elapsed = round(time.perf_counter() - start, 2)

    online.sort(key=lambda item: tuple(map(int, item["ip"].split("."))))

    return {
        "online": online,
        "count": len(online),
        "elapsed": elapsed
    }
