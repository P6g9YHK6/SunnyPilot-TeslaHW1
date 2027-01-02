#ifndef SAFETY_MODES_TESLA_LEGACY_H
#define SAFETY_MODES_TESLA_LEGACY_H

#include "opendbc/safety/declarations.h"

// HW1 set speed follow: openpilot may move the car's cruise set speed by pressing the stalk up/down. A press is
// the latest real STW_ACTN_RQ with only the lever, counter (+1) and CRC changed, sent once per real frame.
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

// HW1: while openpilot steers, the AP1 ECU's side collision logic sees the car run close to a barrier in a
// curve with nobody turning the wheel and puts a "Take Over Immediately" alarm on the cluster. openpilot passes
// AutopilotStatus (0x399) on to the car itself with DAS_sideCollisionWarning and the severe lane departure
// warnings cleared. The copy may only differ from a real frame in that, and only while openpilot steers.
static bool tesla_legacy_ap_status_copy_valid(const CANPacket_t *msg) {
  bool valid = false;
  uint8_t sum = 0x9CU;  // 0x399: 0x99 + 0x03
  for (int i = 0; i < 7; i++) {
    sum = (uint8_t)(sum + msg->data[i]);
  }
  bool checksum_ok = msg->data[7] == sum;
  bool may_clear = (safety.controls_allowed || safety.controls_allowed_lateral) &&
                   !safety.tesla_legacy_stock_autopark && !safety.tesla_legacy_stock_lkas;
  int side_warning = msg->data[4] & 0x03U;       // DAS_sideCollisionWarning
  int lane_warning = msg->data[4] >> 5;           // DAS_laneDepartureWarning

  for (int f = 0; f < (int)safety.tesla_legacy_ap_status_seen; f++) {
    const uint8_t *real = safety.tesla_legacy_ap_status_last[f];
    bool same = true;
    for (int i = 0; i < 7; i++) {
      if (i != 4) {
        same = same && (msg->data[i] == real[i]);
      }
    }
    same = same && ((msg->data[4] & 0x1CU) == (real[4] & 0x1CU));  // DAS_sideCollisionInhibit, DAS_csaState
    int real_side_warning = real[4] & 0x03U;
    int real_lane_warning = real[4] >> 5;
    bool side_ok = (side_warning == real_side_warning) || (may_clear && (side_warning == 0));
    bool lane_ok = (lane_warning == real_lane_warning) ||
                   (may_clear && (lane_warning == 0) && ((real_lane_warning == 3) || (real_lane_warning == 4)));  // *_WARNING_SEVERE
    valid = valid || (same && side_ok && lane_ok);
  }
  return valid && checksum_ok;
}

// HW1: with Autopilot switched off in the car, the AP1 ECU answers a double stalk pull, which was meant for
// openpilot, with an activation failure on the cluster: DAS_activationFailureStatus in DAS_status2 (0x389) and bit 13
// of DAS_warningMatrix3 (0x349). openpilot passes both messages on like AutopilotStatus, with only that cleared.
#define TESLA_LEGACY_AP_OFF_MSGS 2
static const uint32_t TESLA_LEGACY_AP_OFF_ADDR[TESLA_LEGACY_AP_OFF_MSGS] = {0x389U, 0x349U};
static const uint8_t TESLA_LEGACY_AP_OFF_MASK[TESLA_LEGACY_AP_OFF_MSGS] = {0xC0U, 0x20U};  // in byte 1
// Real frames that may go missing once the copies stop. DAS_status2 (2Hz) also comes as two frames 20 ms apart.
static const uint8_t TESLA_LEGACY_AP_OFF_FRAMES[TESLA_LEGACY_AP_OFF_MSGS] = {2U, 1U};

static bool tesla_legacy_ap_off_copy_valid(const CANPacket_t *msg, int n) {
  const uint8_t mask = TESLA_LEGACY_AP_OFF_MASK[n];
  const bool has_checksum = TESLA_LEGACY_AP_OFF_ADDR[n] == 0x389U;
  const bool may_clear = (safety.controls_allowed || safety.controls_allowed_lateral || safety.tesla_legacy_ap_off_cleared[n]) &&
                         !safety.tesla_legacy_stock_autopark && !safety.tesla_legacy_stock_lkas;
  bool valid = false;

  for (int f = 0; f < (int)safety.tesla_legacy_ap_off_seen[n]; f++) {
    const uint8_t *real = safety.tesla_legacy_ap_off_last[n][f];
    bool same = (msg->data[1] & (uint8_t)~mask) == (real[1] & (uint8_t)~mask);
    for (int i = 0; i < 8; i++) {
      if ((i != 1) && !(has_checksum && (i == 7))) {
        same = same && (msg->data[i] == real[i]);
      }
    }
    const bool flag_ok = ((msg->data[1] & mask) == (real[1] & mask)) || (may_clear && ((msg->data[1] & mask) == 0U));
    valid = valid || (same && flag_ok);
  }

  if (has_checksum) {
    uint8_t sum = 0x8CU;  // 0x389: 0x89 + 0x03
    for (int i = 0; i < 7; i++) {
      sum = (uint8_t)(sum + msg->data[i]);
    }
    valid = valid && (msg->data[7] == sum);
  }
  return valid;
}

