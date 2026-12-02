"""Виртуальный борт для локальной демонстрации на macOS."""

import argparse
import json
import logging
from pathlib import Path
import subprocess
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
    completed = {}

    with httpx.Client(base_url=args.api, timeout=10) as api:
        def on_message(client, userdata, message):
            try:
                command = json.loads(message.payload)
                if command["action"] != "play" or command["expires_at"] <= time.time():
                    return
                ann_id = command["ann_id"]
                path = urlsplit(command["audio_url"]).path
                if not path.startswith("/media/") or not path.endswith(".wav"):
                    raise ValueError("Некорректная ссылка на WAV")
                if ann_id not in completed:
                    try:
                        audio = api.get(path).raise_for_status()
                        with tempfile.TemporaryDirectory() as directory:
                            wav = Path(directory) / "announcement.wav"
                            wav.write_bytes(audio.content)
                            subprocess.run(["afplay", str(wav)], check=True, timeout=60)
                        completed[ann_id] = "played"
                    except (httpx.HTTPError, OSError, subprocess.SubprocessError):
                        logging.exception("Не удалось воспроизвести %s", ann_id)
                        completed[ann_id] = "failed"
                api.post(
                    f"/api/v1/announcements/{quote(ann_id, safe='')}/playback",
                    json={"device_id": args.device_id, "status": completed[ann_id]},
                ).raise_for_status()
                logging.info("%s: %s", ann_id, completed[ann_id])
            except (KeyError, TypeError, ValueError, httpx.HTTPError):
                logging.exception("Не удалось обработать команду")

        def on_connect(client, userdata, flags, reason, properties):
            if not reason.is_failure:
                client.subscribe(topic, qos=1)
                logging.info("Слушаю %s", topic)

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.on_connect = on_connect
        client.on_message = on_message
        client.connect(args.mqtt_host, args.mqtt_port, keepalive=90)
        try:
            client.loop_forever()
        except KeyboardInterrupt:
            pass
        finally:
            client.disconnect()


if __name__ == "__main__":
    main()
