import asyncio
import json
import ipaddress
import subprocess
import types
import unittest
from typing import Any, cast
from unittest import mock

from aiohttp import web

from openpilot.pitstop import handlers, hotspot
from openpilot.pitstop.handlers import HandlerMixin
from openpilot.pitstop.hotspot import check_gateway, get_hotspot, set_hotspot_gateway, set_hotspot_password

HOME = [ipaddress.IPv4Network("192.168.1.0/24")]


def fake_nmcli(active=True, exists=True, addresses="192.168.43.1/24"):
  calls = []

  def nmcli(*args, timeout=5):
    calls.append(args)
    if args[:2] == ("-t", "-f"):
      return "HomeWifi\nlo\n" + ("Hotspot\n" if active else "")
    if not exists:
      raise subprocess.CalledProcessError(10, ["nmcli", *args])
    if "-s" in args:
      return "weedle-abcd\npass\\:word\\\\1\n"
    if "ipv4.addresses" in args and args[0] == "-g":
      return addresses + "\n"
    return ""
  return nmcli, calls


class TestGetHotspot(unittest.TestCase):
  def get(self, **kw):
    nmcli, _ = fake_nmcli(**kw)
    with mock.patch.object(hotspot, "_nmcli", nmcli), mock.patch.object(hotspot, "hotspot_clients", return_value=2):
      return get_hotspot()

  def test_active(self):
    hs = self.get()
    self.assertEqual((True, True, "weedle-abcd", "pass:word\\1"), (hs["exists"], hs["active"], hs["ssid"], hs["password"]))
    self.assertEqual(("192.168.43.1", "192.168.43.0/24", 2), (hs["gateway"], hs["subnet"], hs["clients"]))

  def test_inactive_has_no_clients(self):
    hs = self.get(active=False, addresses="10.9.8.1/24")
    self.assertFalse(hs["active"])
    self.assertEqual((0, "10.9.8.1"), (hs["clients"], hs["gateway"]))

  def test_missing_connection(self):
    self.assertEqual({"exists": False, "active": False}, self.get(exists=False))

  def test_no_address_falls_back_to_the_default(self):
    self.assertEqual("100.100.0.1", self.get(addresses="")["gateway"])


class TestPassword(unittest.TestCase):
  def test_rejects_bad_passwords(self):
    for pw in ("short", "x" * 64, "pässwörd1", "tab\there1"):
      with self.assertRaises(ValueError, msg=pw):
        set_hotspot_password(pw)

  def test_sets_it_as_one_argument(self):
    nmcli, calls = fake_nmcli()
    with mock.patch.object(hotspot, "_nmcli", nmcli):
      set_hotspot_password("a b;$(rm)c")
    self.assertEqual(("connection", "modify", "Hotspot", "802-11-wireless-security.psk", "a b;$(rm)c"), calls[-1])


class TestGateway(unittest.TestCase):
  def test_accepts_private_host_addresses(self):
    self.assertEqual("10.0.5.0/24", str(check_gateway("10.0.5.1", HOME).network))
    self.assertEqual("172.31.0.0/24", str(check_gateway("172.31.0.254", HOME).network))

  def test_default_is_valid(self):
    self.assertEqual("100.100.0.0/24", str(check_gateway(hotspot.DEFAULT_GATEWAY, HOME).network))
    self.assertEqual("100.100.0.1", get_hotspot.__globals__["DEFAULT_GATEWAY"])

  def test_accepts_public_addresses(self):
    for ip in ("8.8.8.8", "100.64.0.1", "172.32.0.1", "44.10.20.1"):
      self.assertEqual(ip, str(check_gateway(ip, HOME).ip))

  def test_rejects(self):
    for ip in ("127.0.0.1", "169.254.1.1", "224.0.0.1", "240.0.0.1", "0.1.2.3", "192.168.43.0", "192.168.43.255", "192.168.1.200",
               "junk", "", "192.168.43.1/24"):
      with self.assertRaises(ValueError, msg=ip):
        check_gateway(ip, HOME)

  def test_sets_the_address(self):
    nmcli, calls = fake_nmcli()
    with mock.patch.object(hotspot, "_nmcli", nmcli), mock.patch.object(hotspot, "other_networks", return_value=HOME):
      set_hotspot_gateway("192.168.44.1")
    self.assertEqual(("connection", "modify", "Hotspot", "ipv4.addresses", "192.168.44.1/24", "ipv4.gateway", "192.168.44.1"), calls[-1])

  def test_other_networks_skips_lo_and_its_own(self):
    out = "\n".join((
      "1: lo    inet 127.0.0.1/8 scope host lo",
      "12: wlan0    inet 192.168.43.1/24 brd 192.168.43.255 scope global wlan0",
      "14: wwan0    inet 10.64.1.7/30 scope global wwan0",
    ))
    with mock.patch.object(hotspot.subprocess, "run", return_value=mock.Mock(stdout=out)):
      self.assertEqual([ipaddress.IPv4Network("10.64.1.4/30")], hotspot.other_networks("192.168.43.0/24"))


