#pragma once
#include "rednose/helpers/ekf.h"
extern "C" {
void car_update_25(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_24(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_30(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_26(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_27(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_29(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_28(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_31(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_err_fun(double *nom_x, double *delta_x, double *out_5975203558056701664);
void car_inv_err_fun(double *nom_x, double *true_x, double *out_7031796958305025639);
void car_H_mod_fun(double *state, double *out_3866972865060720571);
void car_f_fun(double *state, double dt, double *out_2167350661545171061);
void car_F_fun(double *state, double dt, double *out_4648053303385648523);
void car_h_25(double *state, double *unused, double *out_2832318458842371906);
void car_H_25(double *state, double *unused, double *out_5171311975252692191);
void car_h_24(double *state, double *unused, double *out_4738624469311083607);
void car_H_24(double *state, double *unused, double *out_640073655770084774);
void car_h_30(double *state, double *unused, double *out_2781358344732345319);
void car_H_30(double *state, double *unused, double *out_5300650922395932261);
void car_h_26(double *state, double *unused, double *out_4221404359060720460);
void car_H_26(double *state, double *unused, double *out_8912815294126748415);
void car_h_27(double *state, double *unused, double *out_3045967028716343182);
void car_H_27(double *state, double *unused, double *out_7475414234196357172);
void car_h_29(double *state, double *unused, double *out_4157248928269642788);
void car_H_29(double *state, double *unused, double *out_9188776961065908205);
void car_h_28(double *state, double *unused, double *out_8047640296377188827);
void car_H_28(double *state, double *unused, double *out_7225146689500581954);
void car_h_31(double *state, double *unused, double *out_5807559017876169978);
void car_H_31(double *state, double *unused, double *out_5140666013375731763);
void car_predict(double *in_x, double *in_P, double *in_Q, double dt);
void car_set_rotational_inertia(double x);
void car_set_center_to_front(double x);
void car_set_center_to_rear(double x);
void car_set_stiffness_front(double x);
void car_set_stiffness_rear(double x);
}