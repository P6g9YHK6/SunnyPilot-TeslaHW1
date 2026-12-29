"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""

from openpilot.cereal import log, custom
from opendbc.car import structs
from openpilot.selfdrive.selfdrived.events import Events, ET
from openpilot.sunnypilot.selfdrive.selfdrived.events import EventsSP
from openpilot.sunnypilot.mads.helpers import MadsSteeringModeOnBrake
from openpilot.sunnypilot.mads.mads import ModularAssistiveDrivingSystem
from openpilot.sunnypilot.selfdrive.car.car_specific import CarSpecificEventsSP
from opendbc.sunnypilot.car.tesla.values import TeslaFlagsSP
from openpilot.common.test import OpenpilotTestCase

EventName = log.OnroadEvent.EventName
EventNameSP = custom.OnroadEventSP.EventName
ButtonType = structs.CarState.ButtonEvent.Type


def make_car_state(*buttons):
  cs = structs.CarState()
  cs.cruiseState.available = True
  cs.buttonEvents = [structs.CarState.ButtonEvent(type=t, pressed=p) for t, p in buttons]
  return cs


def make_mads(mocker, stalk=True):
  sd = mocker.MagicMock()
  sd.CP = structs.CarParams()
  sd.CP.brand = "tesla"
  sd.CP_SP = structs.CarParamsSP()
  sd.CP_SP.flags = TeslaFlagsSP.MADS_STALK.value if stalk else 0
  sd.params = mocker.MagicMock()
  sd.params.get_bool = mocker.MagicMock(side_effect=lambda k: {
    "Mads": True, "MadsMainCruiseAllowed": False,
    "DisengageOnAccelerator": True, "MadsUnifiedEngagementMode": True,
  }.get(k, False))
  sd.params.get = mocker.MagicMock(return_value=MadsSteeringModeOnBrake.REMAIN_ACTIVE)
  sd.events = Events()
  sd.events_sp = EventsSP()
  sd.enabled = False
  sd.enabled_prev = False
  sd.CS_prev = make_car_state()

  mads = ModularAssistiveDrivingSystem(sd)
  mads.enabled_toggle = True
  return mads, sd


class TestStalkSwitching(OpenpilotTestCase):
  def test_only_with_the_stalk_flag(self, mocker):
    assert make_mads(mocker)[0].stalk_switching
    assert not make_mads(mocker, stalk=False)[0].stalk_switching

  def test_engaging_cruise_is_cruise_only(self, mocker):
    # unified engagement would bring steering along, the stalk scheme never does
    for stalk, steering in ((True, False), (False, True)):
      mads, sd = make_mads(mocker, stalk)
      sd.enabled = True
      sd.events.add(EventName.pcmEnable)
      mads.update_events(make_car_state())
      assert sd.events.has(EventName.pcmEnable) == steering
      assert not sd.events_sp.has(EventNameSP.lkasEnable)

  def test_steering_press_only_turns_steering_on(self, mocker):
    for cruise in (False, True):
      mads, sd = make_mads(mocker)
      sd.enabled = sd.enabled_prev = cruise
      mads.update_events(make_car_state((ButtonType.lkas, True)))
      assert sd.events_sp.has(EventNameSP.lkasEnable)

      # pressing again with steering on changes nothing
      mads, sd = make_mads(mocker)
      mads.enabled = True
      sd.enabled = sd.enabled_prev = cruise
      mads.update_events(make_car_state((ButtonType.lkas, True)))
      assert not sd.events_sp.has(EventNameSP.lkasEnable)
      assert not sd.events_sp.has(EventNameSP.lkasDisable)
      assert not sd.events_sp.has(EventNameSP.manualSteeringRequired)

  def test_push_turns_steering_off(self, mocker):
    for cruise in (False, True):
      mads, sd = make_mads(mocker)
      mads.enabled = True
      sd.enabled = sd.enabled_prev = cruise
      mads.update_events(make_car_state((ButtonType.cancel, True)))
      assert sd.events_sp.has(EventNameSP.lkasDisable)

      # the release, or a push with steering already off, adds nothing
      mads, sd = make_mads(mocker)
      sd.enabled_prev = True
      mads.update_events(make_car_state((ButtonType.cancel, False), (ButtonType.cancel, True)))
      assert not sd.events_sp.has(EventNameSP.lkasDisable)
      assert not sd.events_sp.has(EventNameSP.manualLongitudinalRequired)

  def test_old_toggle_without_the_flag(self, mocker):
    mads, sd = make_mads(mocker, stalk=False)
    mads.enabled = True
    mads.update_events(make_car_state((ButtonType.lkas, True)))
    assert sd.events_sp.has(EventNameSP.lkasDisable)


