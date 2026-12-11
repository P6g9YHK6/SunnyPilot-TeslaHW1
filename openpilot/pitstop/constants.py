import os

from openpilot.common.hardware import PC
from openpilot.common.hardware.hw import Paths

HOST = "0.0.0.0"
PORT = 8080
EXTERNAL_PORT = 80  # iptables redirects :80 → :PORT

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
PITSTOP_DATA_DIR = "/data/pitstop"
BACKUP_DIR_NAME = "backups"

# same path as the device UI and manager.py
PREBUILT_PATH = os.path.join(Paths.comma_home(), "prebuilt") if PC else "/data/openpilot/prebuilt"
