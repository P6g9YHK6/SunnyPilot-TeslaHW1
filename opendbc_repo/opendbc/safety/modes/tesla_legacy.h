#ifndef SAFETY_MODES_TESLA_LEGACY_H
#define SAFETY_MODES_TESLA_LEGACY_H

#include "opendbc/safety/declarations.h"

static uint8_t tesla_legacy_stw_crc(const uint8_t *dat) {
  uint8_t crc = 0xFFU;  // CRC-8 SAE J1850 over bytes 0-6
  for (int i = 0; i < 7; i++) {
    crc = crc8_update(crc, dat[i], 0x1DU);
  }
  return crc ^ 0xFFU;
}

static bool tesla_legacy_stw_press_valid(const CANPacket_t *msg) {
  const uint8_t lever = msg->data[0] & 0x3FU;
  const bool lever_ok = (lever == 4U) || (lever == 8U) || (lever == 16U) || (lever == 32U);  // UP_2ND, DN_2ND, UP_1ST, DN_1ST
  const bool driver_idle = (safety.tesla_legacy_stw_last[0] & 0x3FU) == 0U;

  bool same = (msg->data[0] & 0xC0U) == (safety.tesla_legacy_stw_last[0] & 0xC0U);
  for (int i = 1; i < 6; i++) {
    same = same && (msg->data[i] == safety.tesla_legacy_stw_last[i]);
  }
  same = same && ((msg->data[6] & 0x0FU) == (safety.tesla_legacy_stw_last[6] & 0x0FU));

  const uint8_t counter_next = ((safety.tesla_legacy_stw_last[6] >> 4) + 1U) & 0x0FU;
  const bool counter_ok = (msg->data[6] >> 4) == counter_next;
  const bool crc_ok = msg->data[7] == tesla_legacy_stw_crc(msg->data);

  return safety_setup.tesla_legacy_set_speed_follow && safety.tesla_legacy_stw_token && safety.controls_allowed && safety.tesla_legacy_cruise_engaged &&
         lever_ok && driver_idle && same && counter_ok && crc_ok;
}

