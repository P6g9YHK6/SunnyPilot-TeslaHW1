#pragma once
#include "rednose/helpers/ekf.h"
extern "C" {
void pose_update_4(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_10(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_13(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_14(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_err_fun(double *nom_x, double *delta_x, double *out_5977759810101415894);
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_5794517198647490842);
void pose_H_mod_fun(double *state, double *out_4019237549445813287);
void pose_f_fun(double *state, double dt, double *out_3305912067703007842);
void pose_F_fun(double *state, double dt, double *out_7204464064857135915);
void pose_h_4(double *state, double *unused, double *out_7636701769024127541);
void pose_H_4(double *state, double *unused, double *out_247430339601905715);
void pose_h_10(double *state, double *unused, double *out_7729050413033179489);
void pose_H_10(double *state, double *unused, double *out_1419101946896687771);
void pose_h_13(double *state, double *unused, double *out_4288692828926421262);
void pose_H_13(double *state, double *unused, double *out_2964843485730427086);
void pose_h_14(double *state, double *unused, double *out_8392267324716627306);
void pose_H_14(double *state, double *unused, double *out_3330218771897278011);
void pose_predict(double *in_x, double *in_P, double *in_Q, double dt);
}