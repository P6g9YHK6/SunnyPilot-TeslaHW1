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
void car_err_fun(double *nom_x, double *delta_x, double *out_6622705274926490287);
void car_inv_err_fun(double *nom_x, double *true_x, double *out_1771256764326762224);
void car_H_mod_fun(double *state, double *out_6833045949303336169);
void car_f_fun(double *state, double dt, double *out_5595328084688364080);
void car_F_fun(double *state, double dt, double *out_1564610724381608105);
void car_h_25(double *state, double *unused, double *out_2240702359123467110);
void car_H_25(double *state, double *unused, double *out_6710006299221550607);
void car_h_24(double *state, double *unused, double *out_5529533067628406723);
void car_H_24(double *state, double *unused, double *out_7106651603575410102);
void car_h_30(double *state, double *unused, double *out_2386222183344122081);
void car_H_30(double *state, double *unused, double *out_4191673340714301980);
void car_h_26(double *state, double *unused, double *out_3860228874116051387);
void car_H_26(double *state, double *unused, double *out_7995234455613944785);
void car_h_27(double *state, double *unused, double *out_7466609574958792057);
void car_H_27(double *state, double *unused, double *out_6366436652514726891);
void car_h_29(double *state, double *unused, double *out_4616540520448943698);
void car_H_29(double *state, double *unused, double *out_3681441996399909796);
void car_h_28(double *state, double *unused, double *out_6298865773882650320);
void car_H_28(double *state, double *unused, double *out_8763841013469440370);
void car_h_31(double *state, double *unused, double *out_1396747169130555240);
void car_H_31(double *state, double *unused, double *out_7369026353380593309);
void car_predict(double *in_x, double *in_P, double *in_Q, double dt);
void car_set_rotational_inertia(double x);
void car_set_center_to_front(double x);
void car_set_center_to_rear(double x);
void car_set_stiffness_front(double x);
void car_set_stiffness_rear(double x);
}