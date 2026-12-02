"""Запустить виртуальные борта из локального реестра LimbVoice."""

import argparse
import logging
from pathlib import Path
import signal
import subprocess
import sys
import time

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--prefix", default="showcase-")
    parser.add_argument("--skip", action="append", default=[])
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    agent = Path(__file__).with_name("agent.py")
    children: dict[str, subprocess.Popen] = {}

    def stop(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    try:
        with httpx.Client(base_url=args.api, timeout=5) as api:
            while True:
                try:
                    registry = api.get("/api/v1/devices").raise_for_status().json()
                except httpx.HTTPError as exc:
                    logging.warning("Не удалось обновить реестр: %s", exc)
                else:
                    devices = {
                        item["device_id"] for item in registry["items"]
                        if item["device_id"].startswith(args.prefix) and item["device_id"] not in args.skip
                    }
                    for device, child in list(children.items()):
                        if device not in devices and child.poll() is None:
                            child.terminate()
                        if child.poll() is not None:
                            del children[device]
                    for device in sorted(devices - children.keys()):
                        logging.info("Запускаю виртуальный борт %s", device)
                        children[device] = subprocess.Popen(
                            [sys.executable, str(agent), device, "--api", args.api],
                        )
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        for child in children.values():
            if child.poll() is None:
                child.terminate()
        for child in children.values():
            child.wait()


if __name__ == "__main__":
    main()