class FakeParams:
  def __init__(self, offroad=True):
    self.values = {"IsOffroad": offroad}

  def get(self, key):
    return self.values.get(key)

  def get_bool(self, key):
    return bool(self.values.get(key))

  def put(self, key, value):
    self.values[key] = value

  def put_bool(self, key, value):
    self.values[key] = bool(value)

  def get_default_value(self, key):
    return True


class Server(HandlerMixin):
  def __init__(self, offroad=True):
    self.params = cast(Any, FakeParams(offroad))
    self._setting_gates = {}
    self._is_engaged = False


STATE = {"exists": True, "active": False, "ssid": "weedle-abcd", "password": "swagswagcomma", "gateway": "192.168.43.1"}


class TestHandler(unittest.TestCase):
  def setUp(self):
    self.mocks = {name: mock.patch.object(handlers, name).start() for name in (
      "get_hotspot", "hotspot_active", "in_background", "set_hotspot_password", "set_hotspot_gateway", "apply_hotspot_rules")}
    self.mocks["get_hotspot"].side_effect = lambda: dict(STATE)
    self.mocks["hotspot_active"].return_value = False
    self.addCleanup(mock.patch.stopall)

  def put(self, server, body):
    req = types.SimpleNamespace(method="PUT", json=mock.AsyncMock(return_value=body))
    res = asyncio.run(server.handle_hotspot(req))
    return json.loads(res.text)

  def test_turning_on_runs_after_the_reply(self):
    res = self.put(Server(), {"active": True})
    self.assertEqual("starting", res["pending"])
    self.mocks["in_background"].assert_called_once_with(handlers.set_hotspot_active, True)

  def test_not_onroad(self):
    with self.assertRaises(web.HTTPConflict):
      self.put(Server(offroad=False), {"active": True})
    self.mocks["in_background"].assert_not_called()
    self.put(Server(offroad=False), {"active": False})  # turning it off is fine

  def test_tesla_toggle_rebuilds_the_rules(self):
    server = Server()
    res = self.put(server, {"tesla_online": False})
    self.assertFalse(res["tesla_online"])
    self.assertIs(False, cast(Any, server.params).values["HotspotTeslaOnline"])
    self.mocks["apply_hotspot_rules"].assert_called_once_with(False)

  def test_gateway_change_rebuilds_the_rules_and_restarts_a_running_hotspot(self):
    self.mocks["hotspot_active"].return_value = True
    self.server = Server()
    res = self.put(self.server, {"gateway": " 192.168.44.1 "})
    self.mocks["set_hotspot_gateway"].assert_called_once_with("192.168.44.1")
    self.mocks["apply_hotspot_rules"].assert_called_once_with(True)
    self.assertEqual("192.168.44.1", cast(Any, self.server.params).values["HotspotGateway"])
    self.assertEqual("restarting", res["pending"])
    self.mocks["in_background"].assert_called_once_with(handlers.restart_hotspot)

  def test_password_while_off_doesnt_restart(self):
    res = self.put(Server(), {"password": "longenough"})
    self.assertIsNone(res["pending"])
    self.mocks["in_background"].assert_not_called()

  def test_bad_input(self):
    for body in ({"active": "yes"}, {"password": 12345678}, {"gateway": None}, ["active"]):
      with self.assertRaises(web.HTTPBadRequest, msg=body):
        self.put(Server(), body)
    self.mocks["set_hotspot_password"].side_effect = ValueError("too short")
    with self.assertRaises(web.HTTPBadRequest):
      self.put(Server(), {"password": "x"})
    self.mocks["in_background"].assert_not_called()


