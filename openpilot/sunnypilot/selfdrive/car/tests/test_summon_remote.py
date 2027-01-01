import json
import os
import tempfile
import unittest
from types import SimpleNamespace

from openpilot.sunnypilot.selfdrive.car.summon_remote import SummonRemote

REAL = bytes.fromhex("030800006709051a")


class TestSummonRemote(unittest.TestCase):
  def setUp(self):
    self.dir = tempfile.TemporaryDirectory()
    self.file = os.path.join(self.dir.name, "request")
    self.s = SummonRemote(True, self.file, os.path.join(self.dir.name, "status"))
    self.now = 100.0
    self.CS = SimpleNamespace(gearShifter="park", vEgo=0.0, brakePressed=False, steeringAngleDeg=1.0, cruiseState=SimpleNamespace(enabled=False))
    self.engaged = False
    self.real, self.ready, self.acc, self.allowed = REAL, 1, 13, 1

  def tearDown(self):
    self.dir.cleanup()

  def _hold(self, direction):
    with open(self.file, "w") as f:
      json.dump({"dir": direction, "t": self.now}, f)

  def _run(self, seconds, hold=None):
    """Runs at 100 Hz, returns the requests sent."""
    sent = []
    for i in range(round(seconds * 100)):
      self.now += 0.01
      if hold and i % 15 == 0:
        self._hold(hold)
      frames = [(0x399, bytes([0, 0, 0, self.ready, 0, 0, 0, 0]), 2), (0x2B9, bytes([0, self.acc << 4, 0, 0, 0, 0, 0, 0]), 2),
                (0x214, bytes([self.allowed, 0, 0]), 0)]
      if self.real:
        frames.append((0x3E8, self.real, 0))
      self.s.rx([(0, frames)])
      for address, dat, bus in self.s.tx(self.CS, self.engaged, self.now):
        self.assertEqual((0x3E8, 2), (address, bus))
        self.assertEqual(REAL[1:3] + REAL[4:], dat[1:3] + dat[4:])
        self.beats.append((dat[0] >> 2) & 3)
        sent.append(dat[3] >> 4)
    return sent

  beats: list = []

  def _moving(self, direction="forward"):
    self._run(0.3)
    sent = self._run(0.8, direction)
    self.acc = 6 if direction == "forward" else 5
    return sent + self._run(0.5, direction)

  def test_whole_summon(self):
    for direction, request in (("forward", 1), ("backward", 2)):
      self.setUp()
      self.beats.clear()
      sent = self._moving(direction)
      self.assertEqual([4, request, 0], list(dict.fromkeys(sent)))
      self.assertEqual(self.s.MOVING, self.s.state)
      self.assertEqual({0}, set(self._run(5, direction)))
      self.assertTrue(all((b - a) % 4 == 1 for a, b in zip(self.beats, self.beats[1:], strict=False)))
      self._hold(None)
      self.assertEqual({3}, set(self._run(1.5)))
      self._run(1)
      self.assertEqual(self.s.IDLE, self.s.state)

  def test_no_news_stops(self):
    self._moving()
    sent = self._run(1.0)  # the connection is gone
    self.assertIn(3, sent[:7])
    self.assertEqual({3}, set(sent[7:]))

  def test_let_go_while_preparing(self):
    self.ready = 0
    self._run(0.3)
    self.assertEqual({4}, set(self._run(1, "forward")))
    self._hold(None)
    self.assertEqual({3}, set(self._run(1)))

  def test_has_to_let_go_before_the_next_try(self):
    self._moving()
    self.acc = 8  # the car aborts
    self.assertEqual(3, self._run(0.2, "forward")[-1])
    self._run(2.5, "forward")
    self.acc = 13
    self.assertEqual([], self._run(3, "forward"))
    self._run(0.7)
    self.assertIn(4, self._run(1, "forward"))

  def test_a_changed_direction_stops(self):
    self._moving()
    self.assertEqual({3}, set(self._run(1, "backward")))

  def test_time_limits(self):
    self._moving()
    self.assertEqual(3, self._run(30, "forward")[-1])
    self.setUp()
    self.ready = 0
    self._run(0.3)
    self.assertEqual(3, self._run(9, "forward")[-1])
    self.setUp()
    self._run(0.3)
    self.acc = 11  # the ECU waits for the steering, as on 00001446
    self.assertIn(3, self._run(2.2, "forward"))

  def test_refuses_to_start(self):
    for name, change in {"drive": lambda: setattr(self.CS, "gearShifter", "drive"), "moving": lambda: setattr(self.CS, "vEgo", 1.0),
                         "brake": lambda: setattr(self.CS, "brakePressed", True), "wheel": lambda: setattr(self.CS, "steeringAngleDeg", -19.9),
                         "cruise": lambda: setattr(self.CS.cruiseState, "enabled", True), "engaged": lambda: setattr(self, "engaged", True),
                         "blocked": lambda: setattr(self, "allowed", 0), "silent": lambda: setattr(self, "real", None),
                         "app": lambda: setattr(self, "real", bytes.fromhex("070800406709051a"))}.items():
      with self.subTest(name):
        self.setUp()
        change()
        self._run(0.3)
        self.assertEqual([], self._run(4, "forward"))
        self.assertTrue(self.s.text)

  def test_engaging_stops(self):
    self._moving()
    self.engaged = True
    self.assertEqual({3}, set(self._run(1, "forward")))

  def test_old_or_broken_request(self):
    self._run(0.3)
    self._hold("forward")
    self.now += 1
    self.assertEqual([], self._run(1))
    for text in ("", "{", "[]", '{"dir": "up", "t": 100}', '{"dir": "forward"}', '{"dir": "forward", "t": 1e9}'):
      with open(self.file, "w") as f:
        f.write(text)
      self.assertEqual([], self._run(0.3))

  def test_other_cars(self):
    self.s.supported = False
    self.assertEqual([], self._run(2, "forward"))


if __name__ == "__main__":
  unittest.main()