// Auto Height (HW1): openpilot may send its own copy of the screen's 0x308 with a ride height in the first byte
// (0x41 to 0x44). What gets through: the other seven bytes match one of the last two real frames, the screen
// itself is idle, the car is stopped in Park or stopped in Drive with the accelerator up, nothing is engaged, and no
// more than a handful of copies go out per real frame.
#define TESLA_LEGACY_HEIGHT_SCREEN_IDLE 0x40U
#define TESLA_LEGACY_HEIGHT_BUDGET 8U  // the screen sends at 10Hz, openpilot at 50Hz
#define TESLA_LEGACY_GEAR_P 1U
#define TESLA_LEGACY_GEAR_D 4U

static bool tesla_legacy_height_copy_ok(const CANPacket_t *msg) {
  const uint8_t level = msg->data[0] - TESLA_LEGACY_HEIGHT_SCREEN_IDLE;
  const bool level_ok = (msg->data[0] > TESLA_LEGACY_HEIGHT_SCREEN_IDLE) && (level >= 1U) && (level <= 4U);
  const bool screen_idle = (safety.tesla_legacy_height_screen_count > 0U) &&
                           (safety.tesla_legacy_height_screen[0][0] == TESLA_LEGACY_HEIGHT_SCREEN_IDLE);

  bool same = false;
  for (int f = 0; f < (int)safety.tesla_legacy_height_screen_count; f++) {
    bool match = true;
    for (int i = 1; i < 8; i++) {
      match = match && (msg->data[i] == safety.tesla_legacy_height_screen[f][i]);
    }
    same = same || match;
  }

  const bool standstill = safety.vehicle_speed.max <= 100;  // 0.1 m/s
  const bool gear_ok = (safety.tesla_legacy_gear == TESLA_LEGACY_GEAR_P) ||
                       ((safety.tesla_legacy_gear == TESLA_LEGACY_GEAR_D) && !safety.gas_pressed);
  const bool engaged = safety.controls_allowed || safety.controls_allowed_lateral;

  return safety_setup.tesla_legacy_auto_height && (msg->bus == 0U) && level_ok && screen_idle && same &&
         (safety.tesla_legacy_height_budget > 0U) && standstill && gear_ok && !engaged;
}

// Summon (HW1): UI_driverAssistControl (0x3E8) carries the phone app's request to the AP1 ECU, which then drives by itself.
// openpilot may send it on as a copy of the latest real frame with only the request and its heartbeat changed.
// Preparing or asking for a direction only works stopped in Park with nothing engaged and the app itself idle, and a
// Summon ends after 45 s. Stopping is always allowed. Without copies for 0.3 s the real message, with no request in it, is
// forwarded again.
#define TESLA_LEGACY_SUMMON_STOP 3U
#define TESLA_LEGACY_SUMMON_PREPARE 4U
#define TESLA_LEGACY_SUMMON_GAP_US 300000U
#define TESLA_LEGACY_SUMMON_MAX_US 45000000U

static bool tesla_legacy_summon_running(void) {
  return safety.tesla_legacy_summon_active &&
         (safety_get_ts_elapsed(safety_ts, safety.tesla_legacy_summon_ts) < TESLA_LEGACY_SUMMON_GAP_US);
}

