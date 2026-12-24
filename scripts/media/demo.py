#!/usr/bin/env python3
"""PitStop with made-up data, for the README and website pictures.

Runs the real PitStop server of this checkout on the laptop, in a throwaway openpilot prefix (its own
params and message queues), and publishes a made-up drive: a Tesla Model S HW1 on the highway with
Autosteer and cruise on. No dongle ID, no serial, no VIN, no GPS fix, no routes.

  python scripts/media/demo.py [port, 8765 by default]

Needs a checkout with the params and msgq libraries built and openpilot's Python environment. Refuses
to run on a comma device, so it can never touch real params.
"""
import math
import os
import sys
import tempfile
import threading
import time

if os.path.exists("/TICI") or os.path.exists("/AGNOS") or os.path.isdir("/data/params"):
  sys.exit("demo.py: this looks like a comma device, refusing to run (it only makes pictures on a laptop)")

from openpilot.common.prefix import OpenpilotPrefix

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
KPH = 1 / 3.6


def set_params(params):
  from opendbc.car.tesla.interface import CarInterface
  from opendbc.car.tesla.values import CAR
  cp = CarInterface.get_non_essential_params(CAR.TESLA_MODEL_S_HW1)
  params.put("CarParamsPersistent", cp.to_bytes())
  for key, value in {"IsOffroad": False, "IsMetric": True, "PitStopEnabled": True, "Mads": True,
                     "DisableUpdates": True, "SunnylinkEnabled": False, "IsEngaged": True}.items():
    try:
      params.put_bool(key, value)
    except Exception:
      pass
  for key in ("DongleId", "HardwareSerial"):
    params.remove(key)


