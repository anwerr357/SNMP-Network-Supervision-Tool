"""
Persistent settings — read/write a JSON file in the user's home directory.
"""

import json
import os

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".snmp_supervisor.json")

DEFAULTS: dict = {
    "subnet":           "192.168.1.0/24",
    "community":        "public",
    "port":             161,
    "snmp_timeout":     2,
    "refresh_interval": 30,
    "max_workers":      50,
    "output_dir":       os.path.expanduser("~"),
}


class Config:
    def __init__(self):
        self._data: dict = dict(DEFAULTS)
        self._load()

    def _load(self):
        if not os.path.isfile(CONFIG_PATH):
            return
        try:
            with open(CONFIG_PATH, encoding="utf-8") as fh:
                saved = json.load(fh)
            for key, val in saved.items():
                if key in DEFAULTS:
                    self._data[key] = val
        except Exception:
            pass

    def save(self):
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, indent=2)
        except Exception:
            pass

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        if key in DEFAULTS:
            self._data[key] = value

    def update(self, **kwargs):
        for k, v in kwargs.items():
            self.set(k, v)

    def __getitem__(self, key):
        return self._data[key]

    def __setitem__(self, key, value):
        self.set(key, value)