static void tesla_legacy_rx_hook(const CANPacket_t *msg) {

  // Steering angle: (0.1 * val) - 819.2 in deg.
  if (!safety_setup.tesla_legacy_external_panda && (msg->bus == 0U) && (msg->addr == 0x370U)) {
    // Store it 1/10 deg to match steering request
    const int angle_meas_new = (((msg->data[4] & 0x3FU) << 8) | msg->data[5]) - 8192U;
    update_sample(&safety.angle_meas, angle_meas_new);

    const int hands_on_level = msg->data[4] >> 6;  // handsOnLevel
    const int eac_status = msg->data[6] >> 5;      // eacStatus
    const int eac_error_code = msg->data[2] >> 4;  // eacErrorCode

    // Disengage on normal user override, or if high angle rate fault from user overriding extremely quickly
    const bool wheel_disengage = (hands_on_level >= 3) || ((eac_status == 0) && (eac_error_code == 9));
    if (safety_setup.tesla_legacy_mads_stalk) {
      // HW1 stalk scheme: only steering ends, cruise stays
      if (wheel_disengage && !safety.tesla_legacy_wheel_disengage_prev) {
        mads_exit_controls(MADS_DISENGAGE_REASON_STEERING_DISENGAGE);
      }
      safety.tesla_legacy_wheel_disengage_prev = wheel_disengage;
      safety.steering_disengage = false;
    } else {
      safety.steering_disengage = wheel_disengage;
    }
  }

  // Vehicle speed (ESP_B: ESP_vehicleSpeed)
  if ((!safety_setup.tesla_legacy_external_panda) && (msg->bus == safety_setup.tesla_legacy_chassis_bus) && (msg->addr == 0x155U)) {
    // Vehicle speed: (0.01 * val) * KPH_TO_MS
    float speed = ((msg->data[6] | (msg->data[5] << 8)) * 0.01) * KPH_TO_MS;
    UPDATE_VEHICLE_SPEED(speed);
  }

  // Gas pressed
  if ((safety_setup.tesla_legacy_external_panda || safety_setup.tesla_legacy_hw1) && (msg->bus == 0U) && (msg->addr == safety_setup.tesla_legacy_di_torque1_msg)) {
    safety.gas_pressed = msg->data[6] != 0U;
  }

  if (((safety_setup.tesla_legacy_external_panda) && (msg->bus == 0U) && (msg->addr == 0x1f8U)) ||
     ((!safety_setup.tesla_legacy_external_panda) && (msg->bus == safety_setup.tesla_legacy_chassis_bus) && (msg->addr == 0x20aU))) {
    safety.brake_pressed = (((msg->data[0] & 0x0CU) >> 2) != 1U);
  }

  // Cruise
  if (((safety_setup.tesla_legacy_external_panda) && (msg->bus == 0U) && (msg->addr == 0x256U)) ||
     ((!safety_setup.tesla_legacy_external_panda) && (msg->bus == safety_setup.tesla_legacy_chassis_bus) && (msg->addr == 0x368U))) {
      // Cruise state
      int cruise_state = (msg->data[1] >> 4) & 0x07U;
      bool cruise_engaged = (cruise_state == 2) ||  // ENABLED
                            (cruise_state == 3) ||  // STANDSTILL
                            (cruise_state == 4) ||  // OVERRIDE
                            (cruise_state == 6) ||  // PRE_FAULT
                            (cruise_state == 7);    // PRE_CANCEL
      safety.vehicle_moving = cruise_state != 3; // STANDSTILL
      safety.tesla_legacy_cruise_engaged = cruise_engaged;
      pcm_cruise_check(cruise_engaged);
   }

  // STW_ACTN_RQ: the latest real frame, which a set speed press must copy
  if (safety_setup.tesla_legacy_set_speed_follow && (msg->bus == 0U) && (msg->addr == 0x45U)) {
    for (int i = 0; i < 8; i++) {
      safety.tesla_legacy_stw_last[i] = msg->data[i];
    }
    safety.tesla_legacy_stw_token = true;
  }

  // STW_ACTN_RQ: SpdCtrlLvr_Stat and VSL_Enbl_Rq (the side button)
  if (safety_setup.tesla_legacy_mads_stalk && (msg->bus == 0U) && (msg->addr == 0x45U)) {
    const bool stalk_rwd = (msg->data[0] & 0x3FU) == 2U;  // RWD (pull)
    if (!stalk_rwd) {
      safety.tesla_legacy_stalk_pull_pressed = false;
    } else if (!safety.tesla_legacy_stalk_rwd_prev && safety.tesla_legacy_cruise_engaged) {
      safety.tesla_legacy_stalk_pull_pressed = true;
    } else {
    }
    safety.tesla_legacy_stalk_rwd_prev = stalk_rwd;

    const bool side_button = GET_BIT(msg, 6U);
    const bool side_pressed = safety.tesla_legacy_side_button_seen && (side_button != safety.tesla_legacy_side_button_prev);
    safety.tesla_legacy_side_button_seen = true;
    safety.tesla_legacy_side_button_prev = side_button;

    safety.mads_button_press = (safety.tesla_legacy_stalk_pull_pressed || side_pressed) ? MADS_BUTTON_PRESSED : MADS_BUTTON_NOT_PRESSED;
  }

  if (msg->bus == 2U) {
    // DAS_control
    if ((safety_setup.tesla_legacy_external_panda || safety_setup.tesla_legacy_hw1) && msg->addr == safety_setup.tesla_legacy_das_control_msg) {
      // "AEB_ACTIVE"
      safety.tesla_legacy_stock_aeb = (msg->data[2] & 0x03U) == 1U;
    }

    // DAS_steeringControl
    if (!safety_setup.tesla_legacy_external_panda && msg->addr == 0x488U) {
      int steering_control_type = msg->data[2] >> 6;
      bool tesla_legacy_stock_lkas_now = steering_control_type == 2;  // "LANE_KEEP_ASSIST"

      // Only consider rising edges while controls are not allowed
      if (tesla_legacy_stock_lkas_now && !safety.tesla_legacy_stock_lkas_prev && !safety.controls_allowed) {
        safety.tesla_legacy_stock_lkas = true;
      }
      if (!tesla_legacy_stock_lkas_now) {
        safety.tesla_legacy_stock_lkas = false;
      }
      safety.tesla_legacy_stock_lkas_prev = tesla_legacy_stock_lkas_now;
    }
  }
}


