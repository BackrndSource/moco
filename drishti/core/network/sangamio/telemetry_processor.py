"""Queue and decode SangamIO UDP datagrams away from the command path."""

import json
import logging
import threading
from collections import deque
from datetime import datetime

from PyQt5.QtCore import QThread, pyqtSignal

from proto import sangamio_pb2

logger = logging.getLogger(__name__)
MAX_PENDING_DATAGRAMS = 512
MAX_DATAGRAMS_PER_CYCLE = 32
MAX_PROTOBUF_MESSAGE_BYTES = 1024 * 1024


class TelemetryProcessor(QThread):
    sensor_data_received = pyqtSignal(dict)

    def __init__(self, host: str, log_raw_packets=False, parent=None):
        super().__init__(parent)
        self.host = host
        self.log_raw_packets = bool(log_raw_packets)
        self._running = True
        self._condition = threading.Condition()
        self._datagrams = deque(maxlen=MAX_PENDING_DATAGRAMS)
        self.dropped_datagrams = 0
        self._packet_count = self._sensor_log_count = self._datagram_count = 0
        self.raw_packet_file = self.sensor_data_file = None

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
            self._open_logs()
            while True:
                with self._condition:
                    while self._running and not self._datagrams:
                        self._condition.wait()
                    if not self._running:
                        break
                    batch_size = min(MAX_DATAGRAMS_PER_CYCLE, len(self._datagrams))
                    batch = [self._datagrams.popleft() for _ in range(batch_size)]
                for packet in batch:
                    self.process_datagram(packet)
        except Exception:
            logger.exception("Telemetry processor failed for %s", self.host)
        finally:
            self._close_logs()
            logger.info(
                "Decoded %d telemetry datagram(s) from %s",
                self._datagram_count,
                self.host,
            )

    def _open_logs(self):
        if not self.log_raw_packets:
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = self.host.replace(".", "_").replace(":", "_")
        self.raw_packet_file = open(f"raw_packets_{suffix}_{stamp}.log", "w")
        self.sensor_data_file = open(f"sensor_data_{suffix}_{stamp}.log", "w")

    def _close_logs(self):
        log_files = (
            ("raw_packet_file", self.raw_packet_file),
            ("sensor_data_file", self.sensor_data_file),
        )
        for name, file in log_files:
            if file is not None:
                try:
                    file.close()
                except OSError:
                    logger.exception("Could not close telemetry log for %s", self.host)
                setattr(self, name, None)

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
            logger.warning("UDP packet too short from %s: %d bytes", self.host, len(data))
            return None
        length = int.from_bytes(data[:4], "big")
        if length > MAX_PROTOBUF_MESSAGE_BYTES or len(data) != length + 4:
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
        if not message.topic.startswith("sensors/") or not message.HasField("sensor_group"):
            return
        if message.topic == "sensors/lidar":
            return
        group = message.sensor_group
        data = {
            key: self._extract_value(value)
            for key, value in group.values.items()
            if value.WhichOneof("value") != "pointcloud_val"
        }
        if self.raw_packet_file and data.get("raw_packet"):
            self._log_raw_packet(data["raw_packet"], group.timestamp_us)
        data["_group_id"] = group.group_id
        data["_timestamp_us"] = group.timestamp_us
        if self.sensor_data_file:
            self._log_sensor_data(data)
        self.sensor_data_received.emit(data)

    def _log_raw_packet(self, raw_packet: bytes, timestamp_us: int):
        try:
            hex_bytes = " ".join(f"{byte:02X}" for byte in raw_packet)
            self.raw_packet_file.write(f"{timestamp_us},{hex_bytes}\n")
            self._packet_count += 1
            if self._packet_count % 100 == 0:
                self.raw_packet_file.flush()
        except Exception:
            logger.exception("Failed to log raw telemetry from %s", self.host)

    def _log_sensor_data(self, data: dict):
        try:
            clean = {
                key: value
                for key, value in data.items()
                if key != "raw_packet" and not isinstance(value, bytes)
            }
            self.sensor_data_file.write(json.dumps(clean) + "\n")
            self._sensor_log_count += 1
            if self._sensor_log_count % 100 == 0:
                self.sensor_data_file.flush()
        except Exception:
            logger.exception("Failed to log sensor data from %s", self.host)

    def _extract_value(self, value):
        which = value.WhichOneof("value")
        fields = {
            "bool_val": "bool_val", "u32_val": "u32_val", "u64_val": "u64_val",
            "i32_val": "i32_val", "i64_val": "i64_val", "f32_val": "f32_val",
            "f64_val": "f64_val", "string_val": "string_val", "bytes_val": "bytes_val",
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