static bool tesla_legacy_summon_copy_ok(const CANPacket_t *msg) {
  const uint32_t ts = safety_ts;
  const uint8_t *real = safety.tesla_legacy_summon_last;
  const uint8_t request = msg->data[3] >> 4;  // UI_selfParkRequest: 0 none, 1 forward, 2 backward, 3 stop, 4 prepare

  bool same = safety.tesla_legacy_summon_seen;
  for (int i = 0; i < 8; i++) {
    uint8_t mask = 0xFFU;
    if (i == 0) {
      mask = 0xF3U;  // UI_summonHeartbeat
    }
    if (i == 3) {
      mask = 0x0FU;
    }
    same = same && ((msg->data[i] & mask) == (real[i] & mask));
  }

  const bool running = tesla_legacy_summon_running();
  const bool in_time = !running || (safety_get_ts_elapsed(ts, safety.tesla_legacy_summon_start_ts) < TESLA_LEGACY_SUMMON_MAX_US);
  const bool idle = !safety.controls_allowed && !safety.controls_allowed_lateral && ((real[3] >> 4) == 0U);
  const bool parked = (safety.tesla_legacy_gear == TESLA_LEGACY_GEAR_P) && (safety.vehicle_speed.max <= 100);  // 0.1 m/s

  bool request_ok = request == TESLA_LEGACY_SUMMON_STOP;
  if (request == 0U) {
    request_ok = running && idle && in_time;  // keeps the heartbeat going while the car moves
  }
  if ((request == 1U) || (request == 2U) || (request == TESLA_LEGACY_SUMMON_PREPARE)) {
    request_ok = idle && parked && in_time;
  }

  const bool ok = safety_setup.tesla_legacy_mads_stalk && (msg->bus == 2U) && same && request_ok;
  if (ok) {
    if (!running) {
      safety.tesla_legacy_summon_start_ts = ts;
    }
    safety.tesla_legacy_summon_active = true;
    safety.tesla_legacy_summon_ts = ts;
  }
  return ok;
}