if __name__ == "__main__":
  unittest.main()


class TestRestoreGateway(unittest.TestCase):
  def restore(self, addresses, saved=None, active=False, exists=True):
    nmcli, calls = fake_nmcli(active=active, exists=exists, addresses=addresses)
    params = FakeParams()
    if saved is not None:
      params.values["HotspotGateway"] = saved
    with mock.patch.object(hotspot, "_nmcli", nmcli), mock.patch.object(hotspot, "other_networks", return_value=HOME):
      hotspot.restore_hotspot_gateway(params)
    modify = [c for c in calls if c[:2] == ("connection", "modify")]
    restarted = ("connection", "up", "Hotspot") in calls
    return modify, restarted, params.values.get("HotspotGateway")

  def test_old_install_leaves_the_factory_address(self):
    modify, restarted, saved = self.restore("192.168.43.1/24")
    self.assertEqual([("connection", "modify", "Hotspot", "ipv4.addresses", "100.100.0.1/24", "ipv4.gateway", "100.100.0.1")], modify)
    self.assertFalse(restarted)
    self.assertIsNone(saved)  # the default is not a choice to remember

  def test_goes_back_to_the_last_value_set(self):
    modify, _, _ = self.restore("192.168.43.1/24", saved="10.0.5.1")
    self.assertEqual("10.0.5.1/24", modify[0][4])
    modify, _, _ = self.restore("100.100.0.1/24", saved="10.0.5.1")
    self.assertEqual("10.0.5.1/24", modify[0][4])

  def test_keeps_a_gateway_chosen_before_it_was_saved(self):
    modify, _, saved = self.restore("172.20.0.1/24")
    self.assertEqual([], modify)
    self.assertEqual("172.20.0.1", saved)

  def test_nothing_to_do(self):
    self.assertEqual([], self.restore("100.100.0.1/24")[0])
    self.assertEqual([], self.restore("10.0.5.1/24", saved="10.0.5.1")[0])
    self.assertEqual([], self.restore("", exists=False)[0])  # no hotspot yet: the device UI makes it

  def test_running_hotspot_restarts_on_the_new_address(self):
    self.assertTrue(self.restore("192.168.43.1/24", active=True)[1])

  def test_unusable_saved_value_falls_back_to_the_default(self):
    modify, _, saved = self.restore("192.168.43.1/24", saved="192.168.1.1")  # overlaps the home Wi-Fi now
    self.assertEqual("100.100.0.1/24", modify[-1][4])
    self.assertEqual("192.168.1.1", saved)  # still remembered for when it fits again
    self.assertEqual([], self.restore("100.100.0.1/24", saved="192.168.1.1")[0])


class TestDeviceUiAddress(unittest.TestCase):
  def test_uses_the_saved_gateway(self):
    from openpilot.system.ui.lib import wifi_manager
    for saved, want in (("10.0.5.1", "10.0.5.1"), (None, "100.100.0.1"), ("garbage", "100.100.0.1")):
      with mock.patch.object(wifi_manager, "Params", return_value=mock.Mock(get=mock.Mock(return_value=saved))):
        self.assertEqual(want, wifi_manager.tethering_ip_address())


class TestRestartInPlace(unittest.TestCase):
  def test_execs_the_manager_launcher(self):
    # logging.shutdown would close cloudlog's socket for every later test run in the same process
    with mock.patch.object(handlers.os, "execv") as execv, mock.patch.object(handlers.time, "sleep"), \
         mock.patch.object(handlers.logging, "shutdown") as shutdown:
      handlers.restart_in_place()
    shutdown.assert_called_once_with()
    exe, args = execv.call_args[0]
    self.assertEqual(handlers.sys.executable, exe)
    self.assertIn("launcher('openpilot.pitstop.server', 'pitstop')", args[-1])

  def test_endpoint_replies_before_restarting(self):
    with mock.patch.object(handlers.threading, "Thread") as thread:
      res = asyncio.run(Server().handle_pitstop_restart(None))
    self.assertEqual("restarting", json.loads(res.text)["status"])
    thread.assert_called_once_with(target=handlers.restart_in_place, daemon=True)
    thread.return_value.start.assert_called_once()
