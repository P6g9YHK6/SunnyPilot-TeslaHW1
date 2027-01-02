#pragma once
#include "rednose/helpers/ekf.h"
extern "C" {
void pose_update_4(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_10(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_13(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_14(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_err_fun(double *nom_x, double *delta_x, double *out_3792414577302721046);
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_440650256314213582);
void pose_H_mod_fun(double *state, double *out_3675336190152080576);
void pose_f_fun(double *state, double dt, double *out_175689716523970410);
void pose_F_fun(double *state, double dt, double *out_6903601499415287481);
void pose_h_4(double *state, double *unused, double *out_5941510939634663487);
void pose_H_4(double *state, double *unused, double *out_1477182194887000159);
void pose_h_10(double *state, double *unused, double *out_1026838650214160226);
void pose_H_10(double *state, double *unused, double *out_7233876926899998853);
void pose_h_13(double *state, double *unused, double *out_8447188345687719305);
void pose_H_13(double *state, double *unused, double *out_4689456020219332960);
void pose_h_14(double *state, double *unused, double *out_4855635881478978707);
void pose_H_14(double *state, double *unused, double *out_5440423051226484688);
void pose_predict(double *in_x, double *in_P, double *in_Q, double dt);
}