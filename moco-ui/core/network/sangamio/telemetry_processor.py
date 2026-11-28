"""Queue and decode SangamIO UDP datagrams away from the command path."""

import logging
import threading
from collections import deque

from PyQt5.QtCore import QThread, pyqtSignal

from core.settings.model import DEFAULT_SETTINGS
from proto import sangamio_pb2

logger = logging.getLogger(__name__)


class TelemetryProcessor(QThread):
    sensor_data_received = pyqtSignal(dict)

    def __init__(self, host: str, parent=None, settings_manager=None):
        super().__init__(parent)
        self.host = host
        self._running = True
        self._condition = threading.Condition()
        self._settings = settings_manager
        self._setting_values = (
            {
                "telemetry_queue_limit": settings_manager.get("telemetry_queue_limit"),
                "telemetry_batch_size": settings_manager.get("telemetry_batch_size"),
                "telemetry_max_message_bytes": settings_manager.get(
                    "telemetry_max_message_bytes"
                ),
            }
            if settings_manager is not None
            else {
                "telemetry_queue_limit": DEFAULT_SETTINGS.telemetry_queue_limit,
                "telemetry_batch_size": DEFAULT_SETTINGS.telemetry_batch_size,
                "telemetry_max_message_bytes": DEFAULT_SETTINGS.telemetry_max_message_bytes,
            }
        )
        self._datagrams = deque(maxlen=self._setting_values["telemetry_queue_limit"])
        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._on_setting_changed)
        self.dropped_datagrams = 0
        self._datagram_count = 0

    def _on_setting_changed(self, key, value):
        if key not in self._setting_values:
            return
        self._setting_values[key] = value
        if key == "telemetry_queue_limit":
            with self._condition:
                self._datagrams = deque(self._datagrams, maxlen=value)

    def enqueue_datagram(self, data: bytes):
        with self._condition:
            if not self._running:
                return
            if len(self._datagrams) == self._datagrams.maxlen:
                self.dropped_datagrams += 1
            self._datagrams.append(data)
            self._condition.notify()

    def run(self):
        try:
            while True:
                with self._condition:
                    while self._running and not self._datagrams:
                        self._condition.wait()
                    if not self._running:
                        break
                    batch_size = min(
                        self._setting_values["telemetry_batch_size"],
                        len(self._datagrams),
                    )
                    batch = [self._datagrams.popleft() for _ in range(batch_size)]
                for packet in batch:
                    self.process_datagram(packet)
        except Exception:
            logger.exception("Telemetry processor failed for %s", self.host)
        finally:
            logger.debug(
                "Telemetry processor finished with %d decoded datagram(s) from %s",
                self._datagram_count,
                self.host,
            )

    def process_datagram(self, data: bytes):
        self._datagram_count += 1
        try:
            message = self._parse_message(data)
            if message is not None:
                self._process_message(message)
        except Exception:
            logger.exception("Could not decode telemetry from %s", self.host)

    def _parse_message(self, data: bytes):
        if len(data) < 4:
            logger.warning(
                "UDP packet too short from %s: %d bytes", self.host, len(data)
            )
            return None
        length = int.from_bytes(data[:4], "big")
        if (
            length > self._setting_values["telemetry_max_message_bytes"]
            or len(data) != length + 4
        ):
            logger.warning(
                "Invalid UDP packet length from %s: prefix=%d packet=%d",
                self.host,
                length,
                len(data),
            )
            return None
        message = sangamio_pb2.Message()
        message.ParseFromString(data[4:])
        return message

    def _process_message(self, message):
        if not message.topic.startswith("sensors/") or not message.HasField(
            "sensor_group"
        ):
            return
        if message.topic == "sensors/lidar":
            return
        group = message.sensor_group
        data = {
            key: self._extract_value(value)
            for key, value in group.values.items()
            if value.WhichOneof("value") != "pointcloud_val"
        }
        data["_group_id"] = group.group_id
        data["_timestamp_us"] = group.timestamp_us
        self.sensor_data_received.emit(data)

    def _extract_value(self, value):
        which = value.WhichOneof("value")
        fields = {
            "bool_val": "bool_val",
            "u32_val": "u32_val",
            "u64_val": "u64_val",
            "i32_val": "i32_val",
            "i64_val": "i64_val",
            "f32_val": "f32_val",
            "f64_val": "f64_val",
            "string_val": "string_val",
            "bytes_val": "bytes_val",
        }
        if which in fields:
            return getattr(value, fields[which])
        if which == "vector3_val":
            vector = value.vector3_val
            return [vector.x, vector.y, vector.z]
        return None

    def request_stop(self):
        with self._condition:
            self._running = False
            self._datagrams.clear()
            self._condition.notify_all()

    def stop(self):
        self.request_stop()
        self.wait()