class TestFeedback(OpenpilotTestCase):
  def _steering_joins(self, mocker, stalk, cruise):
    mads, sd = make_mads(mocker, stalk)
    sd.initialized = True
    sd.state_machine.current_alert_types = []
    sd.enabled = sd.enabled_prev = cruise
    mads.update(make_car_state((structs.CarState.ButtonEvent.Type.lkas, True)))
    return mads, sd

  def test_engage_sound_when_steering_joins_cruise(self, mocker):
    mads, sd = self._steering_joins(mocker, stalk=True, cruise=True)
    assert mads.enabled
    assert ET.ENABLE in sd.state_machine.current_alert_types

  def test_no_extra_sound_without_cruise(self, mocker):
    # with cruise off the MADS state machine already adds it once
    mads, sd = self._steering_joins(mocker, stalk=True, cruise=False)
    assert mads.enabled
    assert sd.state_machine.current_alert_types.count(ET.ENABLE) == 1


class TestSteeringFaultWhileOff(OpenpilotTestCase):
  FAULTS = (EventName.steerTempUnavailable, EventName.steerTempUnavailableSilent)

  def _run(self, mocker, stalk=True, steering=False, disabling=False, mads_on=True, coop=False):
    mads, sd = make_mads(mocker, stalk)
    mads.enabled_toggle = mads_on
    if coop:
      mads.CP_SP.flags |= TeslaFlagsSP.COOP_STEERING.value
    mads.enabled = steering
    for e in self.FAULTS:
      sd.events.add(e)
    if disabling:
      sd.events_sp.add(EventNameSP.lkasDisable)
    mads.remove_steering_faults_while_off()
    return [sd.events.has(e) for e in self.FAULTS]

  def test_ignored_with_steering_off(self, mocker):
    assert self._run(mocker) == [False, False]

  def test_ignored_on_the_frame_steering_ends(self, mocker):
    assert self._run(mocker, steering=True, disabling=True) == [False, False]

  def test_kept_with_steering_on(self, mocker):
    assert self._run(mocker, steering=True) == [True, True]

  def test_kept_without_the_flag(self, mocker):
    assert self._run(mocker, stalk=False) == [True, True]

  def test_kept_with_mads_and_coop_steering_off(self, mocker):
    # the turn ends everything then, so the fault must still warn and soft disable
    assert self._run(mocker, mads_on=False) == [True, True]

  def test_ignored_with_coop_steering_and_mads_off(self, mocker):
    assert self._run(mocker, mads_on=False, coop=True) == [False, False]


class TestWheelTurn(OpenpilotTestCase):
  def _run(self, flags, mads_on=True):
    CP = structs.CarParams()
    CP.brand = "tesla"
    CP_SP = structs.CarParamsSP()
    CP_SP.flags = flags
    events = Events()
    events.add(EventName.steerDisengage)
    return events, CarSpecificEventsSP(CP, CP_SP, mads_on).update(structs.CarState(), events)

  def test_firm_turn_only_ends_steering(self):
    events, events_sp = self._run(TeslaFlagsSP.MADS_STALK.value)
    assert not events.has(EventName.steerDisengage)
    assert events_sp.has(EventNameSP.lkasDisable)

  def test_firm_turn_ends_everything_with_mads_and_coop_steering_off(self):
    # openpilot used to stay in overriding here and keep steering against the driver
    events, events_sp = self._run(TeslaFlagsSP.MADS_STALK.value, mads_on=False)
    assert events.has(EventName.steerDisengage)
    assert not events_sp.has(EventNameSP.lkasDisable)

  def test_hard_turn_ends_nothing_at_once_with_coop_steering(self):
    for mads_on in (True, False):
      events, events_sp = self._run(TeslaFlagsSP.MADS_STALK.value | TeslaFlagsSP.COOP_STEERING.value, mads_on=mads_on)
      assert not events.has(EventName.steerDisengage)
      assert not events_sp.has(EventNameSP.lkasDisable)

  def test_firm_turn_ends_everything_without_the_flag(self):
    events, events_sp = self._run(0)
    assert events.has(EventName.steerDisengage)
    assert not events_sp.has(EventNameSP.lkasDisable)