static bool tesla_legacy_tx_hook(const CANPacket_t *msg) {
  const AngleSteeringLimits TESLA_STEERING_LIMITS = {
    .max_angle = 3600,  // 360 deg, EPAS faults above this
    .angle_deg_to_can = 10,
    .frequency = 50U,
  };

  // NOTE: based off TESLA_MODEL_S_HW3 to match openpilot
  const AngleSteeringParams TESLA_LEGACY_STEERING_PARAMS = {
    .slip_factor = -0.0005666493436310427,  // calc_slip_factor(VM)
    .steer_ratio = 15.,
    .wheelbase = 2.96,
  };

  const LongitudinalLimits TESLA_LONG_LIMITS = {
    .max_accel = 425,       // 2 m/s^2
    .min_accel = 288,       // -3.48 m/s^2
    .inactive_accel = 375,  // 0. m/s^2
  };

  bool tx = true;
  bool violation = false;

  // Steering control: (0.1 * val) - 1638.35 in deg.
  if (!safety_setup.tesla_legacy_external_panda && (msg->addr == 0x488U)) {
    // We use 1/10 deg as a unit here
    int raw_angle_can = ((msg->data[0] & 0x7FU) << 8) | msg->data[1];
    int desired_angle = raw_angle_can - 16384;
    int steer_control_type = msg->data[2] >> 6;
    bool steer_control_enabled = steer_control_type == 1;  // ANGLE_CONTROL

    if (steer_angle_cmd_checks_vm(desired_angle, steer_control_enabled, TESLA_STEERING_LIMITS, TESLA_LEGACY_STEERING_PARAMS)) {
      violation = true;
    }

    bool valid_steer_control_type = (steer_control_type == 0) ||  // NONE
                                    (steer_control_type == 1);    // ANGLE_CONTROL
    if (!valid_steer_control_type) {
      violation = true;
    }

    if (safety.tesla_legacy_stock_lkas) {
      // Don't allow any steering commands when stock LKAS is active
      violation = true;
    }
  }

  // DAS_control: longitudinal control message
  if ((safety_setup.tesla_legacy_external_panda || safety_setup.tesla_legacy_hw1) && (msg->addr == safety_setup.tesla_legacy_das_control_msg)) {
    // No AEB events may be sent by openpilot
    int aeb_event = msg->data[2] & 0x03U;
    if (aeb_event != 0) {
      violation = true;
    }

    // Don't send long/cancel messages when the stock AEB system is active
    if (safety.tesla_legacy_stock_aeb) {
      violation = true;
    }

    int raw_accel_max = ((msg->data[6] & 0x1FU) << 4) | (msg->data[5] >> 4);
    int raw_accel_min = ((msg->data[5] & 0x0FU) << 5) | (msg->data[4] >> 3);

    if (safety_setup.tesla_legacy_hw1_stock_long) {
      // Can only send cancel longitudinal messages when not controlling longitudinal
      int acc_state = msg->data[1] >> 4;
      if (acc_state != 13) {  // ACC_CANCEL_GENERIC_SILENT
        violation = true;
      }

      // No actuation is allowed when not controlling longitudinal
      if ((raw_accel_max != TESLA_LONG_LIMITS.inactive_accel) || (raw_accel_min != TESLA_LONG_LIMITS.inactive_accel)) {
        violation = true;
      }
    }

    // Prevent both acceleration from being negative, as this could cause the car to reverse after coming to standstill
    if ((raw_accel_max < TESLA_LONG_LIMITS.inactive_accel) && (raw_accel_min < TESLA_LONG_LIMITS.inactive_accel)) {
      violation = true;
    }

    // Don't allow any acceleration limits above the safety limits
    violation |= longitudinal_accel_checks(raw_accel_max, TESLA_LONG_LIMITS);
    violation |= longitudinal_accel_checks(raw_accel_min, TESLA_LONG_LIMITS);
  }

  // STW_ACTN_RQ: set speed follow presses only
  if (msg->addr == 0x45U) {
    if (tesla_legacy_stw_press_valid(msg)) {
      safety.tesla_legacy_stw_token = false;
    } else {
      violation = true;
    }
  }

  if (violation) {
    tx = false;
  }

  // Once openpilot is sending DAS_control, the stock one can be blocked without a gap (see the fwd hook)
  if (tx && (msg->addr == safety_setup.tesla_legacy_das_control_msg)) {
    safety.tesla_legacy_das_control_sent = true;
  }

  return tx;
}

