"""
Configuration manager – persists settings in data/config.json
"""
import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "data", "config.json")

DEFAULTS = {
    "camera_ip": "192.168.1.45",
    "camera_port": 8080,
    "wifi_ssid": "",
    "fullscreen": True,
    "session_duration_minutes": 40,
    "iris_match_threshold": 0.38,   # Hamming distance threshold (lower = stricter)
    "excel_root": os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "data", "attendance"),
}


class Config:
    def __init__(self):
        self._data = dict(DEFAULTS)
        self._load()

    def _load(self):
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r") as f:
                    saved = json.load(f)
                self._data.update(saved)
            except Exception:
                pass

    def save(self):
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        with open(CONFIG_PATH, "w") as f:
            json.dump(self._data, f, indent=2)

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value
        self.save()

    @property
    def camera_url(self):
        ip   = self._data["camera_ip"]
        port = self._data["camera_port"]
        return f"http://{ip}:{port}/video"   # IP Webcam (Android) default stream URL

    @property
    def camera_ip(self):
        return self._data["camera_ip"]

    @property
    def session_minutes(self):
        return int(self._data["session_duration_minutes"])

    @property
    def iris_threshold(self):
        return float(self._data["iris_match_threshold"])

    @property
    def excel_root(self):
        return self._data["excel_root"]
