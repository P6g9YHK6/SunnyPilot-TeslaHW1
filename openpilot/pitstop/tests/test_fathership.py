import asyncio
import struct
import unittest
from typing import Any, cast
from unittest import mock

from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from openpilot.pitstop import fathership
from openpilot.pitstop.fathership import FATHERSHIP_HOST, FATHERSHIP_PIN_IP, HotspotMixin, build_dns_reply, hotspot_enabled, hotspot_rules


def query(name, qtype=1, qid=0x1234, flags=0x0100, qdcount=1):
  qname = b"".join(bytes([len(label)]) + label.encode() for label in name.split(".")) + b"\x00"
  return struct.pack(">HHHHHH", qid, flags, qdcount, 0, 0, 0) + qname + struct.pack(">HH", qtype, 1)


class FakeParams:
  def __init__(self, value=None):
    self.value = value

  def get(self, key):
    return self.value

  def get_default_value(self, key):
    return True


class TestDnsReply(unittest.TestCase):
  def test_a_query_gets_the_pinned_ip(self):
    q = query(FATHERSHIP_HOST)
    reply = build_dns_reply(q)
    assert reply is not None
    qid, flags, qd, an, ns, ar = struct.unpack(">HHHHHH", reply[:12])
    self.assertEqual((0x1234, 1, 1, 0, 0), (qid, qd, an, ns, ar))
    self.assertTrue(flags & 0x8000)  # a response
    self.assertEqual(0, flags & 0xF)  # NOERROR
    self.assertEqual(0x0100, flags & 0x0100)  # recursion desired copied back
    self.assertEqual(q[12:], reply[12:len(q)])  # the question, unchanged
    name_ptr, rtype, rclass, ttl, rdlen = struct.unpack(">HHHIH", reply[len(q):len(q) + 12])
    self.assertEqual((0xC00C, 1, 1, 4), (name_ptr, rtype, rclass, rdlen))
    self.assertGreater(ttl, 0)
    self.assertEqual(FATHERSHIP_PIN_IP, ".".join(str(b) for b in reply[-4:]))

  def test_name_is_case_insensitive(self):
    reply = build_dns_reply(query("CONNMAN.vn.Tesla.SERVICES"))
    assert reply is not None
    self.assertEqual(1, struct.unpack(">H", reply[6:8])[0])

  def test_aaaa_gets_an_empty_answer(self):
    reply = build_dns_reply(query(FATHERSHIP_HOST, qtype=28))
    assert reply is not None
    self.assertEqual(0, struct.unpack(">H", reply[6:8])[0])
    self.assertEqual(0, struct.unpack(">H", reply[2:4])[0] & 0xF)

  def test_other_names_and_junk_are_dropped(self):
    self.assertIsNone(build_dns_reply(query("example.com")))
    self.assertIsNone(build_dns_reply(query("connman.vn.tesla.services.evil.com")))
    self.assertIsNone(build_dns_reply(query(FATHERSHIP_HOST, flags=0x8180)))  # a response
    self.assertIsNone(build_dns_reply(query(FATHERSHIP_HOST, qdcount=2)))
    self.assertIsNone(build_dns_reply(b"\x00" * 5))
    self.assertIsNone(build_dns_reply(query(FATHERSHIP_HOST)[:-3]))  # cut short


class TestRules(unittest.TestCase):
  def test_off_only_lets_client_http_through(self):
    rules = hotspot_rules(False)
    self.assertEqual(1, len(rules))
    self.assertEqual("RETURN", rules[0][-1])

  def test_on_sends_the_check_and_its_lookup_here(self):
    rules = hotspot_rules(True)
    self.assertEqual(3, len(rules))
    self.assertIn(FATHERSHIP_PIN_IP, rules[0])
    self.assertIn("|07|connman|02|vn|05|tesla|08|services|00|", rules[1])
    self.assertEqual("RETURN", rules[-1][-1])  # after the redirects, or it would skip them

  def test_rules_follow_the_gateway(self):
    rules = hotspot_rules(True, "172.20.5.1", "172.20.5.0/24")
    self.assertTrue(all(r[1] == "172.20.5.0/24" for r in rules))
    self.assertIn("172.20.5.1", rules[-1])

  def test_apply_rebuilds_the_chain_and_jumps_to_it_once(self):
    calls = []

    def runner(jump_exists):
      def run(cmd, **kwargs):
        calls.append(cmd)
        return mock.Mock(returncode=1 if "-C" in cmd and not jump_exists else 0, stderr="")
      return run

    with mock.patch.object(fathership, "hotspot_address", return_value=("10.1.2.1", "10.1.2.0/24")), \
         mock.patch.object(fathership.subprocess, "run", side_effect=runner(jump_exists=True)):
      fathership.apply_hotspot_rules(True)
    self.assertEqual(["-N", fathership.CHAIN], calls[0][-2:])
    self.assertEqual(["-F", fathership.CHAIN], calls[1][-2:])
    self.assertEqual(3, sum("-A" in c for c in calls))
    self.assertFalse(any("-I" in c for c in calls))  # jump already there
    self.assertTrue(all("10.1.2.0/24" in c for c in calls if "-A" in c))  # the hotspot's live subnet

    calls.clear()
    with mock.patch.object(fathership, "hotspot_address", return_value=(fathership.HOTSPOT_IP, fathership.HOTSPOT_SUBNET)), \
         mock.patch.object(fathership.subprocess, "run", side_effect=runner(jump_exists=False)):
      fathership.apply_hotspot_rules(False)
    self.assertEqual(1, sum("-A" in c for c in calls))
    self.assertEqual(["-I", "PREROUTING", "1", "-j", fathership.CHAIN], calls[-1][-5:])


class Server(HotspotMixin):
  def __init__(self, value=None):
    self.params = cast(Any, FakeParams(value))

  async def handle_static(self, request):
    return web.Response(text="static")


class TestOnlineStatus(unittest.TestCase):
  def get(self, server, host):
    req = make_mocked_request("GET", "/online/status.html", headers={"Host": host})
    return asyncio.run(server.handle_online_status(req))

  def test_answers_the_check(self):
    res = self.get(Server(), FATHERSHIP_HOST)
    self.assertEqual(200, res.status)
    self.assertEqual("online", res.headers["X-ConnMan-Status"])
    self.assertEqual("text/html", res.content_type)

  def test_host_with_port_and_case(self):
    self.assertIn("X-ConnMan-Status", self.get(Server(), "Connman.VN.tesla.services:80").headers)

  def test_other_hosts_get_pitstop(self):
    self.assertEqual("static", self.get(Server(), "192.168.43.1").text)

  def test_off_gets_pitstop(self):
    self.assertEqual("static", self.get(Server(False), FATHERSHIP_HOST).text)

  def test_unset_param_uses_its_default_on(self):
    self.assertTrue(hotspot_enabled(FakeParams(None)))
    self.assertFalse(hotspot_enabled(FakeParams(False)))


if __name__ == "__main__":
  unittest.main()