static void tesla_legacy_rx_hook(const CANPacket_t *msg) {

  // Auto Height: the gear, and the two latest real height requests from the screen (HW1)
  if (safety_setup.tesla_legacy_mads_stalk && (msg->bus == 0U) && (msg->addr == 0x118U)) {
    safety.tesla_legacy_gear = (msg->data[1] >> 4) & 0x07U;
  }
  if (safety_setup.tesla_legacy_auto_height && (msg->bus == 0U) && (msg->addr == 0x308U)) {
    for (int i = 0; i < 8; i++) {
      safety.tesla_legacy_height_screen[1][i] = safety.tesla_legacy_height_screen[0][i];
      safety.tesla_legacy_height_screen[0][i] = msg->data[i];
    }
    if (safety.tesla_legacy_height_screen_count < 2U) {
      safety.tesla_legacy_height_screen_count++;
    }
    safety.tesla_legacy_height_budget = (msg->data[0] == TESLA_LEGACY_HEIGHT_SCREEN_IDLE) ? TESLA_LEGACY_HEIGHT_BUDGET : 0U;
  }

  // UI_driverAssistControl: what a Summon request must copy
  if (safety_setup.tesla_legacy_mads_stalk && (msg->bus == 0U) && (msg->addr == 0x3E8U)) {
    for (int i = 0; i < 8; i++) {
      safety.tesla_legacy_summon_last[i] = msg->data[i];
    }
    safety.tesla_legacy_summon_seen = true;
  }

  // AutopilotStatus: keep the two latest real frames (HW1, see tesla_legacy_ap_status_copy_valid)
  if (safety_setup.tesla_legacy_hw1 && (msg->bus == 2U) && (msg->addr == 0x399U)) {
    for (int i = 0; i < 8; i++) {
      safety.tesla_legacy_ap_status_last[1][i] = safety.tesla_legacy_ap_status_last[0][i];
      safety.tesla_legacy_ap_status_last[0][i] = msg->data[i];
    }
    if (safety.tesla_legacy_ap_status_seen < 2U) {
      safety.tesla_legacy_ap_status_seen++;
    }
    if (safety.tesla_legacy_ap_status_copy_frames > 0U) {
      safety.tesla_legacy_ap_status_copy_frames--;
    }
  }

  // The messages that say Autopilot is off: keep the two latest real frames (HW1, see tesla_legacy_ap_off_copy_valid)
  for (int n = 0; n < TESLA_LEGACY_AP_OFF_MSGS; n++) {
    if (safety_setup.tesla_legacy_hw1 && (msg->bus == 2U) && (msg->addr == TESLA_LEGACY_AP_OFF_ADDR[n])) {
      for (int i = 0; i < 8; i++) {
        safety.tesla_legacy_ap_off_last[n][1][i] = safety.tesla_legacy_ap_off_last[n][0][i];
        safety.tesla_legacy_ap_off_last[n][0][i] = msg->data[i];
      }
      if (safety.tesla_legacy_ap_off_seen[n] < 2U) {
        safety.tesla_legacy_ap_off_seen[n]++;
      }
      if (safety.tesla_legacy_ap_off_copy_frames[n] > 0U) {
        safety.tesla_legacy_ap_off_copy_frames[n]--;
      }
      if ((msg->data[1] & TESLA_LEGACY_AP_OFF_MASK[n]) == 0U) {
        safety.tesla_legacy_ap_off_cleared[n] = false;
      }
    }
  }

  // Steering angle: (0.1 * val) - 819.2 in deg.
  if (!safety_setup.tesla_legacy_external_panda && (msg->bus == 0U) && (msg->addr == 0x370U)) {
    // Store it 1/10 deg to match steering request
    const int angle_meas_new = (int)(((msg->data[4] & 0x3FU) << 8) | msg->data[5]) - 8192;
    update_sample(&safety.angle_meas, angle_meas_new);

    const int hands_on_level = msg->data[4] >> 6;  // handsOnLevel
    const int eac_status = msg->data[6] >> 5;      // eacStatus
    const int eac_error_code = msg->data[2] >> 4;  // eacErrorCode

    // Disengage on normal user override, or if high angle rate fault from user overriding extremely quickly
    const bool wheel_disengage = (hands_on_level >= 3) || ((eac_status == 0) && (eac_error_code == 9));
    // HW1 stalk scheme with MADS or Cooperative Steering: only steering ends, cruise stays. With both off a firm
    // turn ends everything, as without the stalk scheme, so openpilot never keeps steering against the driver.
    const bool steering_ends_only = safety_setup.tesla_legacy_mads_stalk &&
                                    (safety.m_mads_state.system_enabled || safety_setup.tesla_legacy_coop_steering);
    if (steering_ends_only && safety_setup.tesla_legacy_coop_steering) {
      // A hard turn only pauses steering (the tx hook blocks it meanwhile). openpilot steers again once the driver lets go;
      // if it hasn't after the limit, steering ends. openpilot does the same after 15 s.
      const uint32_t TAKEOVER_LIMIT_US = 15500000U;
      const bool steering_on = safety.m_mads_state.system_enabled ? safety.controls_allowed_lateral : safety.controls_allowed;
      bool end_everything = false;
      safety.tesla_legacy_hard_turn = hands_on_level >= 3;
      if (!steering_on) {
        safety.tesla_legacy_takeover = false;
      } else if (!safety.tesla_legacy_takeover) {
        safety.tesla_legacy_takeover = wheel_disengage;
        safety.tesla_legacy_takeover_ts = safety_ts;
      } else if (safety_get_ts_elapsed(safety_ts, safety.tesla_legacy_takeover_ts) > TAKEOVER_LIMIT_US) {
        safety.tesla_legacy_takeover = false;
        if (safety.m_mads_state.system_enabled) {
          safety.tesla_legacy_takeover_expired = true;
          mads_exit_controls(MADS_DISENGAGE_REASON_STEERING_DISENGAGE);
        } else {
          end_everything = true;
        }
      } else {
      }
      safety.steering_disengage = end_everything;
    } else if (steering_ends_only) {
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
    int speed_raw = msg->data[6] | (msg->data[5] << 8);
    float speed = (speed_raw * 0.01) * KPH_TO_MS;
    UPDATE_VEHICLE_SPEED(speed);
    safety.vehicle_moving = speed_raw != 0;  // same signal as carState.standstill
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
      // Cruise state: all 4 bits, so an undefined 8 to 15 can't pass for an engaged state
      int cruise_state = (msg->data[1] >> 4) & 0x0FU;
      bool cruise_engaged = (cruise_state == 2) ||  // ENABLED
                            (cruise_state == 3) ||  // STANDSTILL
                            (cruise_state == 4) ||  // OVERRIDE
                            (cruise_state == 6) ||  // PRE_FAULT
                            (cruise_state == 7);    // PRE_CANCEL
      if (safety_setup.tesla_legacy_external_panda) {
        safety.vehicle_moving = cruise_state != 3; // STANDSTILL, these cars have no ESP_B here
      }
      safety.tesla_legacy_cruise_engaged = cruise_engaged;
      // the car also reports cruise on while its own computer parks it, which isn't the driver engaging
      pcm_cruise_check(cruise_engaged && !safety.tesla_legacy_stock_autopark);
   }

  // STW_ACTN_RQ: the latest real frame, which a set speed press must copy
  if (safety_setup.tesla_legacy_set_speed_follow && (msg->bus == 0U) && (msg->addr == 0x45U)) {
    for (int i = 0; i < 8; i++) {
      safety.tesla_legacy_stw_last[i] = msg->data[i];
    }
    safety.tesla_legacy_stw_token = true;
  }

  // HW1 stalk scheme: steering is turned on by a fresh pull of the cruise stalk while cruise is engaged, or by the
  // stalk's side button (VSL_Enbl_Rq flips on every press). A pull with cruise off only engages cruise. Turning
  // steering off follows openpilot through the heartbeat, and a firm wheel turn only ends steering, cruise stays.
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
      safety.tesla_legacy_stock_acc_state = (uint8_t)(msg->data[1] >> 4U);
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
      safety.tesla_legacy_stock_steer_type = (uint8_t)steering_control_type;
    }

    // HW1 Autopark/Summon: the AP1 ECU steers with ANGLE_CONTROL and drives with the APC states of
    // DAS_control. HW1 has no DI_autoparkState, so its own commands are the sign. Like stock LKAS, only a start
    // while openpilot isn't engaged counts. It ends once the ECU has stopped and the car's cruise is off: after
    // APC_COMPLETE the ECU still holds the car on the brakes with cruise on until it is in Park, and a gap in
    // DAS_control there faults the cruise control.
    // Summon wakes the car, so it can be running already when this mode starts. The car's cruise may arrive first and allow
    // controls, so what the first frame of each message shows counts too: openpilot can't have been engaged by then.
    if (safety_setup.tesla_legacy_hw1 && ((msg->addr == 0x488U) || (msg->addr == safety_setup.tesla_legacy_das_control_msg))) {
      uint8_t acc_state = safety.tesla_legacy_stock_acc_state;
      bool apc_active = (acc_state == 5U) ||   // APC_BACKWARD
                        (acc_state == 6U) ||   // APC_FORWARD
                        (acc_state == 9U) ||   // APC_PAUSE
                        (acc_state == 11U);    // APC_SELFPARK_START
      bool still_holding = safety.tesla_legacy_stock_autopark && safety.tesla_legacy_cruise_engaged;
      bool stock_autopark_now = (safety.tesla_legacy_stock_steer_type == 1U) || apc_active || still_holding;  // ANGLE_CONTROL

      const bool is_steer = msg->addr == 0x488U;
      const bool first_frame = is_steer ? !safety.tesla_legacy_stock_steer_seen : !safety.tesla_legacy_stock_das_seen;
      if (is_steer) {
        safety.tesla_legacy_stock_steer_seen = true;
      } else {
        safety.tesla_legacy_stock_das_seen = true;
      }

      if (stock_autopark_now && !safety.tesla_legacy_stock_autopark_prev && (!safety.controls_allowed || first_frame)) {
        safety.tesla_legacy_stock_autopark = true;
      }
      if (!stock_autopark_now) {
        safety.tesla_legacy_stock_autopark = false;
      }
      safety.tesla_legacy_stock_autopark_prev = stock_autopark_now;
    }
  }
}


