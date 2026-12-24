"""Answer a Tesla's ConnMan online check on the comma's hotspot, so the car stays on it instead of switching to LTE.

Right after DHCP the car looks up connman.vn.tesla.services and GETs /online/status.html; it only calls the wifi online
on a 200 with X-ConnMan-Status: online, otherwise it drops the wifi every ~48 s and stays on LTE. It ignores a private IP
for that name (never even ARPs for it), so the DNS answer is the real CloudFront edge and iptables sends that IP's port 80
here. Both keep working when the comma itself has no data. Checked against a real car.

How the car checks, from packet captures of a Tesla on an ordinary wifi:

- Client: ConnMan 1.37. The check runs once per connect, right after the DHCP lease:
    1. DNS A for connman.vn.tesla.services (a CNAME to d2kx5qi9c9o4mb.cloudfront.net, e.g. 143.204.51.6).
    2. GET http://connman.vn.tesla.services/online/status.html, User-Agent "ConnMan/1.37 wispr".
       The real answer: 200, text/html, header X-ConnMan-Status: online, body an empty <html><head></head><body></body></html>.
       Wifi only counts as online with that header; a 200 without it (what pitstop's catch-all :80 redirect used to send)
       fails just like no answer.
    3. Right after, HEAD / (User-Agent curl/8.20.0) to hardcoded Akamai IPs on port 80. Any answer does, a 400 is fine.
       This one repeats about every 10 minutes while connected.
- On failure: the car disassociates, re-associates, takes a fresh DHCP lease and tries again every ~48 s, probing
  184.24.196.60, 23.52.181.212, 142.251.155.119 and 88.221.168.210 on port 80 as well, and stays on LTE meanwhile.
  There is no setting in the car to turn this off.
- Only checked at connect: once online, cutting the internet off does not make the car re-check or leave the wifi.
  So a wifi that loses its internet after the car joined keeps it, until the next connect.
- DNS: the car drops an answer with a private IP for this name (tried with a DNS rewrite to a LAN address: no TCP,
  not even an ARP, straight into the 48 s loop). A public IP plus intercepting that IP's port 80 works: with the real
  CloudFront IP pinned and its port 80 sent to a local server answering as above, the car stayed on the wifi, also
  through a full internet outage where the HEAD / probes got a 400.
- Sending all port 80 to a local server would also do, but breaks anything else on the network using plain HTTP,
  hence only the pinned IP here (and only the check's DNS query, matched by name, every other lookup is untouched).
"""
import asyncio
import logging
import struct
import subprocess
from typing import Any, cast

from aiohttp import web

from .base import PitStopBase
from .constants import FATHERSHIP_DNS_PORT, EXTERNAL_PORT, HOTSPOT_IP, HOTSPOT_SUBNET, PORT
from .hotspot import hotspot_address

logger = logging.getLogger("pitstop")

PARAM_KEY = "HotspotTeslaOnline"
FATHERSHIP_HOST = "connman.vn.tesla.services"
FATHERSHIP_PIN_IP = "143.204.51.6"  # CloudFront edge that serves it, so the car still gets the real page if the rules are gone
STATUS_BODY = "<html>\n<head>\n</head>\n<body>\n</body>\n</html>\n"  # what CloudFront sends
DNS_TTL = 60
CHAIN = "PITSTOP_HOTSPOT"
IPTABLES = ["sudo", "iptables-legacy", "-t", "nat"]

_QTYPE_A = 1
_QTYPE_AAAA = 28
_QCLASS_IN = 1

DNS_APP_KEY = web.AppKey("fathership_dns", asyncio.DatagramTransport)


def hotspot_enabled(params) -> bool:
  # get_bool reads an unset key as False, not as its declared default
  value = params.get(PARAM_KEY)
  return bool(params.get_default_value(PARAM_KEY) if value is None else value)


def _qname_hex(name: str) -> str:
  # DNS wire form for the string match, e.g. |07|connman|02|vn|...|00|
  return "".join(f"|{len(label):02x}|{label}" for label in name.split(".")) + "|00|"


