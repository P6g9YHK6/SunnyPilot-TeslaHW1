#pragma once
#include "rednose/helpers/ekf.h"
extern "C" {
void pose_update_4(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_10(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_13(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_14(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_err_fun(double *nom_x, double *delta_x, double *out_1960114956415971078);
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_2006475466926383566);
void pose_H_mod_fun(double *state, double *out_902495049955041546);
void pose_f_fun(double *state, double dt, double *out_7574196636600309420);
void pose_F_fun(double *state, double dt, double *out_4435575338383037352);
void pose_h_4(double *state, double *unused, double *out_6570718166173293336);
void pose_H_4(double *state, double *unused, double *out_3910116084230207982);
void pose_h_10(double *state, double *unused, double *out_6911270385569292210);
void pose_H_10(double *state, double *unused, double *out_2938230346861354752);
void pose_h_13(double *state, double *unused, double *out_8645796931003291833);
void pose_H_13(double *state, double *unused, double *out_7122389909562540783);
void pose_h_14(double *state, double *unused, double *out_7976765389315298219);
void pose_H_14(double *state, double *unused, double *out_7873356940569692511);
void pose_predict(double *in_x, double *in_P, double *in_Q, double dt);
}