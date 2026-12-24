import numpy as np
from opendbc.can import CANPacker
from opendbc.car import Bus
from opendbc.car.lateral import apply_steer_angle_limits_vm, get_max_angle_delta_vm
from opendbc.car.interfaces import CarControllerBase
from opendbc.car.tesla.teslacan import TeslaCAN
from opendbc.car.tesla.teslacan_legacy import TeslaCANRaven
from opendbc.car.tesla.values import CarControllerParams, CANBUS, LEGACY_CARS, CAR
from opendbc.car.vehicle_model import VehicleModel
from opendbc.sunnypilot.car.tesla.coop_steering import CoopSteeringCarController
from opendbc.sunnypilot.car.tesla.set_speed_follow import SetSpeedFollowController
from opendbc.sunnypilot.car.tesla.ap_status_relay import ApStatusRelay
from opendbc.sunnypilot.car.tesla.autopilot_off_relay import AutopilotOffRelay
from opendbc.sunnypilot.car.tesla.auto_height import AutoHeight, heights_from_params
from opendbc.sunnypilot.car.tesla.steer_handover import SteerHandover
from opendbc.sunnypilot.car.tesla.values import TeslaFlagsSP


def get_safety_CP():
  # We use the TESLA_MODEL_Y platform for lateral limiting to match safety
  # A Model 3 at 40 m/s using the Model Y limits sees a <0.3% difference in max angle (from curvature factor)
  from opendbc.car.tesla.interface import CarInterface
  return CarInterface.get_non_essential_params("TESLA_MODEL_Y")


