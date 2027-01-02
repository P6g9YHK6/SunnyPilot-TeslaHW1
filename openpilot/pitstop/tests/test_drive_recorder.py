import math
import unittest

from openpilot.pitstop.drive_recorder import CHANNELS, DriveRecorder, flag_bits


def sample(v=10., engaged=False, lat=0.):
  return {"v": v, "latAcc": lat, "flags": flag_bits(engaged=engaged), "leadD": math.nan}


class TestDriveRecorder(unittest.TestCase):
  def test_incremental_query(self):
    r = DriveRecorder()
    for i in range(10):
      r.add(i * 0.2, sample())
    first = r.query(None, None, 1500)
    self.assertTrue(first["full"])
    self.assertEqual(10, len(first["data"]["t"]))
    self.assertEqual(list(CHANNELS), first["channels"])
    self.assertIsNone(first["data"]["leadD"][0])  # NaN goes out as null
    r.add(2.0, sample())
    more = r.query(first["driveId"], first["data"]["t"][-1], 1500)
    self.assertFalse(more["full"])
    self.assertEqual([2.0], more["data"]["t"])

  def test_new_drive_resets(self):
    r = DriveRecorder()
    r.add(0., sample())
    old = r.query(None, None, 100)["driveId"]
    r.new_drive()
    res = r.query(old, 0., 100)
    self.assertTrue(res["full"])  # another drive: start over
    self.assertEqual([], res["data"]["t"])

  def test_whole_drive_is_thinned_to_max_points(self):
    r = DriveRecorder()
    for i in range(1000):
      r.add(i * 0.2, sample())
    res = r.query(None, None, 100)
    self.assertLessEqual(len(res["data"]["t"]), 101)
    self.assertAlmostEqual(999 * 0.2, res["data"]["t"][-1], places=2)  # ends on the newest sample

  def test_full_buffer_halves_and_keeps_the_whole_drive(self):
    r = DriveRecorder(capacity=100)
    for i in range(1000):
      r.add(float(i), sample())
    ts = r.cols["t"]
    self.assertLessEqual(len(ts), 100)
    self.assertEqual(0., ts[0])
    self.assertGreater(ts[-1], 900)
    self.assertGreaterEqual(r.stride, 8)

  def test_stats(self):
    r = DriveRecorder()
    r.add(0., sample(v=10., engaged=True))
    r.add(1., sample(v=10., engaged=True, lat=2.))
    r.add(2., sample(v=20., engaged=False, lat=-3.))
    s = r.stats()
    self.assertAlmostEqual(30., s["distance"])
    self.assertAlmostEqual(1., s["engagedTime"])
    self.assertEqual(1, s["disengagements"])
    self.assertAlmostEqual(3., s["maxLatAcc"])
    self.assertAlmostEqual(20., s["maxSpeed"])


class FakeSubMaster:
  """Real, default-filled messages for every service the cockpit reads: any field the schema lacks raises."""
  LISTS = {"onroadEvents", "pandaStates"}

  def __init__(self, services):
    from openpilot.cereal import messaging
    self.msgs = {}
    for s in services:
      msg = messaging.new_message(s, 1) if s in self.LISTS else messaging.new_message(s)
      self.msgs[s] = getattr(msg.as_reader(), s)
    self.seen = self.alive = self.valid = self.updated = dict.fromkeys(services, True)

  def __getitem__(self, s):
    return self.msgs[s]


class TestCockpitWithRealMessages(unittest.TestCase):
  SERVICES = ["carState", "carControl", "controlsState", "selfdriveState", "selfdriveStateSP", "longitudinalPlan",
              "longitudinalPlanSP", "radarState", "carStateSP", "liveMapDataSP", "onroadEvents"]

  def test_record_drive_and_snapshot(self):
    # a field that does not exist (selfdriveState.experimentalMode) froze the cockpit on a drive
    from openpilot.pitstop.subscribers import SubscriberMixin
    sm = FakeSubMaster(self.SERVICES)
    obj = SubscriberMixin.__new__(SubscriberMixin)
    obj._drive_recorder = DriveRecorder()
    obj._record_drive(sm, 1.0, True, 3, True)
    assert obj._cockpit_live is not None
    self.assertEqual(1.0, obj._cockpit_live["t"])
    self.assertIsNone(obj._cockpit_live["park"])  # a default carStateSP has no body readouts
    self.assertEqual(1, len(obj._drive_recorder.cols["t"]))
    snap = SubscriberMixin._build_drive_snapshot(sm, True)
    self.assertIsNotNone(snap["car"])
    self.assertIsNotNone(snap["selfdrive"])
    self.assertEqual(1, len(snap["events"]))


class TestCockpitParams(unittest.TestCase):
  def test_params_the_loop_reads_exist(self):
    # an unknown key raises, and that stopped the whole diagnostics loop once (IsOnroad)
    import re
    from openpilot.common.params import Params
    with open(__file__.replace("tests/test_drive_recorder.py", "subscribers.py")) as f:
      keys = set(re.findall(r'self\.params\.get(?:_bool)?\("(\w+)"', f.read()))
    self.assertIn("IsOffroad", keys)
    p = Params()
    for k in keys:
      p.check_key(k)


if __name__ == "__main__":
  unittest.main()
