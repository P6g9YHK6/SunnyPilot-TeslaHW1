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
void car_err_fun(double *nom_x, double *delta_x, double *out_3019418006616986836);
void car_inv_err_fun(double *nom_x, double *true_x, double *out_1963868500135352852);
void car_H_mod_fun(double *state, double *out_1896394466760699605);
void car_f_fun(double *state, double dt, double *out_2176207414698123117);
void car_F_fun(double *state, double dt, double *out_1140642922473652447);
void car_h_25(double *state, double *unused, double *out_8553829422269921217);
void car_H_25(double *state, double *unused, double *out_7786191746889583414);
void car_h_24(double *state, double *unused, double *out_362964223140378141);
void car_H_24(double *state, double *unused, double *out_4228266148087260278);
void car_h_30(double *state, double *unused, double *out_4692145945841419565);
void car_H_30(double *state, double *unused, double *out_5267858788382334787);
void car_h_26(double *state, double *unused, double *out_3001698111105738605);
void car_H_26(double *state, double *unused, double *out_4481665777128782813);
void car_h_27(double *state, double *unused, double *out_910945479432789634);
void car_H_27(double *state, double *unused, double *out_3044264717198391570);
void car_h_29(double *state, double *unused, double *out_309527321819426080);
void car_H_29(double *state, double *unused, double *out_4757627444067942603);
void car_h_28(double *state, double *unused, double *out_6136852695268114581);
void car_H_28(double *state, double *unused, double *out_8606717612572078439);
void car_h_31(double *state, double *unused, double *out_7728177316482078361);
void car_H_31(double *state, double *unused, double *out_6292840905712560502);
void car_predict(double *in_x, double *in_P, double *in_Q, double dt);
void car_set_rotational_inertia(double x);
void car_set_center_to_front(double x);
void car_set_center_to_rear(double x);
void car_set_stiffness_front(double x);
void car_set_stiffness_rear(double x);
}