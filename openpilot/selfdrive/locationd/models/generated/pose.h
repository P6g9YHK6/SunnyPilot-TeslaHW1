#pragma once
#include "rednose/helpers/ekf.h"
extern "C" {
void pose_update_4(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_10(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_13(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_14(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_err_fun(double *nom_x, double *delta_x, double *out_1038938186934991825);
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_2353731551988490729);
void pose_H_mod_fun(double *state, double *out_2286920919571249716);
void pose_f_fun(double *state, double dt, double *out_6960165380111176162);
void pose_F_fun(double *state, double dt, double *out_7597661223804453426);
void pose_h_4(double *state, double *unused, double *out_217350653031838510);
void pose_H_4(double *state, double *unused, double *out_2865597465467831019);
void pose_h_10(double *state, double *unused, double *out_6943943676865957100);
void pose_H_10(double *state, double *unused, double *out_3758248225706097194);
void pose_h_13(double *state, double *unused, double *out_6008083182257315752);
void pose_H_13(double *state, double *unused, double *out_968157997834693005);
void pose_h_14(double *state, double *unused, double *out_8345518667307223134);
void pose_H_14(double *state, double *unused, double *out_217190966827541277);
void pose_predict(double *in_x, double *in_P, double *in_Q, double dt);
}