def hotspot_rules(enabled: bool, ip: str = HOTSPOT_IP, subnet: str = HOTSPOT_SUBNET) -> list[list[str]]:
  rules = []
  if enabled:
    rules.append(["-s", subnet, "-d", FATHERSHIP_PIN_IP, "-p", "tcp", "--dport", str(EXTERNAL_PORT),
                  "-j", "REDIRECT", "--to-ports", str(PORT)])
    # only the query for the check's name, every other lookup still goes to NetworkManager's dnsmasq
    rules.append(["-s", subnet, "-p", "udp", "--dport", "53", "-m", "string", "--algo", "bm", "--icase",
                  "--hex-string", _qname_hex(FATHERSHIP_HOST), "-j", "REDIRECT", "--to-ports", str(FATHERSHIP_DNS_PORT)])
  # pitstop's own :80 redirect has no destination, so without this every hotspot client's web traffic landed on pitstop
  rules.append(["-s", subnet, "!", "-d", ip, "-p", "tcp", "--dport", str(EXTERNAL_PORT), "-j", "RETURN"])
  return rules


def apply_hotspot_rules(enabled: bool) -> None:
  """Rebuild the chain from scratch, jumped to ahead of pitstop's own redirect. Run again when the hotspot's gateway changes."""
  ip, subnet = hotspot_address()
  subprocess.run(IPTABLES + ["-N", CHAIN], capture_output=True)
  subprocess.run(IPTABLES + ["-F", CHAIN], capture_output=True)
  for rule in hotspot_rules(enabled, ip, subnet):
    res = subprocess.run(IPTABLES + ["-A", CHAIN] + rule, capture_output=True, text=True)
    if res.returncode != 0:
      logger.warning(f"[HOTSPOT] iptables rule failed: {' '.join(rule)}: {res.stderr.strip()}")
  if subprocess.run(IPTABLES + ["-C", "PREROUTING", "-j", CHAIN], capture_output=True).returncode != 0:
    subprocess.run(IPTABLES + ["-I", "PREROUTING", "1", "-j", CHAIN], capture_output=True)
  logger.info(f"[HOTSPOT] Tesla connectivity check {'answered' if enabled else 'not answered'} on {subnet}")


def build_dns_reply(query: bytes) -> bytes | None:
  """Reply to a single-question query for FATHERSHIP_HOST: A gets the pinned IP, other types an empty answer."""
  if len(query) < 12:
    return None
  qid, flags, qdcount = struct.unpack(">HHH", query[:6])
  if flags & 0x8000 or (flags >> 11) & 0xF or qdcount != 1:  # a response, not a standard query, or several questions
    return None
  labels = []
  pos = 12
  while True:
    if pos >= len(query):
      return None
    length = query[pos]
    if length == 0:
      pos += 1
      break
    if length > 63 or pos + 1 + length > len(query):  # compression pointers don't belong in a question
      return None
    labels.append(query[pos + 1:pos + 1 + length].decode("ascii", "replace"))
    pos += 1 + length
  if pos + 4 > len(query) or ".".join(labels).lower() != FATHERSHIP_HOST:
    return None
  qtype, qclass = struct.unpack(">HH", query[pos:pos + 4])
  question = query[12:pos + 4]

  answer = b""
  if qtype == _QTYPE_A and qclass == _QCLASS_IN:
    ip = bytes(int(part) for part in FATHERSHIP_PIN_IP.split("."))
    answer = struct.pack(">HHHIH", 0xC00C, _QTYPE_A, _QCLASS_IN, DNS_TTL, 4) + ip
  # QR, AA, RA, and the client's RD; NOERROR
  reply_flags = 0x8000 | 0x0400 | 0x0080 | (flags & 0x0100)
  header = struct.pack(">HHHHHH", qid, reply_flags, 1, 1 if answer else 0, 0, 0)
  return header + question + answer


class FathershipDnsProtocol(asyncio.DatagramProtocol):
  def __init__(self):
    self.transport: asyncio.DatagramTransport | None = None

  def connection_made(self, transport):
    self.transport = transport  # type: ignore[assignment]

  def datagram_received(self, data, addr):
    reply = build_dns_reply(data)
    if reply is not None and self.transport is not None:
      self.transport.sendto(reply, addr)


async def start_dns(app: web.Application) -> None:
  try:
    transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(FathershipDnsProtocol, local_addr=("0.0.0.0", FATHERSHIP_DNS_PORT))
    app[DNS_APP_KEY] = transport
  except OSError as e:
    logger.warning(f"[HOTSPOT] DNS answer for the Tesla check not started: {e}")


async def stop_dns(app: web.Application) -> None:
  if (transport := app.get(DNS_APP_KEY)) is not None:
    transport.close()


class HotspotMixin(PitStopBase):
  async def handle_online_status(self, request):
    if request.host.split(":")[0].lower() == FATHERSHIP_HOST and hotspot_enabled(self.params):
      return web.Response(text=STATUS_BODY, content_type="text/html", headers={"X-ConnMan-Status": "online"})
    return await cast(Any, self).handle_static(request)  # from HandlerMixin