def drive():
  """A steady highway drive at about 100 km/h behind a car, with gentle curves."""
  from openpilot.cereal import messaging
  pm = messaging.PubMaster(["carState", "carControl", "controlsState", "selfdriveState", "selfdriveStateSP",
                            "longitudinalPlan", "longitudinalPlanSP", "radarState", "carStateSP", "liveMapDataSP",
                            "pandaStates", "deviceState", "extrinsicsCalibration"])
  t0 = time.monotonic()
  while True:
    t = time.monotonic() - t0
    v = (100 + 4 * math.sin(t / 9)) * KPH
    a = 4 * KPH / 9 * math.cos(t / 9)
    steer = 3.5 * math.sin(t / 6) + 0.6 * math.sin(t / 1.7)
    curv = steer / 15.0 / 2.96 * math.pi / 180

    m = messaging.new_message("carState", valid=True)
    cs = m.carState
    cs.vEgo, cs.aEgo, cs.steeringAngleDeg, cs.steeringTorque = v, a, steer, 0.4 * math.sin(t / 3)
    cs.gearShifter = "drive"
    cs.canValid = True
    cs.cruiseState.enabled = cs.cruiseState.available = True
    cs.cruiseState.speed = 100 * KPH
    pm.send("carState", m)

    m = messaging.new_message("carControl", valid=True)
    m.carControl.latActive = m.carControl.longActive = m.carControl.enabled = True
    m.carControl.actuators.steeringAngleDeg = steer + 0.3 * math.sin(t / 2.3)
    pm.send("carControl", m)

    m = messaging.new_message("controlsState", valid=True)
    m.controlsState.curvature = curv
    m.controlsState.desiredCurvature = curv * 1.02
    d = m.controlsState.deprecated
    d.vEgo, d.aEgo, d.vCruise, d.vCruiseCluster = v, a, 100, 100
    pm.send("controlsState", m)

    m = messaging.new_message("selfdriveState", valid=True)
    m.selfdriveState.enabled = m.selfdriveState.active = m.selfdriveState.engageable = True
    m.selfdriveState.state = "enabled"
    pm.send("selfdriveState", m)

    m = messaging.new_message("selfdriveStateSP", valid=True)
    m.selfdriveStateSP.mads.enabled = m.selfdriveStateSP.mads.active = m.selfdriveStateSP.mads.available = True
    m.selfdriveStateSP.mads.state = "enabled"
    pm.send("selfdriveStateSP", m)

    m = messaging.new_message("longitudinalPlan", valid=True)
    m.longitudinalPlan.aTarget = a * 0.9
    pm.send("longitudinalPlan", m)

    m = messaging.new_message("longitudinalPlanSP", valid=True)
    m.longitudinalPlanSP.vTarget = v + 0.5
    r = m.longitudinalPlanSP.speedLimit.resolver
    r.speedLimit = r.speedLimitFinal = 100 * KPH
    r.speedLimitValid = True
    pm.send("longitudinalPlanSP", m)

    m = messaging.new_message("radarState", valid=True)
    lead = m.radarState.leadOne
    lead.present = lead.radar = True
    lead.dRel = 42 + 6 * math.sin(t / 11)
    lead.vLead = lead.vLeadK = v + 0.4 * math.cos(t / 11)
    lead.vRel = lead.vLead - v
    pm.send("radarState", m)

    m = messaging.new_message("carStateSP", valid=True)
    m.carStateSP.speedLimit = 100 * KPH
    pm.send("carStateSP", m)

    m = messaging.new_message("liveMapDataSP", valid=True)
    m.liveMapDataSP.speedLimit = 100 * KPH
    m.liveMapDataSP.speedLimitValid = True
    pm.send("liveMapDataSP", m)

    m = messaging.new_message("pandaStates", 1, valid=True)
    ps = m.pandaStates[0]
    ps.pandaType = "tres"
    ps.safetyModel = "teslaLegacy"
    ps.controlsAllowed = ps.ignitionLine = True
    ps.harnessStatus = "normal"
    ps.voltage, ps.current, ps.uptime = 13800, 1200, int(t) + 900
    pm.send("pandaStates", m)

    m = messaging.new_message("deviceState", valid=True)
    ds = m.deviceState
    ds.started = True
    ds.cpuUsagePercent = [38, 41, 35, 44, 30, 33, 29, 36]
    ds.memoryUsagePercent, ds.freeSpacePercent = 52, 71
    ds.maxTempC = 61.5
    ds.thermalStatus = "ok"
    pm.send("deviceState", m)

    m = messaging.new_message("extrinsicsCalibration", valid=True)
    c = m.extrinsicsCalibration
    c.calStatus, c.calPerc, c.validBlocks = "calibrated", 100, 20
    c.rpyCalib = [0.0, 0.021, -0.012]
    pm.send("extrinsicsCalibration", m)

    time.sleep(0.05)


def main():
  with OpenpilotPrefix("pitstopdemo"):
    from openpilot.common.params import Params
    set_params(Params())

    # PitStop's own files go to a temp folder, not /data/pitstop
    data = tempfile.mkdtemp(prefix="pitstop-demo-")
    import openpilot.pitstop.constants as constants
    constants.PITSTOP_DATA_DIR = data
    import openpilot.pitstop.server as server
    for name, module in list(sys.modules.items()):
      if name.startswith("openpilot.pitstop") and hasattr(module, "PITSTOP_DATA_DIR"):
        module.PITSTOP_DATA_DIR = data

    # The build as it reads on a device installed from the default branch, not this checkout's state
    import openpilot.pitstop.handlers as handlers
    real = handlers.get_build_metadata

    def demo_build():
      build = real()
      build.channel = "master"
      build.openpilot.is_dirty = False
      build.openpilot.git_origin = "https://github.com/P6g9YHK6/SunnyPilot-TeslaHW1.git"
      return build
    handlers.get_build_metadata = demo_build

    threading.Thread(target=drive, daemon=True).start()
    from aiohttp import web
    srv = server.PitStopServer()
    print(f"PitStop demo on http://127.0.0.1:{PORT}/", flush=True)
    web.run_app(srv.build_app(), host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
  main()