class CarController(CarControllerBase, CoopSteeringCarController):
  def __init__(self, dbc_names, CP, CP_SP):
    CarControllerBase.__init__(self, dbc_names, CP, CP_SP)
    CoopSteeringCarController.__init__(self)
    self.apply_angle_last = 0
    self.steer_active = False  # the last steering command was active
    self.packer = CANPacker(dbc_names[Bus.party])
    self.tesla_can = TeslaCAN(CP, self.packer)

    # Vehicle model used for lateral limiting
    self.VM = VehicleModel(get_safety_CP())

    if CP.carFingerprint in LEGACY_CARS:
      if CP.carFingerprint in (CAR.TESLA_MODEL_S_HW1, CAR.TESLA_MODEL_X_HW1,):
        CANBUS.powertrain = CANBUS.party
        CANBUS.autopilot_powertrain = CANBUS.autopilot_party

      self.packers = {CANBUS.party: CANPacker(dbc_names[Bus.party]), CANBUS.powertrain: CANPacker(dbc_names[Bus.pt])}
      self.tesla_can = TeslaCANRaven(self.packers)
      from opendbc.car.tesla.interface import CarInterface
      self.VM = VehicleModel(CarInterface.get_non_essential_params("TESLA_MODEL_S_HW3"))

    self.set_speed_follow = None
    if CP_SP.flags & TeslaFlagsSP.SET_SPEED_FOLLOW:
      self.set_speed_follow = SetSpeedFollowController(CANPacker(dbc_names[Bus.party]))

    self.ap_status_relay = None
    self.autopilot_off_relay = None
    self.steer_handover = None
    if CP.carFingerprint in (CAR.TESLA_MODEL_S_HW1, CAR.TESLA_MODEL_X_HW1):
      self.ap_status_relay = ApStatusRelay(CANPacker(dbc_names[Bus.party]))
      self.autopilot_off_relay = AutopilotOffRelay(CANPacker(dbc_names[Bus.party]))
      # on HW1 the Cooperative Steering setting means this: ease in on engage, give the wheel back on a firm push
      if CP_SP.flags & TeslaFlagsSP.COOP_STEERING:
        self.steer_handover = SteerHandover()

    self.auto_height = AutoHeight() if CP_SP.flags & TeslaFlagsSP.AUTO_HEIGHT else None

  def update(self, CC, CC_SP, CS, now_nanos):
    CoopSteeringCarController.update_coop_steering(self, self.CP_SP)
    actuators = CC.actuators
    can_sends = []

    # Tesla EPS enforces disabling steering on heavy lateral override force.
    # When enabling in a tight curve, we wait until user reduces steering force to start steering.
    # Canceling is done on rising edge and is handled generically with CC.cruiseControl.cancel
    lat_active = CC.latActive and CS.hands_on_level < 3

    if self.frame % 2 == 0:
      # HW1: wait for quiet hands, ease in, and give the wheel back on a firm push
      steer_active, rate_share = lat_active, 1.0
      if self.steer_handover is not None:
        steer_allowed, rate_share = self.steer_handover.update(lat_active, CS.out.steeringTorque)
        steer_active = lat_active and steer_allowed
      self.steer_active = steer_active

      # Angular rate limit based on speed
      angle_last = self.apply_angle_last
      self.apply_angle_last = apply_steer_angle_limits_vm(actuators.steeringAngleDeg, self.apply_angle_last, CS.out.vEgoRaw, CS.out.steeringAngleDeg,
                                                          steer_active, CarControllerParams, self.VM)
      if steer_active and rate_share < 1.0:
        full_step = min(get_max_angle_delta_vm(max(CS.out.vEgoRaw, 1), self.VM, CarControllerParams),
                        CarControllerParams.ANGLE_LIMITS.MAX_ANGLE_RATE)
        step = full_step * rate_share
        self.apply_angle_last = float(np.clip(self.apply_angle_last, angle_last - step, angle_last + step))

      if self.CP.carFingerprint in LEGACY_CARS:
        cntr = (self.frame // 2) % 16
        can_sends.append(self.tesla_can.create_steering_control(cntr, self.apply_angle_last, steer_active))
      else:
        can_sends.append(self.tesla_can.create_steering_control(self.apply_angle_last, lat_active, self.coop_steering.control_type))

    if self.frame % 10 == 0 and self.CP.carFingerprint not in (CAR.TESLA_MODEL_S_HW1, CAR.TESLA_MODEL_X_HW1,):
      cntr = (self.frame // 10) % 16
      can_sends.append(self.tesla_can.create_steering_allowed(cntr))

    # Longitudinal control
    if self.CP.openpilotLongitudinalControl:
      if self.frame % 4 == 0:
        state = 13 if CC.cruiseControl.cancel else 4  # 4=ACC_ON, 13=ACC_CANCEL_GENERIC_SILENT
        accel = float(np.clip(actuators.accel, CarControllerParams.ACCEL_MIN, CarControllerParams.ACCEL_MAX))
        cntr = (self.frame // 4) % 8
        if self.CP.carFingerprint in LEGACY_CARS:
          can_sends.append(self.tesla_can.create_longitudinal_command(state, accel, cntr, CS.out.vEgo, CC.longActive, CS.out.gasPressed))
        else:
          can_sends.append(self.tesla_can.create_longitudinal_command(state, accel, cntr, CS.out.vEgo, CC.longActive))

    else:
      # Increment counter so cancel is prioritized even without openpilot longitudinal
      if CC.cruiseControl.cancel:
        cntr = (CS.das_control["DAS_controlCounter"] + 1) % 8
        if self.CP.carFingerprint in LEGACY_CARS:
          can_sends.append(self.tesla_can.create_longitudinal_command(13, 0, cntr, CS.out.vEgo, False, CS.out.gasPressed))
        else:
          can_sends.append(self.tesla_can.create_longitudinal_command(13, 0, cntr, CS.out.vEgo, False))

    # The car's cruise set speed follows the speed limit (HW1)
    if self.set_speed_follow is not None:
      can_sends.extend(self.set_speed_follow.update(CC_SP.intelligentCruiseButtonManagement, CS))

    # No side collision alarm on the cluster for openpilot's own steering (HW1), but keep it while the driver has the wheel
    if self.ap_status_relay is not None:
      can_sends.extend(self.ap_status_relay.update(CS, lat_active and self.steer_active))

    # No "Autopilot is disabled" on the cluster for a double stalk pull (HW1)
    if self.autopilot_off_relay is not None:
      can_sends.extend(self.autopilot_off_relay.update(CS, CC.enabled or CC.latActive))

    # The air suspension's height on the shifts into Park and Drive (HW1)
    if self.auto_height is not None:
      park_height, drive_height = heights_from_params(CC_SP.params)
      engaged = CC.enabled or CC.latActive or CC_SP.mads.enabled
      can_sends.extend(self.auto_height.update(CS.out.gearShifter, CS.out.vEgo, CS.out.gasPressed, engaged, CS.height_screen_frame,
                                               CS.height_screen_age_s, CS.height_screen_first_bytes, park_height, drive_height))
      CS.auto_height_status = (True, self.auto_height.height, self.auto_height.result)

    # TODO: HUD control
    new_actuators = actuators.as_builder()
    new_actuators.steeringAngleDeg = self.apply_angle_last

    self.frame += 1
    return new_actuators, can_sends
