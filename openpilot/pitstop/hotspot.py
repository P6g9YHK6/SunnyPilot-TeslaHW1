"""The device's own hotspot, NetworkManager's "Hotspot" connection, managed like the device UI does in wifi_manager.py.

wlan0 is a single radio: while the hotspot is on, the device is off its saved Wi-Fi, so a change that brings the
hotspot up or down runs after the response has left (in_background).
"""
import ipaddress
import logging
import subprocess
import threading
import time

from .constants import DEFAULT_GATEWAY, HOTSPOT_IP, HOTSPOT_SUBNET
from .extra_settings import _nmcli

logger = logging.getLogger("pitstop")

CONNECTION = "Hotspot"
MIN_PASSWORD_LENGTH = 8  # WPA2's minimum, the device UI's MIN_PASSWORD_LENGTH
GATEWAY_KEY = "HotspotGateway"  # the last gateway set from PitStop
FACTORY_GATEWAY = "192.168.43.1"  # what comma's software gives the hotspot, still on older installs


def _unescape(value: str) -> str:
  # nmcli -g escapes ':' and '\'
  return value.replace("\\:", ":").replace("\\\\", "\\")


def hotspot_address() -> tuple[str, str]:
  """The hotspot's gateway IP and subnet from its connection, the device default when NetworkManager can't say."""
  try:
    addr = _nmcli("-g", "ipv4.addresses", "connection", "show", CONNECTION).splitlines()[0].split(",")[0].strip()
    iface = ipaddress.IPv4Interface(addr)
    return str(iface.ip), str(iface.network)
  except (OSError, subprocess.SubprocessError, IndexError, ValueError):
    return HOTSPOT_IP, HOTSPOT_SUBNET


def connection_gateway() -> str | None:
  """The gateway the Hotspot connection has now, None when there is no such connection or no address."""
  try:
    addr = _nmcli("-g", "ipv4.addresses", "connection", "show", CONNECTION).splitlines()[0].split(",")[0].strip()
    return str(ipaddress.IPv4Interface(addr).ip)
  except (OSError, subprocess.SubprocessError, IndexError, ValueError):
    return None


def hotspot_active() -> bool:
  return CONNECTION in _nmcli("-t", "-f", "NAME", "connection", "show", "--active").splitlines()


def hotspot_clients() -> int:
  # the dnsmasq lease file is root only and there's no iw, so neighbors on wlan0 it has heard from
  try:
    out = subprocess.run(["ip", "neigh", "show", "dev", "wlan0"], capture_output=True, text=True, timeout=3).stdout
  except (OSError, subprocess.SubprocessError):
    return 0
  return sum(1 for line in out.splitlines() if line.split() and line.split()[-1] in ("REACHABLE", "STALE", "DELAY", "PROBE"))


def get_hotspot() -> dict:
  try:
    lines = _nmcli("-s", "-g", "802-11-wireless.ssid,802-11-wireless-security.psk", "connection", "show", CONNECTION).splitlines()
  except subprocess.CalledProcessError:
    return {"exists": False, "active": False}
  ssid, password = ([_unescape(line) for line in lines] + ["", ""])[:2]
  gateway, subnet = hotspot_address()
  active = hotspot_active()
  return {
    "exists": True,
    "active": active,
    "ssid": ssid,
    "password": password,
    "gateway": gateway,
    "subnet": subnet,
    "default_gateway": DEFAULT_GATEWAY,
    "clients": hotspot_clients() if active else 0,
  }


def set_hotspot_active(active: bool) -> None:
  if active != hotspot_active():
    _nmcli("connection", "up" if active else "down", CONNECTION, timeout=30)
    logger.info(f"[HOTSPOT] turned {'on' if active else 'off'}")


def restart_hotspot() -> None:
  # how the device UI applies a new password to a running hotspot
  _nmcli("connection", "up", CONNECTION, timeout=30)
  logger.info("[HOTSPOT] restarted with the new settings")


