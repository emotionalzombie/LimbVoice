"""Публикация команд воспроизведения с подтверждением от MQTT-брокера."""

import json
import logging
import time

import paho.mqtt.client as mqtt

from app.config import get_settings

logger = logging.getLogger(__name__)


def publish_play(
    device_ids: list[str], ann_id: str, audio_url: str, attempt_id: int,
) -> set[str]:
    """Вернуть ID бортов, для которых брокер подтвердил публикацию."""
    settings = get_settings()
    payload = json.dumps({
        "action": "play",
        "ann_id": ann_id,
        "attempt_id": attempt_id,
        "audio_url": audio_url,
        "priority": "normal",
        "expires_at": int(time.time()) + 900,
    })
    confirmed: set[str] = set()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, reconnect_on_failure=False)
    client.connect_timeout = 3.0
    try:
        client.connect(settings.mqtt_host, settings.mqtt_port, keepalive=10)
        client.loop_start()
        deadline = time.monotonic() + 3
        messages = {}
        for device_id in device_ids:
            if any(char in device_id for char in "/+#\0"):
                logger.warning("Invalid MQTT topic segment for device %r", device_id)
                continue
            message = client.publish(f"bus/{device_id}/cmd", payload, qos=1, retain=False)
            if message.rc == mqtt.MQTT_ERR_SUCCESS:
                messages[device_id] = message

        for device_id, message in messages.items():
            message.wait_for_publish(timeout=max(0, deadline - time.monotonic()))
            if message.is_published():
                confirmed.add(device_id)
    except (OSError, RuntimeError, ValueError):
        logger.warning("MQTT publication incomplete for %s", ann_id, exc_info=True)
    finally:
        client.disconnect()
        client.loop_stop()
    return confirmed
