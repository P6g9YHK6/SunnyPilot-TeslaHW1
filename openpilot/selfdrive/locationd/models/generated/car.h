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
void car_err_fun(double *nom_x, double *delta_x, double *out_4054318900994339914);
void car_inv_err_fun(double *nom_x, double *true_x, double *out_4830918868648024533);
void car_H_mod_fun(double *state, double *out_3019354070868092855);
void car_f_fun(double *state, double dt, double *out_572655675011086064);
void car_F_fun(double *state, double dt, double *out_5745455278460037980);
void car_h_25(double *state, double *unused, double *out_5638777770784381271);
void car_H_25(double *state, double *unused, double *out_6542334720857584532);
void car_h_24(double *state, double *unused, double *out_667121687201807653);
void car_H_24(double *state, double *unused, double *out_8346483754049643948);
void car_h_30(double *state, double *unused, double *out_4984096470295138051);
void car_H_30(double *state, double *unused, double *out_2014638390729976334);
void car_h_26(double *state, double *unused, double *out_8460974335753567920);
void car_H_26(double *state, double *unused, double *out_2800831401983528308);
void car_h_27(double *state, double *unused, double *out_7845586305243877113);
void car_H_27(double *state, double *unused, double *out_4238232461913919551);
void car_h_29(double *state, double *unused, double *out_8120780367528383002);
void car_H_29(double *state, double *unused, double *out_2524869735044368518);
void car_h_28(double *state, double *unused, double *out_1446544787830027967);
void car_H_28(double *state, double *unused, double *out_2557529282025162056);
void car_h_31(double *state, double *unused, double *out_3604820892313377246);
void car_H_31(double *state, double *unused, double *out_6572980682734544960);
void car_predict(double *in_x, double *in_P, double *in_Q, double dt);
void car_set_rotational_inertia(double x);
void car_set_center_to_front(double x);
void car_set_center_to_rear(double x);
void car_set_stiffness_front(double x);
void car_set_stiffness_rear(double x);
}