// DAS_steeringControl and DAS_control end with a sum of the address bytes and the data before it
static bool tesla_legacy_sum_ok(const CANPacket_t *msg, int len) {
  uint8_t sum = (uint8_t)((msg->addr & 0xFFU) + ((msg->addr >> 8) & 0xFFU));
  for (int i = 0; i < len; i++) {
    sum = (uint8_t)(sum + msg->data[i]);
  }
  return msg->data[len] == sum;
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

    // HW1: a frame the EPAS would read differently than checked here (bad sum) never goes out
    if (safety_setup.tesla_legacy_hw1 && !tesla_legacy_sum_ok(msg, 3)) {
      violation = true;
    }

    if (safety.tesla_legacy_stock_lkas || safety.tesla_legacy_stock_autopark) {
      // Don't allow any steering commands when stock LKAS or Autopark is active
      violation = true;
    }

    if (safety_setup.tesla_legacy_coop_steering && steer_control_enabled) {
      // never against a hard turn, nor after a long one until steering is requested again (cruise alone isn't enough)
      if (safety.controls_allowed_lateral) {
        safety.tesla_legacy_takeover_expired = false;
      }
      if (safety.tesla_legacy_hard_turn || safety.tesla_legacy_takeover_expired) {
        violation = true;
      }
      if (!violation) {
        safety.tesla_legacy_takeover = false;
      }
    }
  }

  // DAS_control: longitudinal control message
  if ((safety_setup.tesla_legacy_external_panda || safety_setup.tesla_legacy_hw1) && (msg->addr == safety_setup.tesla_legacy_das_control_msg)) {
    // No AEB events may be sent by openpilot
    int aeb_event = msg->data[2] & 0x03U;
    if (aeb_event != 0) {
      violation = true;
    }

    // Don't send long/cancel messages when the stock AEB system or Autopark is active
    if (safety.tesla_legacy_stock_aeb || safety.tesla_legacy_stock_autopark) {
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

    if (safety_setup.tesla_legacy_hw1 && !safety_setup.tesla_legacy_external_panda) {
      if (!tesla_legacy_sum_ok(msg, 7)) {
        violation = true;
      }

      // openpilot only ever asks for ACC_ON (4) or a silent cancel (13), never an Autopark or hold state
      int acc_state = msg->data[1] >> 4;
      if ((acc_state != 4) && (acc_state != 13)) {
        violation = true;
      }

      // jerk limits within +-4.9 m/s^3, the ACC faults at 5: jerkMin raw 344..508 (-4.9..0), jerkMax raw 0..83 (0..4.9)
      int jerk_min = (msg->data[2] >> 2) | ((msg->data[3] & 0x07U) << 6);
      int jerk_max = (msg->data[3] >> 3) | ((msg->data[4] & 0x07U) << 5);
      if ((jerk_min < 344) || (jerk_min > 508) || (jerk_max > 83)) {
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

  // AutopilotStatus to the car (HW1)
  if (msg->addr == 0x399U) {
    if (!safety_setup.tesla_legacy_hw1 || (msg->bus != 0U) || !tesla_legacy_ap_status_copy_valid(msg)) {
      violation = true;
    }
  }

  // Summon request to the AP1 ECU (HW1)
  if ((msg->addr == 0x3E8U) && !tesla_legacy_summon_copy_ok(msg)) {
    violation = true;
  }

  // Auto Height (HW1)
  if (msg->addr == 0x308U) {
    if (tesla_legacy_height_copy_ok(msg)) {
      safety.tesla_legacy_height_budget--;
    } else {
      violation = true;
    }
  }

  for (int n = 0; n < TESLA_LEGACY_AP_OFF_MSGS; n++) {
    if ((msg->addr == TESLA_LEGACY_AP_OFF_ADDR[n]) &&
        (!safety_setup.tesla_legacy_hw1 || (msg->bus != 0U) || !tesla_legacy_ap_off_copy_valid(msg, n))) {
      violation = true;
    }
  }

  if (violation) {
    tx = false;
  }

  // Same as AutopilotStatus below, and remember that the failure was cleared
  for (int n = 0; n < TESLA_LEGACY_AP_OFF_MSGS; n++) {
    if (tx && (msg->addr == TESLA_LEGACY_AP_OFF_ADDR[n])) {
      const uint8_t mask = TESLA_LEGACY_AP_OFF_MASK[n];
      safety.tesla_legacy_ap_off_copy_frames[n] = TESLA_LEGACY_AP_OFF_FRAMES[n];
      if (((msg->data[1] & mask) == 0U) && ((safety.tesla_legacy_ap_off_last[n][0][1] & mask) != 0U)) {
        safety.tesla_legacy_ap_off_cleared[n] = true;
      }
    }
  }

  // While openpilot's copies keep coming, the real AutopilotStatus isn't forwarded (see the fwd hook)
  if (tx && (msg->addr == 0x399U)) {
    safety.tesla_legacy_ap_status_copy_frames = 1U;
  }

  // Once openpilot is sending DAS_control, the stock one can be blocked without a gap (see the fwd hook)
  if (tx && (msg->addr == safety_setup.tesla_legacy_das_control_msg)) {
    safety.tesla_legacy_das_control_sent = true;
  }

  return tx;
}

static bool tesla_legacy_fwd_hook(int bus_num, int addr) {
  bool block_msg = false;

  // openpilot's Summon request replaces the real message while it keeps coming
  if ((bus_num == 0) && (addr == 0x3E8) && tesla_legacy_summon_running()) {
    block_msg = true;
  }

  if (bus_num == 2) {
    // AutopilotStatus (2Hz): openpilot sends its copy instead. The fwd hook runs before the rx hook, so the
    // real frame after a missing copy is forwarded again.
    if (safety_setup.tesla_legacy_hw1 && (addr == 0x399) && (safety.tesla_legacy_ap_status_copy_frames > 0U)) {
      block_msg = true;
    }

    for (int n = 0; n < TESLA_LEGACY_AP_OFF_MSGS; n++) {
      if (safety_setup.tesla_legacy_hw1 && ((uint32_t)addr == TESLA_LEGACY_AP_OFF_ADDR[n]) && (safety.tesla_legacy_ap_off_copy_frames[n] > 0U)) {
        block_msg = true;
      }
    }

    // APS_eacMonitor
    if (!safety_setup.tesla_legacy_external_panda && !safety_setup.tesla_legacy_hw1 && (addr == 0x27dU)) {
      block_msg = true;
    }

    // DAS_steeringControl
    if (!safety_setup.tesla_legacy_external_panda && (addr == 0x488U) && !safety.tesla_legacy_stock_lkas && !safety.tesla_legacy_stock_autopark) {
      block_msg = true;
    }

    // DAS_control
    // HW1: keep forwarding the stock DAS_control until openpilot sends its own. Blocking it as soon as the
    // relay switches leaves the car without DAS_control until openpilot's first frame; a gap of ~250 ms
    // or more makes the AP1 ECU latch an AEB fault (DAS_w009) until the car restarts.
    bool das_control_replaced = !safety_setup.tesla_legacy_hw1 || safety.tesla_legacy_das_control_sent;
    if ((safety_setup.tesla_legacy_external_panda || safety_setup.tesla_legacy_hw1) && ((uint32_t)addr == safety_setup.tesla_legacy_das_control_msg) && !safety.tesla_legacy_stock_aeb && !safety.tesla_legacy_stock_autopark && !safety_setup.tesla_legacy_hw1_stock_long && das_control_replaced) {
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
  const uint16_t TESLA_PARAM_SP_AUTO_HEIGHT = 64;
  const uint16_t TESLA_PARAM_SP_COOP_STEERING = 256;

  // Extract flags
  // HW1 has no external panda setup: ignoring the bit there keeps every HW1 steering check in place
  safety_setup.tesla_legacy_external_panda = GET_FLAG(param, TESLA_FLAG_EXTERNAL_PANDA) && !GET_FLAG(param, TESLA_FLAG_HW1);
  safety_setup.tesla_legacy_hw1 = GET_FLAG(param, TESLA_FLAG_HW1);
  safety_setup.tesla_legacy_hw2 = GET_FLAG(param, TESLA_FLAG_HW2);
  safety_setup.tesla_legacy_hw3 = GET_FLAG(param, TESLA_FLAG_HW3);
  safety_setup.tesla_legacy_hw1_stock_long = safety_setup.tesla_legacy_hw1 && !GET_FLAG(param, TESLA_FLAG_LONG_CONTROL);
  safety_setup.tesla_legacy_mads_stalk = safety_setup.tesla_legacy_hw1 && GET_FLAG(safety_setup.current_safety_param_sp, TESLA_PARAM_SP_MADS_STALK);
  safety_setup.tesla_legacy_coop_steering = safety_setup.tesla_legacy_hw1 && GET_FLAG(safety_setup.current_safety_param_sp, TESLA_PARAM_SP_COOP_STEERING);
  safety_setup.tesla_legacy_set_speed_follow = safety_setup.tesla_legacy_hw1 && GET_FLAG(safety_setup.current_safety_param_sp, TESLA_PARAM_SP_SET_SPEED_FOLLOW);
  safety_setup.tesla_legacy_auto_height = safety_setup.tesla_legacy_mads_stalk && GET_FLAG(safety_setup.current_safety_param_sp, TESLA_PARAM_SP_AUTO_HEIGHT);

  // Initialize state variables
  safety.tesla_legacy_stock_aeb = false;
  safety.tesla_legacy_stock_lkas = false;
  safety.tesla_legacy_stock_lkas_prev = false;
  safety.tesla_legacy_stock_autopark = false;
  safety.tesla_legacy_stock_autopark_prev = false;
  safety.tesla_legacy_stock_steer_seen = false;
  safety.tesla_legacy_stock_das_seen = false;
  safety.tesla_legacy_stock_steer_type = 0U;
  safety.tesla_legacy_stock_acc_state = 0U;
  safety.tesla_legacy_cruise_engaged = false;
  safety.tesla_legacy_stalk_rwd_prev = false;
  safety.tesla_legacy_stalk_pull_pressed = false;
  safety.tesla_legacy_side_button_seen = false;
  safety.tesla_legacy_side_button_prev = false;
  safety.tesla_legacy_wheel_disengage_prev = false;
  safety.tesla_legacy_hard_turn = false;
  safety.tesla_legacy_takeover = false;
  safety.tesla_legacy_takeover_ts = 0U;
  safety.tesla_legacy_takeover_expired = false;
  safety.tesla_legacy_stw_token = false;
  safety.tesla_legacy_das_control_sent = false;
  safety.tesla_legacy_ap_status_seen = 0U;
  safety.tesla_legacy_ap_status_copy_frames = 0U;
  for (int n = 0; n < TESLA_LEGACY_AP_OFF_MSGS; n++) {
    safety.tesla_legacy_ap_off_seen[n] = 0U;
    safety.tesla_legacy_ap_off_copy_frames[n] = 0U;
    safety.tesla_legacy_ap_off_cleared[n] = false;
  }
  for (int i = 0; i < 8; i++) {
    safety.tesla_legacy_stw_last[i] = 0U;
  }
  safety.tesla_legacy_height_screen_count = 0U;
  safety.tesla_legacy_height_budget = 0U;
  safety.tesla_legacy_gear = 0U;
  safety.tesla_legacy_summon_seen = false;
  safety.tesla_legacy_summon_active = false;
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
    {0x399, 0, 8, .check_relay = false},                                  // AutopilotStatus to the car
    {0x389, 0, 8, .check_relay = false},                                  // DAS_status2 to the car
    {0x349, 0, 8, .check_relay = false},                                  // DAS_warningMatrix3 to the car
    {0x308, 0, 8, .check_relay = false},                                  // UI_rideHeightRequest (Auto Height)
    {0x3E8, 2, 8, .check_relay = false},                                  // UI_driverAssistControl to the AP1 ECU (Summon)
  };

  static const CanMsg TESLA_TX_LEGACY_HW1_STOCK_LONG_MSGS[] = {
    {0x488, 0, 4, .check_relay = true, .disable_static_blocking = true},  // DAS_steeringControl
    {0x2b9, 0, 8, .check_relay = false, .disable_static_blocking = true},  // DAS_control (for cancel)
    {0x45, 0, 8, .check_relay = false},                                    // STW_ACTN_RQ (set speed follow)
    {0x399, 0, 8, .check_relay = false},                                   // AutopilotStatus to the car
    {0x389, 0, 8, .check_relay = false},                                   // DAS_status2 to the car
    {0x349, 0, 8, .check_relay = false},                                   // DAS_warningMatrix3 to the car
    {0x308, 0, 8, .check_relay = false},                                   // UI_rideHeightRequest (Auto Height)
    {0x3E8, 2, 8, .check_relay = false},                                   // UI_driverAssistControl to the AP1 ECU (Summon)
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
    {.msg = {{0x399, 2, 8, 2U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // AutopilotStatus
    {.msg = {{0x389, 2, 8, 2U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // DAS_status2
    {.msg = {{0x349, 2, 8, 1U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // DAS_warningMatrix3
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
    {.msg = {{0x399, 2, 8, 2U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // AutopilotStatus
    {.msg = {{0x389, 2, 8, 2U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // DAS_status2
    {.msg = {{0x349, 2, 8, 1U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // DAS_warningMatrix3
    {.msg = {{0x118, 0, 6, 100U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},  // DI_torque2
    {.msg = {{0x3E8, 0, 8, 1U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // UI_driverAssistControl
  };

  // Auto Height also needs the gear and the screen's height request. The screen's frame only gets a long time out:
  // a touchscreen reboot mid drive must not end openpilot for more than that.
  static RxCheck tesla_legacy_hw1_auto_height_rx_checks[] = {
    {.msg = {{0x108, 0, 8, 100U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},  // DI_torque1
    {.msg = {{0x2b9, 2, 8, 25U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DAS_control
    {.msg = {{0x370, 0, 8, 25U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // EPAS_sysStatus (25hz)
    {.msg = {{0x155, 0, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // ESP_private1
    {.msg = {{0x20a, 0, 8, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // BrakeMessage
    {.msg = {{0x368, 0, 8, 10U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DI_state
    {.msg = {{0x488, 2, 4, 50U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},   // DAS_steeringControl
    {.msg = {{0x45, 0, 8, 10U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // STW_ACTN_RQ
    {.msg = {{0x399, 2, 8, 2U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // AutopilotStatus
    {.msg = {{0x389, 2, 8, 2U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // DAS_status2
    {.msg = {{0x349, 2, 8, 1U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // DAS_warningMatrix3
    {.msg = {{0x118, 0, 6, 100U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true}, { 0 }, { 0 }}},  // DI_torque2
    {.msg = {{0x308, 0, 8, 1U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // UI_rideHeightRequest
    {.msg = {{0x3E8, 0, 8, 1U, .ignore_quality_flag = true, .ignore_checksum = true, .ignore_counter = true, .ignore_frequency_check = true}, { 0 }, { 0 }}},   // UI_driverAssistControl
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
    if (safety_setup.tesla_legacy_auto_height && safety_setup.tesla_legacy_hw1_stock_long) {
      return BUILD_SAFETY_CFG(tesla_legacy_hw1_auto_height_rx_checks, TESLA_TX_LEGACY_HW1_STOCK_LONG_MSGS);
    }
    if (safety_setup.tesla_legacy_auto_height) {
      return BUILD_SAFETY_CFG(tesla_legacy_hw1_auto_height_rx_checks, TESLA_TX_LEGACY_HW1_MSGS);
    }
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
