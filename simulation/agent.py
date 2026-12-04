"""Виртуальный борт для локальной демонстрации на macOS."""

import argparse
import json
import logging
from pathlib import Path
import signal
import sqlite3
import subprocess
from contextlib import closing
import tempfile
import time
from urllib.parse import quote, urlsplit

import httpx
import paho.mqtt.client as mqtt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device_id")
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--mqtt-host", default="127.0.0.1")
    parser.add_argument("--mqtt-port", type=int, default=1883)
    args = parser.parse_args()
    if not args.device_id or any(char in args.device_id for char in "/+#\0"):
        parser.error("Некорректный device_id")
    logging.basicConfig(level=logging.INFO)
    topic = f"bus/{args.device_id}/cmd"
    with (
        closing(sqlite3.connect(Path(__file__).with_name("db.sqlite3"), isolation_level=None)) as ledger,
        httpx.Client(base_url=args.api, timeout=10) as api,
    ):
        ledger.execute("""
            CREATE TABLE IF NOT EXISTS playback (
                device_id TEXT NOT NULL, api TEXT NOT NULL, ann_id TEXT NOT NULL,
                attempt_id INTEGER NOT NULL, status TEXT NOT NULL,
                PRIMARY KEY (device_id, api, ann_id, attempt_id)
            )
        """)
        def on_message(client, userdata, message):
            try:
                command = json.loads(message.payload)
                if command["action"] != "play" or command["expires_at"] <= time.time():
                    return
                ann_id = command["ann_id"]
                path = urlsplit(command["audio_url"]).path
                if not path.startswith("/media/") or not path.endswith(".wav"):
                    raise ValueError("Некорректная ссылка на WAV")
                attempt_id = command["attempt_id"]
                if type(attempt_id) is not int or attempt_id <= 0:
                    raise ValueError("Некорректная попытка воспроизведения")
                key = (args.device_id, args.api, ann_id, attempt_id)
                claimed = ledger.execute(
                    "INSERT OR IGNORE INTO playback VALUES (?, ?, ?, ?, 'started')", key,
                ).rowcount
                if claimed:
                    try:
                        audio = api.get(path).raise_for_status()
                        with tempfile.TemporaryDirectory() as directory:
                            wav = Path(directory) / "announcement.wav"
                            wav.write_bytes(audio.content)
                            subprocess.run(["afplay", str(wav)], check=True, timeout=60)
                        status = "played"
                    except (httpx.HTTPError, OSError, subprocess.SubprocessError):
                        logging.exception("Не удалось воспроизвести %s", ann_id)
                        status = "failed"
                    ledger.execute(
                        "UPDATE playback SET status = ? WHERE device_id = ? AND api = ? AND ann_id = ? AND attempt_id = ?",
                        (status, *key),
                    )
                else:
                    status = ledger.execute(
                        "SELECT status FROM playback WHERE device_id = ? AND api = ? AND ann_id = ? AND attempt_id = ?",
                        key,
                    ).fetchone()[0]
                    if status == "started":
                        return
                api.post(
                    f"/api/v1/announcements/{quote(ann_id, safe='')}/playback",
                    json={"device_id": args.device_id, "attempt_id": attempt_id, "status": status},
                ).raise_for_status()
                logging.info("%s: %s", ann_id, status)
            except (KeyError, TypeError, ValueError, httpx.HTTPError):
                logging.exception("Не удалось обработать команду")

        def on_connect(client, userdata, flags, reason, properties):
            if not reason.is_failure:
                client.subscribe(topic, qos=1)
                logging.info("Слушаю %s", topic)

        def set_status(status):
            try:
                device = quote(args.device_id, safe='')
                api.patch(f"/api/v1/devices/{device}/status", json={"status": status}).raise_for_status()
            except httpx.HTTPError:
                logging.exception("Не удалось установить состояние %s", status)

        def on_subscribe(client, userdata, mid, reasons, properties):
            if reasons and all(not reason.is_failure for reason in reasons):
                set_status("online")

        def on_disconnect(client, userdata, flags, reason, properties):
            set_status("offline")

        def stop(signum, frame):
            raise KeyboardInterrupt

        signal.signal(signal.SIGTERM, stop)
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.on_connect = on_connect
        client.on_message = on_message
        client.on_subscribe = on_subscribe
        client.on_disconnect = on_disconnect
        client.connect(args.mqtt_host, args.mqtt_port, keepalive=90)
        try:
            client.loop_forever()
        except KeyboardInterrupt:
            pass
        finally:
            client.disconnect()


if __name__ == "__main__":
    main()