class TestWheelTakeover(OpenpilotTestCase):
  FAULT = EventName.steerTempUnavailable

  def _mads(self, mocker, mads_on=True, flags=TeslaFlagsSP.COOP_STEERING.value):
    _, sd = make_mads(mocker)
    sd.CP_SP.flags |= flags
    mads = ModularAssistiveDrivingSystem(sd)
    mads.enabled_toggle = mads_on
    mads.enabled = mads_on
    sd.enabled = True
    self.CC = structs.CarControl(latActive=True)
    sd.sm = {'carControl': self.CC}
    return mads, sd

  def _run(self, mads, sd, seconds, torque=0.0, hard=False, off_line=20.0):
    """Returns when steering ended, or None, and whether the EPAS fault ever got through."""
    fault_seen = False
    self.CC.latActive = not hard  # the EPAS drops out
    self.CC.actuators.steeringAngleDeg = off_line
    for i in range(round(seconds * 100)):
      sd.events.clear()
      sd.events_sp.clear()
      cs = make_car_state()
      cs.steeringTorque, cs.steeringDisengage = torque, hard
      if hard:
        sd.events.add(self.FAULT)
      mads.update_wheel_takeover(cs)
      mads.remove_steering_faults_while_off()
      fault_seen |= sd.events.has(self.FAULT)
      if sd.events_sp.has(EventNameSP.lkasDisable) or sd.events.has(EventName.steerDisengage):
        return i / 100, fault_seen
    return None, fault_seen

  def test_short_takeover_keeps_steering_on(self, mocker):
    for mads_on in (True, False):
      mads, sd = self._mads(mocker, mads_on)
      assert self._run(mads, sd, 2.0, 4.0, hard=True) == (None, False)
      assert self._run(mads, sd, 10.0, 2.0) == (None, False)  # holding a curve
      assert mads.wheel_takeover.held
      assert self._run(mads, sd, 0.3) == (None, False)
      assert not mads.wheel_takeover.held
      assert self._run(mads, sd, 20.0) == (None, False)

  def test_long_takeover_ends_steering_only(self, mocker):
    mads, sd = self._mads(mocker)
    ended, fault = self._run(mads, sd, 20.0, 4.0, hard=True)
    assert abs(ended - 15.0) < 0.05
    assert not fault
    assert not sd.events.has(EventName.steerDisengage)

  def test_long_takeover_ends_everything_with_mads_off(self, mocker):
    mads, sd = self._mads(mocker, mads_on=False)
    ended, _ = self._run(mads, sd, 20.0, 4.0, hard=True)
    assert abs(ended - 15.0) < 0.05
    assert sd.events.has(EventName.steerDisengage)

  def test_real_fault_still_warns(self, mocker):
    mads, sd = self._mads(mocker)
    self._run(mads, sd, 0.5, 4.0, hard=True)
    self._run(mads, sd, 1.1)
    sd.events.add(self.FAULT)
    mads.remove_steering_faults_while_off()
    assert sd.events.has(self.FAULT)

  def test_nothing_without_coop_steering(self, mocker):
    mads, sd = self._mads(mocker, flags=0)
    assert mads.wheel_takeover is None
    assert self._run(mads, sd, 6.0, 4.0, hard=True) == (None, True)

  def test_stalk_pull_ends_the_takeover_with_hands_on(self, mocker):
    mads, sd = self._mads(mocker)
    self._run(mads, sd, 2.0, 4.0, hard=True)
    self._run(mads, sd, 1.0, 2.0)
    assert mads.wheel_takeover.held
    cs = make_car_state((ButtonType.lkas, True))
    cs.steeringTorque = 2.0
    mads.update_wheel_takeover(cs)
    assert not mads.wheel_takeover.held
    assert self._run(mads, sd, 20.0, 2.0) == (None, False)
    assert not mads.wheel_takeover.held

  def test_following_the_line_ends_the_takeover_with_hands_on(self, mocker):
    mads, sd = self._mads(mocker)
    assert self._run(mads, sd, 2.0, 4.0, hard=True) == (None, False)
    assert self._run(mads, sd, 1.1, 2.0, off_line=0.0) == (None, False)
    assert not mads.wheel_takeover.held
    assert self._run(mads, sd, 20.0, 2.0, off_line=0.0) == (None, False)
