"""
MQTT-издатель команд на бортовые модули.
TODO: connection pool, TLS, аутентификация.
"""

import json
import logging
import time

import paho.mqtt.client as mqtt

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def _get_client() -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(settings.mqtt_host, settings.mqtt_port, keepalive=10)
    return client


def publish_play(
    device_id: str,
    ann_id: str,
    audio_url: str,
    priority: str = "normal",
    expires_in_sec: int = 900,
) -> None:
    payload = {
        "action": "play",
        "ann_id": ann_id,
        "audio_url": audio_url,
        "priority": priority,
        "expires_at": int(time.time()) + expires_in_sec,
    }
    topic = f"bus/{device_id}/cmd"
    try:
        client = _get_client()
        client.publish(topic, json.dumps(payload), qos=1)
        client.disconnect()
        logger.info("MQTT published to %s: ann=%s", topic, ann_id)
    except Exception as exc:
        logger.error("MQTT publish failed: %s", exc)


def publish_play_route(
    route_id: str,
    ann_id: str,
    audio_url: str,
    priority: str = "normal",
    expires_in_sec: int = 900,
) -> None:
    """Опубликовать команду в топик всего маршрута."""
    payload = {
        "action": "play",
        "ann_id": ann_id,
        "audio_url": audio_url,
        "priority": priority,
        "expires_at": int(time.time()) + expires_in_sec,
    }
    topic = f"route/{route_id}/cmd"
    try:
        client = _get_client()
        client.publish(topic, json.dumps(payload), qos=1)
        client.disconnect()
    except Exception as exc:
        logger.error("MQTT route publish failed: %s", exc)
