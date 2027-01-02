"""Settings PitStop shows on top of the sunnylink schema: real params that no device screen offers.

Kept here instead of in the shared settings_ui yaml, so the fork's schema stays as upstream's.
"""
import copy
import subprocess

from openpilot.sunnypilot.sunnylink.tools.generate_settings_schema import generate_schema

EXTRA_SECTIONS = {
  "device": [
    {
      "id": "pitstop_power",
      "title": "Power",
      "items": [
        {
          "key": "DisablePowerDown",
          "widget": "toggle",
          "title": "Never Power Down",
          "description": " ".join((
            "Keep the device on when the car's 12 V battery runs low or the offroad time limit is reached.",
            "Normally it shuts itself off to protect the battery; with this on it keeps drawing power while parked,",
            "which can leave the car unable to start.",
          )),
        },
      ],
    },
    {
      "id": "pitstop_hotspot",
      "title": "Hotspot",
      "items": [
        {
          "key": "HotspotTeslaOnline",
          "widget": "toggle",
          "title": "Keep a Tesla on the Hotspot",
          "description": " ".join((
            "Answer a Tesla's internet check when it joins this device's hotspot, so it stays on the hotspot",
            "instead of switching to its own LTE, even when this device has no data.",
          )),
        },
      ],
    },
  ],
}


def pitstop_schema() -> dict:
  schema = copy.deepcopy(generate_schema())
  for panel in schema.get("panels", []):
    for extra in EXTRA_SECTIONS.get(panel.get("id"), []):
      sections = panel.setdefault("sections", [])
      if not any(s.get("id") == extra["id"] for s in sections):
        sections.append(copy.deepcopy(extra))
  return schema


# Wi-Fi metered, like the device's "network usage" control: a property of the current Wi-Fi connection in NetworkManager,
# not a param (NetworkMetered is the measured state, written by hardwared every second)
METERED_VALUES = ("unknown", "yes", "no")


def _nmcli(*args: str, timeout: float = 5) -> str:
  return subprocess.run(["nmcli", *args], capture_output=True, text=True, timeout=timeout, check=True).stdout


def active_wifi_connection() -> str | None:
  for line in _nmcli("-t", "-f", "NAME,TYPE,DEVICE", "connection", "show", "--active").splitlines():
    parts = line.rsplit(":", 2)
    if len(parts) == 3 and parts[1] == "802-11-wireless" and parts[2] == "wlan0" and parts[0] != "Hotspot":
      return parts[0].replace("\\:", ":")
  return None


def get_wifi_metered() -> dict:
  name = active_wifi_connection()
  if name is None:
    return {"wifi": None, "metered": None}
  value = _nmcli("-g", "connection.metered", "connection", "show", name).strip()
  return {"wifi": name, "metered": value if value in METERED_VALUES else "unknown"}


def set_wifi_metered(value: str) -> dict:
  if value not in METERED_VALUES:
    raise ValueError(f"metered must be one of {', '.join(METERED_VALUES)}")
  name = active_wifi_connection()
  if name is None:
    raise LookupError("not connected to Wi-Fi")
  _nmcli("connection", "modify", name, "connection.metered", value)
  return get_wifi_metered()