def set_hotspot_password(password: str) -> None:
  if len(password) < MIN_PASSWORD_LENGTH or len(password) > 63 or not password.isascii() or not password.isprintable():
    raise ValueError(f"password must be {MIN_PASSWORD_LENGTH} to 63 printable ASCII characters")
  _nmcli("connection", "modify", CONNECTION, "802-11-wireless-security.psk", password)
  logger.info("[HOTSPOT] password changed")


def other_networks(own_subnet: str) -> list[ipaddress.IPv4Network]:
  """Subnets on the device's other links (home Wi-Fi, LTE), which the hotspot's /24 must not overlap."""
  out = subprocess.run(["ip", "-4", "-o", "addr", "show"], capture_output=True, text=True, timeout=3).stdout
  nets = []
  for line in out.splitlines():
    parts = line.split()
    if len(parts) >= 4 and parts[2] == "inet" and parts[1] != "lo":
      net = ipaddress.IPv4Interface(parts[3]).network
      if str(net) != own_subnet:
        nets.append(net)
  return nets


def check_gateway(ip: str, taken: list[ipaddress.IPv4Network]) -> ipaddress.IPv4Interface:
  try:
    addr = ipaddress.IPv4Address(ip)
  except ValueError:
    raise ValueError("gateway must be an IPv4 address like 192.168.43.1") from None
  iface = ipaddress.IPv4Interface(f"{addr}/24")
  # any ordinary unicast address, public ones too: some setups want the hotspot on a routable range
  if addr.is_loopback or addr.is_multicast or addr.is_link_local or addr.is_reserved or addr.is_unspecified \
     or addr in ipaddress.IPv4Network("0.0.0.0/8"):
    raise ValueError("gateway must be an ordinary unicast address (not 0.x, 127.x, 169.254.x, multicast or 240.x and up)")
  if addr in (iface.network.network_address, iface.network.broadcast_address):
    raise ValueError("gateway can't end in .0 or .255")
  for net in taken:
    if iface.network.overlaps(net):
      raise ValueError(f"{iface.network} overlaps {net}, which the device already uses")
  return iface


def set_hotspot_gateway(ip: str) -> str:
  _, subnet = hotspot_address()
  iface = check_gateway(ip, other_networks(subnet))
  # the device UI also writes ipv4.gateway when it creates the hotspot: keep both on the new address
  _nmcli("connection", "modify", CONNECTION, "ipv4.addresses", str(iface), "ipv4.gateway", str(iface.ip))
  logger.info(f"[HOTSPOT] gateway set to {iface.ip}")
  return str(iface.ip)


def wanted_gateway(params, current: str | None) -> str:
  """The last gateway set from PitStop; else the connection's own if someone chose it; else the default."""
  saved = params.get(GATEWAY_KEY)
  if saved:
    return saved
  if current is not None and current != FACTORY_GATEWAY:
    params.put(GATEWAY_KEY, current)  # set before PitStop kept a record of it: keep it
    return current
  return DEFAULT_GATEWAY


def restore_hotspot_gateway(params) -> None:
  """At startup: put the hotspot on the last gateway set, or the default, so an old install loses comma's factory one."""
  current = connection_gateway()
  if current is None:
    return  # no hotspot yet: the device UI creates it with the default
  for want in dict.fromkeys((wanted_gateway(params, current), DEFAULT_GATEWAY)):  # the default if the saved one can't be used now
    if want == current:
      return
    try:
      set_hotspot_gateway(want)
      break
    except (OSError, subprocess.SubprocessError, ValueError) as e:
      logger.warning(f"[HOTSPOT] couldn't move the gateway from {current} to {want}: {e}")
  else:
    return
  logger.info(f"[HOTSPOT] gateway moved from {current} to {want} at startup")
  if hotspot_active():
    restart_hotspot()


def in_background(fn, *args) -> None:
  """Run a change that drops the Wi-Fi after the response has left, so the page still gets its answer."""
  def run():
    time.sleep(0.5)
    try:
      fn(*args)
    except (OSError, subprocess.SubprocessError, ValueError) as e:
      logger.warning(f"[HOTSPOT] {fn.__name__} failed: {e}")
  threading.Thread(target=run, daemon=True).start()