static bool tesla_legacy_fwd_hook(int bus_num, int addr) {
  bool block_msg = false;

  if (bus_num == 2) {
    // APS_eacMonitor
    if (!safety_setup.tesla_legacy_external_panda && !safety_setup.tesla_legacy_hw1 && (addr == 0x27dU)) {
      block_msg = true;
    }

    // DAS_steeringControl
    if (!safety_setup.tesla_legacy_external_panda && (addr == 0x488U) && !safety.tesla_legacy_stock_lkas) {
      block_msg = true;
    }

    // DAS_control
    // HW1: keep forwarding the stock DAS_control until openpilot sends its own. Blocking it as soon as the
    // relay switches leaves the car without DAS_control until openpilot's first frame; a gap of ~250 ms
    // or more makes the AP1 ECU latch an AEB fault (DAS_w009) until the car restarts.
    bool das_control_replaced = !safety_setup.tesla_legacy_hw1 || safety.tesla_legacy_das_control_sent;
    if ((safety_setup.tesla_legacy_external_panda || safety_setup.tesla_legacy_hw1) && ((uint32_t)addr == safety_setup.tesla_legacy_das_control_msg) && !safety.tesla_legacy_stock_aeb && !safety_setup.tesla_legacy_hw1_stock_long && das_control_replaced) {
      block_msg = true;
    }
  }

  return block_msg;
}

