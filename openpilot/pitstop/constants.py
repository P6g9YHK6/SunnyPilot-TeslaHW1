import os

from openpilot.common.hardware import PC
from openpilot.common.hardware.hw import Paths

HOST = "0.0.0.0"
PORT = 8080
EXTERNAL_PORT = 80  # iptables redirects :80 → :PORT
CONNMAN_DNS_PORT = 8053  # answers the Tesla's connectivity-check lookup, see connman.py (5353 is avahi's)

# the device's own hotspot, TETHERING_IP_ADDRESS in system/ui/lib/wifi_manager.py
HOTSPOT_IP = "192.168.43.1"
HOTSPOT_SUBNET = "192.168.43.0/24"
# what the Default button of the gateway editor sets: out of the usual home and office ranges
DEFAULT_GATEWAY = "100.65.0.1"

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
PITSTOP_DATA_DIR = "/data/pitstop"
BACKUP_DIR_NAME = "backups"

# same path as the device UI and manager.py
PREBUILT_PATH = os.path.join(Paths.comma_home(), "prebuilt") if PC else "/data/openpilot/prebuilt"