static safety_config tesla_legacy_init(uint16_t param) {
  const int TESLA_FLAG_LONG_CONTROL = 1;
  const int TESLA_FLAG_EXTERNAL_PANDA = 4;
  const int TESLA_FLAG_HW1 = 8;
  const int TESLA_FLAG_HW2 = 16;
  const int TESLA_FLAG_HW3 = 32;
  const uint16_t TESLA_PARAM_SP_MADS_STALK = 16;
  const uint16_t TESLA_PARAM_SP_SET_SPEED_FOLLOW = 32;

  // Extract flags
  safety_setup.tesla_legacy_external_panda = GET_FLAG(param, TESLA_FLAG_EXTERNAL_PANDA);
  safety_setup.tesla_legacy_hw1 = GET_FLAG(param, TESLA_FLAG_HW1);
  safety_setup.tesla_legacy_hw2 = GET_FLAG(param, TESLA_FLAG_HW2);
  safety_setup.tesla_legacy_hw3 = GET_FLAG(param, TESLA_FLAG_HW3);
  safety_setup.tesla_legacy_hw1_stock_long = safety_setup.tesla_legacy_hw1 && !GET_FLAG(param, TESLA_FLAG_LONG_CONTROL);
  safety_setup.tesla_legacy_mads_stalk = safety_setup.tesla_legacy_hw1 && GET_FLAG(safety_setup.current_safety_param_sp, TESLA_PARAM_SP_MADS_STALK);
  safety_setup.tesla_legacy_set_speed_follow = safety_setup.tesla_legacy_hw1 && GET_FLAG(safety_setup.current_safety_param_sp, TESLA_PARAM_SP_SET_SPEED_FOLLOW);

  // Initialize state variables
  safety.tesla_legacy_stock_aeb = false;
  safety.tesla_legacy_stock_lkas = false;
  safety.tesla_legacy_stock_lkas_prev = false;
  safety.tesla_legacy_cruise_engaged = false;
  safety.tesla_legacy_stalk_rwd_prev = false;
  safety.tesla_legacy_stalk_pull_pressed = false;
  safety.tesla_legacy_side_button_seen = false;
  safety.tesla_legacy_side_button_prev = false;
  safety.tesla_legacy_wheel_disengage_prev = false;
  safety.tesla_legacy_stw_token = false;
  safety.tesla_legacy_das_control_sent = false;
  for (int i = 0; i < 8; i++) {
    safety.tesla_legacy_stw_last[i] = 0U;
  }
  safety_setup.tesla_legacy_chassis_bus = 0U;
  safety_setup.tesla_legacy_di_torque1_msg = 0x106U;

  // Set DAS control message address
  safety_setup.tesla_legacy_das_control_msg = safety_setup.tesla_legacy_external_panda ? 0x2bfU : 0x2b9U;

  // Define message arrays (keeping them as is)
  static const CanMsg TESLA_TX_LEGACY_MSGS[] = {
    {0x488, 0, 4, .check_relay = true, .disable_static_blocking = true},  // DAS_steeringControl
    {0x27D, 0, 3, .check_relay = true, .disable_static_blocking = true},  // APS_eacMonitor
  };

  static const CanMsg TESLA_LEGACY_PT_MSGS[] = {
    {0x2bf, 0, 8, .check_relay = true, .disable_static_blocking = true},  // DAS_control
  };

  static const CanMsg TESLA_TX_LEGACY_HW1_MSGS[] = {
    {0x488, 0, 4, .check_relay = true, .disable_static_blocking = true},  // DAS_steeringControl
    {0x2b9, 0, 8, .check_relay = true, .disable_static_blocking = true},  // DAS_control
    {0x45, 0, 8, .check_relay = false},                                   // STW_ACTN_RQ (set speed follow)
  };

  static const CanMsg TESLA_TX_LEGACY_HW1_STOCK_LONG_MSGS[] = {
    {0x488, 0, 4, .check_relay = true, .disable_static_blocking = true},  // DAS_steeringControl
    {0x2b9, 0, 8, .check_relay = false, .disable_static_blocking = true},  // DAS_control (for cancel)
    {0x45, 0, 8, .check_relay = false},                                    // STW_ACTN_RQ (set speed follow)
  };

  // Define RX check arrays (keeping them as is)
  static RxCheck tesla_legacy_pt_rx_checks[] = {
    {.msg = {{0x106, 0, 8, 100U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},  // DI_torque1
    {.msg = {{0x1f8, 0, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // BrakeMessage
    {.msg = {{0x2bf, 2, 8, 25U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DAS_control
    {.msg = {{0x256, 0, 8, 10U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DI_state
  };

  static RxCheck tesla_legacy_hw1_rx_checks[] = {
    {.msg = {{0x108, 0, 8, 100U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},  // DI_torque1
    {.msg = {{0x2b9, 2, 8, 25U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DAS_control
    {.msg = {{0x370, 0, 8, 25U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // EPAS_sysStatus (25hz)
    {.msg = {{0x155, 0, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // ESP_private1
    {.msg = {{0x20a, 0, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // BrakeMessage
    {.msg = {{0x368, 0, 8, 10U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DI_state
    {.msg = {{0x488, 2, 4, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DAS_steeringControl
  };

  // The stalk is only a MADS input, so don't let a missing STW_ACTN_RQ block engaging
  static RxCheck tesla_legacy_hw1_mads_stalk_rx_checks[] = {
    {.msg = {{0x108, 0, 8, 100U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},  // DI_torque1
    {.msg = {{0x2b9, 2, 8, 25U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DAS_control
    {.msg = {{0x370, 0, 8, 25U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // EPAS_sysStatus (25hz)
    {.msg = {{0x155, 0, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // ESP_private1
    {.msg = {{0x20a, 0, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // BrakeMessage
    {.msg = {{0x368, 0, 8, 10U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DI_state
    {.msg = {{0x488, 2, 4, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DAS_steeringControl
    {.msg = {{0x45, 0, 8, 10U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // STW_ACTN_RQ
  };

  static RxCheck tesla_legacy_hw2_rx_checks[] = {
    {.msg = {{0x370, 0, 8, 25U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // EPAS_sysStatus (25hz)
    {.msg = {{0x155, 0, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // ESP_private1
    {.msg = {{0x20a, 0, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // BrakeMessage
    {.msg = {{0x368, 0, 8, 10U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DI_state
    {.msg = {{0x488, 2, 4, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DAS_steeringControl
  };

  static RxCheck tesla_legacy_hw3_rx_checks[] = {
    {.msg = {{0x370, 0, 8, 100U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // EPAS_sysStatus (100hz)
    {.msg = {{0x155, 1, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // ESP_private1
    {.msg = {{0x20a, 1, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // BrakeMessage
    {.msg = {{0x368, 1, 8, 10U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DI_state
    {.msg = {{0x488, 2, 4, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DAS_steeringControl
  };

  // Determine configuration based on hardware type
  if (safety_setup.tesla_legacy_external_panda && (safety_setup.tesla_legacy_hw3 || safety_setup.tesla_legacy_hw2)) {
    return BUILD_SAFETY_CFG(tesla_legacy_pt_rx_checks, TESLA_LEGACY_PT_MSGS);
  }

  if (safety_setup.tesla_legacy_hw3) {
    safety_setup.tesla_legacy_chassis_bus = 1U;
    return BUILD_SAFETY_CFG(tesla_legacy_hw3_rx_checks, TESLA_TX_LEGACY_MSGS);
  }

  if (safety_setup.tesla_legacy_hw1) {
    safety_setup.tesla_legacy_di_torque1_msg = 0x108U;
    if (safety_setup.tesla_legacy_mads_stalk && safety_setup.tesla_legacy_hw1_stock_long) {
      return BUILD_SAFETY_CFG(tesla_legacy_hw1_mads_stalk_rx_checks, TESLA_TX_LEGACY_HW1_STOCK_LONG_MSGS);
    }
    if (safety_setup.tesla_legacy_mads_stalk) {
      return BUILD_SAFETY_CFG(tesla_legacy_hw1_mads_stalk_rx_checks, TESLA_TX_LEGACY_HW1_MSGS);
    }
    if (safety_setup.tesla_legacy_hw1_stock_long) {
      return BUILD_SAFETY_CFG(tesla_legacy_hw1_rx_checks, TESLA_TX_LEGACY_HW1_STOCK_LONG_MSGS);
    }
    return BUILD_SAFETY_CFG(tesla_legacy_hw1_rx_checks, TESLA_TX_LEGACY_HW1_MSGS);
  }

  // Default case: HW2
  return BUILD_SAFETY_CFG(tesla_legacy_hw2_rx_checks, TESLA_TX_LEGACY_MSGS);
}

static const safety_hooks tesla_legacy_hooks = {
  .init = tesla_legacy_init,
  .rx = tesla_legacy_rx_hook,
  .tx = tesla_legacy_tx_hook,
  .fwd = tesla_legacy_fwd_hook,
};

#endif  // SAFETY_MODES_TESLA_LEGACY_H
