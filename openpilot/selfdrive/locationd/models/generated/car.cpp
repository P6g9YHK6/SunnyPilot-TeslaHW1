#include "car.h"

namespace {
#define DIM 9
#define EDIM 9
#define MEDIM 9
typedef void (*Hfun)(double *, double *, double *);

double rotational_inertia;

void set_rotational_inertia(double x){ rotational_inertia = x;}

double center_to_front;

void set_center_to_front(double x){ center_to_front = x;}

double center_to_rear;

void set_center_to_rear(double x){ center_to_rear = x;}

double stiffness_front;

void set_stiffness_front(double x){ stiffness_front = x;}

double stiffness_rear;

void set_stiffness_rear(double x){ stiffness_rear = x;}
const static double MAHA_THRESH_25 = 3.8414588206941227;
const static double MAHA_THRESH_24 = 5.991464547107981;
const static double MAHA_THRESH_30 = 3.8414588206941227;
const static double MAHA_THRESH_26 = 3.8414588206941227;
const static double MAHA_THRESH_27 = 3.8414588206941227;
const static double MAHA_THRESH_29 = 3.8414588206941227;
const static double MAHA_THRESH_28 = 3.8414588206941227;
const static double MAHA_THRESH_31 = 3.8414588206941227;

/******************************************************************************
 *                      Code generated with SymPy 1.14.0                      *
 *                                                                            *
 *              See http://www.sympy.org/ for more information.               *
 *                                                                            *
 *                         This file is part of 'ekf'                         *
 ******************************************************************************/
void err_fun(double *nom_x, double *delta_x, double *out_6622705274926490287) {
   out_6622705274926490287[0] = delta_x[0] + nom_x[0];
   out_6622705274926490287[1] = delta_x[1] + nom_x[1];
   out_6622705274926490287[2] = delta_x[2] + nom_x[2];
   out_6622705274926490287[3] = delta_x[3] + nom_x[3];
   out_6622705274926490287[4] = delta_x[4] + nom_x[4];
   out_6622705274926490287[5] = delta_x[5] + nom_x[5];
   out_6622705274926490287[6] = delta_x[6] + nom_x[6];
   out_6622705274926490287[7] = delta_x[7] + nom_x[7];
   out_6622705274926490287[8] = delta_x[8] + nom_x[8];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_1771256764326762224) {
   out_1771256764326762224[0] = -nom_x[0] + true_x[0];
   out_1771256764326762224[1] = -nom_x[1] + true_x[1];
   out_1771256764326762224[2] = -nom_x[2] + true_x[2];
   out_1771256764326762224[3] = -nom_x[3] + true_x[3];
   out_1771256764326762224[4] = -nom_x[4] + true_x[4];
   out_1771256764326762224[5] = -nom_x[5] + true_x[5];
   out_1771256764326762224[6] = -nom_x[6] + true_x[6];
   out_1771256764326762224[7] = -nom_x[7] + true_x[7];
   out_1771256764326762224[8] = -nom_x[8] + true_x[8];
}
void H_mod_fun(double *state, double *out_6833045949303336169) {
   out_6833045949303336169[0] = 1.0;
   out_6833045949303336169[1] = 0.0;
   out_6833045949303336169[2] = 0.0;
   out_6833045949303336169[3] = 0.0;
   out_6833045949303336169[4] = 0.0;
   out_6833045949303336169[5] = 0.0;
   out_6833045949303336169[6] = 0.0;
   out_6833045949303336169[7] = 0.0;
   out_6833045949303336169[8] = 0.0;
   out_6833045949303336169[9] = 0.0;
   out_6833045949303336169[10] = 1.0;
   out_6833045949303336169[11] = 0.0;
   out_6833045949303336169[12] = 0.0;
   out_6833045949303336169[13] = 0.0;
   out_6833045949303336169[14] = 0.0;
   out_6833045949303336169[15] = 0.0;
   out_6833045949303336169[16] = 0.0;
   out_6833045949303336169[17] = 0.0;
   out_6833045949303336169[18] = 0.0;
   out_6833045949303336169[19] = 0.0;
   out_6833045949303336169[20] = 1.0;
   out_6833045949303336169[21] = 0.0;
   out_6833045949303336169[22] = 0.0;
   out_6833045949303336169[23] = 0.0;
   out_6833045949303336169[24] = 0.0;
   out_6833045949303336169[25] = 0.0;
   out_6833045949303336169[26] = 0.0;
   out_6833045949303336169[27] = 0.0;
   out_6833045949303336169[28] = 0.0;
   out_6833045949303336169[29] = 0.0;
   out_6833045949303336169[30] = 1.0;
   out_6833045949303336169[31] = 0.0;
   out_6833045949303336169[32] = 0.0;
   out_6833045949303336169[33] = 0.0;
   out_6833045949303336169[34] = 0.0;
   out_6833045949303336169[35] = 0.0;
   out_6833045949303336169[36] = 0.0;
   out_6833045949303336169[37] = 0.0;
   out_6833045949303336169[38] = 0.0;
   out_6833045949303336169[39] = 0.0;
   out_6833045949303336169[40] = 1.0;
   out_6833045949303336169[41] = 0.0;
   out_6833045949303336169[42] = 0.0;
   out_6833045949303336169[43] = 0.0;
   out_6833045949303336169[44] = 0.0;
   out_6833045949303336169[45] = 0.0;
   out_6833045949303336169[46] = 0.0;
   out_6833045949303336169[47] = 0.0;
   out_6833045949303336169[48] = 0.0;
   out_6833045949303336169[49] = 0.0;
   out_6833045949303336169[50] = 1.0;
   out_6833045949303336169[51] = 0.0;
   out_6833045949303336169[52] = 0.0;
   out_6833045949303336169[53] = 0.0;
   out_6833045949303336169[54] = 0.0;
   out_6833045949303336169[55] = 0.0;
   out_6833045949303336169[56] = 0.0;
   out_6833045949303336169[57] = 0.0;
   out_6833045949303336169[58] = 0.0;
   out_6833045949303336169[59] = 0.0;
   out_6833045949303336169[60] = 1.0;
   out_6833045949303336169[61] = 0.0;
   out_6833045949303336169[62] = 0.0;
   out_6833045949303336169[63] = 0.0;
   out_6833045949303336169[64] = 0.0;
   out_6833045949303336169[65] = 0.0;
   out_6833045949303336169[66] = 0.0;
   out_6833045949303336169[67] = 0.0;
   out_6833045949303336169[68] = 0.0;
   out_6833045949303336169[69] = 0.0;
   out_6833045949303336169[70] = 1.0;
   out_6833045949303336169[71] = 0.0;
   out_6833045949303336169[72] = 0.0;
   out_6833045949303336169[73] = 0.0;
   out_6833045949303336169[74] = 0.0;
   out_6833045949303336169[75] = 0.0;
   out_6833045949303336169[76] = 0.0;
   out_6833045949303336169[77] = 0.0;
   out_6833045949303336169[78] = 0.0;
   out_6833045949303336169[79] = 0.0;
   out_6833045949303336169[80] = 1.0;
}
void f_fun(double *state, double dt, double *out_5595328084688364080) {
   out_5595328084688364080[0] = state[0];
   out_5595328084688364080[1] = state[1];
   out_5595328084688364080[2] = state[2];
   out_5595328084688364080[3] = state[3];
   out_5595328084688364080[4] = state[4];
   out_5595328084688364080[5] = dt*(stiffness_front*(-state[2] - state[3] + state[7])*state[0]/state[1] + (-stiffness_front*state[0] - stiffness_rear*state[0])*state[5]/state[4] + ((-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/state[4] - state[4])*state[6] - 9.8100000000000005*state[8]) + state[5];
   out_5595328084688364080[6] = dt*(center_to_front*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/(rotational_inertia*state[1]) + (-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])*state[5]/(rotational_inertia*state[4]) + (-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])*state[6]/(rotational_inertia*state[4])) + state[6];
   out_5595328084688364080[7] = state[7];
   out_5595328084688364080[8] = state[8];
}
void F_fun(double *state, double dt, double *out_1564610724381608105) {
   out_1564610724381608105[0] = 1;
   out_1564610724381608105[1] = 0;
   out_1564610724381608105[2] = 0;
   out_1564610724381608105[3] = 0;
   out_1564610724381608105[4] = 0;
   out_1564610724381608105[5] = 0;
   out_1564610724381608105[6] = 0;
   out_1564610724381608105[7] = 0;
   out_1564610724381608105[8] = 0;
   out_1564610724381608105[9] = 0;
   out_1564610724381608105[10] = 1;
   out_1564610724381608105[11] = 0;
   out_1564610724381608105[12] = 0;
   out_1564610724381608105[13] = 0;
   out_1564610724381608105[14] = 0;
   out_1564610724381608105[15] = 0;
   out_1564610724381608105[16] = 0;
   out_1564610724381608105[17] = 0;
   out_1564610724381608105[18] = 0;
   out_1564610724381608105[19] = 0;
   out_1564610724381608105[20] = 1;
   out_1564610724381608105[21] = 0;
   out_1564610724381608105[22] = 0;
   out_1564610724381608105[23] = 0;
   out_1564610724381608105[24] = 0;
   out_1564610724381608105[25] = 0;
   out_1564610724381608105[26] = 0;
   out_1564610724381608105[27] = 0;
   out_1564610724381608105[28] = 0;
   out_1564610724381608105[29] = 0;
   out_1564610724381608105[30] = 1;
   out_1564610724381608105[31] = 0;
   out_1564610724381608105[32] = 0;
   out_1564610724381608105[33] = 0;
   out_1564610724381608105[34] = 0;
   out_1564610724381608105[35] = 0;
   out_1564610724381608105[36] = 0;
   out_1564610724381608105[37] = 0;
   out_1564610724381608105[38] = 0;
   out_1564610724381608105[39] = 0;
   out_1564610724381608105[40] = 1;
   out_1564610724381608105[41] = 0;
   out_1564610724381608105[42] = 0;
   out_1564610724381608105[43] = 0;
   out_1564610724381608105[44] = 0;
   out_1564610724381608105[45] = dt*(stiffness_front*(-state[2] - state[3] + state[7])/state[1] + (-stiffness_front - stiffness_rear)*state[5]/state[4] + (-center_to_front*stiffness_front + center_to_rear*stiffness_rear)*state[6]/state[4]);
   out_1564610724381608105[46] = -dt*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/pow(state[1], 2);
   out_1564610724381608105[47] = -dt*stiffness_front*state[0]/state[1];
   out_1564610724381608105[48] = -dt*stiffness_front*state[0]/state[1];
   out_1564610724381608105[49] = dt*(-(-stiffness_front*state[0] - stiffness_rear*state[0])*state[5]/pow(state[4], 2) + (-(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/pow(state[4], 2) - 1)*state[6]);
   out_1564610724381608105[50] = dt*(-stiffness_front*state[0] - stiffness_rear*state[0])/state[4] + 1;
   out_1564610724381608105[51] = dt*((-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/state[4] - state[4]);
   out_1564610724381608105[52] = dt*stiffness_front*state[0]/state[1];
   out_1564610724381608105[53] = -9.8100000000000005*dt;
   out_1564610724381608105[54] = dt*(center_to_front*stiffness_front*(-state[2] - state[3] + state[7])/(rotational_inertia*state[1]) + (-center_to_front*stiffness_front + center_to_rear*stiffness_rear)*state[5]/(rotational_inertia*state[4]) + (-pow(center_to_front, 2)*stiffness_front - pow(center_to_rear, 2)*stiffness_rear)*state[6]/(rotational_inertia*state[4]));
   out_1564610724381608105[55] = -center_to_front*dt*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/(rotational_inertia*pow(state[1], 2));
   out_1564610724381608105[56] = -center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_1564610724381608105[57] = -center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_1564610724381608105[58] = dt*(-(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])*state[5]/(rotational_inertia*pow(state[4], 2)) - (-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])*state[6]/(rotational_inertia*pow(state[4], 2)));
   out_1564610724381608105[59] = dt*(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/(rotational_inertia*state[4]);
   out_1564610724381608105[60] = dt*(-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])/(rotational_inertia*state[4]) + 1;
   out_1564610724381608105[61] = center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_1564610724381608105[62] = 0;
   out_1564610724381608105[63] = 0;
   out_1564610724381608105[64] = 0;
   out_1564610724381608105[65] = 0;
   out_1564610724381608105[66] = 0;
   out_1564610724381608105[67] = 0;
   out_1564610724381608105[68] = 0;
   out_1564610724381608105[69] = 0;
   out_1564610724381608105[70] = 1;
   out_1564610724381608105[71] = 0;
   out_1564610724381608105[72] = 0;
   out_1564610724381608105[73] = 0;
   out_1564610724381608105[74] = 0;
   out_1564610724381608105[75] = 0;
   out_1564610724381608105[76] = 0;
   out_1564610724381608105[77] = 0;
   out_1564610724381608105[78] = 0;
   out_1564610724381608105[79] = 0;
   out_1564610724381608105[80] = 1;
}
void h_25(double *state, double *unused, double *out_2240702359123467110) {
   out_2240702359123467110[0] = state[6];
}
void H_25(double *state, double *unused, double *out_6710006299221550607) {
   out_6710006299221550607[0] = 0;
   out_6710006299221550607[1] = 0;
   out_6710006299221550607[2] = 0;
   out_6710006299221550607[3] = 0;
   out_6710006299221550607[4] = 0;
   out_6710006299221550607[5] = 0;
   out_6710006299221550607[6] = 1;
   out_6710006299221550607[7] = 0;
   out_6710006299221550607[8] = 0;
}
void h_24(double *state, double *unused, double *out_5529533067628406723) {
   out_5529533067628406723[0] = state[4];
   out_5529533067628406723[1] = state[5];
}
void H_24(double *state, double *unused, double *out_7106651603575410102) {
   out_7106651603575410102[0] = 0;
   out_7106651603575410102[1] = 0;
   out_7106651603575410102[2] = 0;
   out_7106651603575410102[3] = 0;
   out_7106651603575410102[4] = 1;
   out_7106651603575410102[5] = 0;
   out_7106651603575410102[6] = 0;
   out_7106651603575410102[7] = 0;
   out_7106651603575410102[8] = 0;
   out_7106651603575410102[9] = 0;
   out_7106651603575410102[10] = 0;
   out_7106651603575410102[11] = 0;
   out_7106651603575410102[12] = 0;
   out_7106651603575410102[13] = 0;
   out_7106651603575410102[14] = 1;
   out_7106651603575410102[15] = 0;
   out_7106651603575410102[16] = 0;
   out_7106651603575410102[17] = 0;
}
void h_30(double *state, double *unused, double *out_2386222183344122081) {
   out_2386222183344122081[0] = state[4];
}
void H_30(double *state, double *unused, double *out_4191673340714301980) {
   out_4191673340714301980[0] = 0;
   out_4191673340714301980[1] = 0;
   out_4191673340714301980[2] = 0;
   out_4191673340714301980[3] = 0;
   out_4191673340714301980[4] = 1;
   out_4191673340714301980[5] = 0;
   out_4191673340714301980[6] = 0;
   out_4191673340714301980[7] = 0;
   out_4191673340714301980[8] = 0;
}
void h_26(double *state, double *unused, double *out_3860228874116051387) {
   out_3860228874116051387[0] = state[7];
}
void H_26(double *state, double *unused, double *out_7995234455613944785) {
   out_7995234455613944785[0] = 0;
   out_7995234455613944785[1] = 0;
   out_7995234455613944785[2] = 0;
   out_7995234455613944785[3] = 0;
   out_7995234455613944785[4] = 0;
   out_7995234455613944785[5] = 0;
   out_7995234455613944785[6] = 0;
   out_7995234455613944785[7] = 1;
   out_7995234455613944785[8] = 0;
}
void h_27(double *state, double *unused, double *out_7466609574958792057) {
   out_7466609574958792057[0] = state[3];
}
void H_27(double *state, double *unused, double *out_6366436652514726891) {
   out_6366436652514726891[0] = 0;
   out_6366436652514726891[1] = 0;
   out_6366436652514726891[2] = 0;
   out_6366436652514726891[3] = 1;
   out_6366436652514726891[4] = 0;
   out_6366436652514726891[5] = 0;
   out_6366436652514726891[6] = 0;
   out_6366436652514726891[7] = 0;
   out_6366436652514726891[8] = 0;
}
void h_29(double *state, double *unused, double *out_4616540520448943698) {
   out_4616540520448943698[0] = state[1];
}
void H_29(double *state, double *unused, double *out_3681441996399909796) {
   out_3681441996399909796[0] = 0;
   out_3681441996399909796[1] = 1;
   out_3681441996399909796[2] = 0;
   out_3681441996399909796[3] = 0;
   out_3681441996399909796[4] = 0;
   out_3681441996399909796[5] = 0;
   out_3681441996399909796[6] = 0;
   out_3681441996399909796[7] = 0;
   out_3681441996399909796[8] = 0;
}
void h_28(double *state, double *unused, double *out_6298865773882650320) {
   out_6298865773882650320[0] = state[0];
}
void H_28(double *state, double *unused, double *out_8763841013469440370) {
   out_8763841013469440370[0] = 1;
   out_8763841013469440370[1] = 0;
   out_8763841013469440370[2] = 0;
   out_8763841013469440370[3] = 0;
   out_8763841013469440370[4] = 0;
   out_8763841013469440370[5] = 0;
   out_8763841013469440370[6] = 0;
   out_8763841013469440370[7] = 0;
   out_8763841013469440370[8] = 0;
}
void h_31(double *state, double *unused, double *out_1396747169130555240) {
   out_1396747169130555240[0] = state[8];
}
void H_31(double *state, double *unused, double *out_7369026353380593309) {
   out_7369026353380593309[0] = 0;
   out_7369026353380593309[1] = 0;
   out_7369026353380593309[2] = 0;
   out_7369026353380593309[3] = 0;
   out_7369026353380593309[4] = 0;
   out_7369026353380593309[5] = 0;
   out_7369026353380593309[6] = 0;
   out_7369026353380593309[7] = 0;
   out_7369026353380593309[8] = 1;
}
#include <eigen3/Eigen/Dense>
#include <iostream>

typedef Eigen::Matrix<double, DIM, DIM, Eigen::RowMajor> DDM;
typedef Eigen::Matrix<double, EDIM, EDIM, Eigen::RowMajor> EEM;
typedef Eigen::Matrix<double, DIM, EDIM, Eigen::RowMajor> DEM;

void predict(double *in_x, double *in_P, double *in_Q, double dt) {
  typedef Eigen::Matrix<double, MEDIM, MEDIM, Eigen::RowMajor> RRM;

  double nx[DIM] = {0};
  double in_F[EDIM*EDIM] = {0};

  // functions from sympy
  f_fun(in_x, dt, nx);
  F_fun(in_x, dt, in_F);


  EEM F(in_F);
  EEM P(in_P);
  EEM Q(in_Q);

  RRM F_main = F.topLeftCorner(MEDIM, MEDIM);
  P.topLeftCorner(MEDIM, MEDIM) = (F_main * P.topLeftCorner(MEDIM, MEDIM)) * F_main.transpose();
  P.topRightCorner(MEDIM, EDIM - MEDIM) = F_main * P.topRightCorner(MEDIM, EDIM - MEDIM);
  P.bottomLeftCorner(EDIM - MEDIM, MEDIM) = P.bottomLeftCorner(EDIM - MEDIM, MEDIM) * F_main.transpose();

  P = P + dt*Q;

  // copy out state
  memcpy(in_x, nx, DIM * sizeof(double));
  memcpy(in_P, P.data(), EDIM * EDIM * sizeof(double));
}

// note: extra_args dim only correct when null space projecting
// otherwise 1
template <int ZDIM, int EADIM, bool MAHA_TEST>
void update(double *in_x, double *in_P, Hfun h_fun, Hfun H_fun, Hfun Hea_fun, double *in_z, double *in_R, double *in_ea, double MAHA_THRESHOLD) {
  typedef Eigen::Matrix<double, ZDIM, ZDIM, Eigen::RowMajor> ZZM;
  typedef Eigen::Matrix<double, ZDIM, DIM, Eigen::RowMajor> ZDM;
  typedef Eigen::Matrix<double, Eigen::Dynamic, EDIM, Eigen::RowMajor> XEM;
  //typedef Eigen::Matrix<double, EDIM, ZDIM, Eigen::RowMajor> EZM;
  typedef Eigen::Matrix<double, Eigen::Dynamic, 1> X1M;
  typedef Eigen::Matrix<double, Eigen::Dynamic, Eigen::Dynamic, Eigen::RowMajor> XXM;

  double in_hx[ZDIM] = {0};
  double in_H[ZDIM * DIM] = {0};
  double in_H_mod[EDIM * DIM] = {0};
  double delta_x[EDIM] = {0};
  double x_new[DIM] = {0};


  // state x, P
  Eigen::Matrix<double, ZDIM, 1> z(in_z);
  EEM P(in_P);
  ZZM pre_R(in_R);

  // functions from sympy
  h_fun(in_x, in_ea, in_hx);
  H_fun(in_x, in_ea, in_H);
  ZDM pre_H(in_H);

  // get y (y = z - hx)
  Eigen::Matrix<double, ZDIM, 1> pre_y(in_hx); pre_y = z - pre_y;
  X1M y; XXM H; XXM R;
  if (Hea_fun){
    typedef Eigen::Matrix<double, ZDIM, EADIM, Eigen::RowMajor> ZAM;
    double in_Hea[ZDIM * EADIM] = {0};
    Hea_fun(in_x, in_ea, in_Hea);
    ZAM Hea(in_Hea);
    XXM A = Hea.transpose().fullPivLu().kernel();


    y = A.transpose() * pre_y;
    H = A.transpose() * pre_H;
    R = A.transpose() * pre_R * A;
  } else {
    y = pre_y;
    H = pre_H;
    R = pre_R;
  }
  // get modified H
  H_mod_fun(in_x, in_H_mod);
  DEM H_mod(in_H_mod);
  XEM H_err = H * H_mod;

  // Do mahalobis distance test
  if (MAHA_TEST){
    XXM a = (H_err * P * H_err.transpose() + R).inverse();
    double maha_dist = y.transpose() * a * y;
    if (maha_dist > MAHA_THRESHOLD){
      R = 1.0e16 * R;
    }
  }

  // Outlier resilient weighting
  double weight = 1;//(1.5)/(1 + y.squaredNorm()/R.sum());

  // kalman gains and I_KH
  XXM S = ((H_err * P) * H_err.transpose()) + R/weight;
  XEM KT = S.fullPivLu().solve(H_err * P.transpose());
  //EZM K = KT.transpose(); TODO: WHY DOES THIS NOT COMPILE?
  //EZM K = S.fullPivLu().solve(H_err * P.transpose()).transpose();
  //std::cout << "Here is the matrix rot:\n" << K << std::endl;
  EEM I_KH = Eigen::Matrix<double, EDIM, EDIM>::Identity() - (KT.transpose() * H_err);

  // update state by injecting dx
  Eigen::Matrix<double, EDIM, 1> dx(delta_x);
  dx  = (KT.transpose() * y);
  memcpy(delta_x, dx.data(), EDIM * sizeof(double));
  err_fun(in_x, delta_x, x_new);
  Eigen::Matrix<double, DIM, 1> x(x_new);

  // update cov
  P = ((I_KH * P) * I_KH.transpose()) + ((KT.transpose() * R) * KT);

  // copy out state
  memcpy(in_x, x.data(), DIM * sizeof(double));
  memcpy(in_P, P.data(), EDIM * EDIM * sizeof(double));
  memcpy(in_z, y.data(), y.rows() * sizeof(double));
}




}
extern "C" {

void car_update_25(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_25, H_25, NULL, in_z, in_R, in_ea, MAHA_THRESH_25);
}
void car_update_24(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<2, 3, 0>(in_x, in_P, h_24, H_24, NULL, in_z, in_R, in_ea, MAHA_THRESH_24);
}
void car_update_30(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_30, H_30, NULL, in_z, in_R, in_ea, MAHA_THRESH_30);
}
void car_update_26(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_26, H_26, NULL, in_z, in_R, in_ea, MAHA_THRESH_26);
}
void car_update_27(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_27, H_27, NULL, in_z, in_R, in_ea, MAHA_THRESH_27);
}
void car_update_29(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_29, H_29, NULL, in_z, in_R, in_ea, MAHA_THRESH_29);
}
void car_update_28(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_28, H_28, NULL, in_z, in_R, in_ea, MAHA_THRESH_28);
}
void car_update_31(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_31, H_31, NULL, in_z, in_R, in_ea, MAHA_THRESH_31);
}
void car_err_fun(double *nom_x, double *delta_x, double *out_6622705274926490287) {
  err_fun(nom_x, delta_x, out_6622705274926490287);
}
void car_inv_err_fun(double *nom_x, double *true_x, double *out_1771256764326762224) {
  inv_err_fun(nom_x, true_x, out_1771256764326762224);
}
void car_H_mod_fun(double *state, double *out_6833045949303336169) {
  H_mod_fun(state, out_6833045949303336169);
}
void car_f_fun(double *state, double dt, double *out_5595328084688364080) {
  f_fun(state,  dt, out_5595328084688364080);
}
void car_F_fun(double *state, double dt, double *out_1564610724381608105) {
  F_fun(state,  dt, out_1564610724381608105);
}
void car_h_25(double *state, double *unused, double *out_2240702359123467110) {
  h_25(state, unused, out_2240702359123467110);
}
void car_H_25(double *state, double *unused, double *out_6710006299221550607) {
  H_25(state, unused, out_6710006299221550607);
}
void car_h_24(double *state, double *unused, double *out_5529533067628406723) {
  h_24(state, unused, out_5529533067628406723);
}
void car_H_24(double *state, double *unused, double *out_7106651603575410102) {
  H_24(state, unused, out_7106651603575410102);
}
void car_h_30(double *state, double *unused, double *out_2386222183344122081) {
  h_30(state, unused, out_2386222183344122081);
}
void car_H_30(double *state, double *unused, double *out_4191673340714301980) {
  H_30(state, unused, out_4191673340714301980);
}
void car_h_26(double *state, double *unused, double *out_3860228874116051387) {
  h_26(state, unused, out_3860228874116051387);
}
void car_H_26(double *state, double *unused, double *out_7995234455613944785) {
  H_26(state, unused, out_7995234455613944785);
}
void car_h_27(double *state, double *unused, double *out_7466609574958792057) {
  h_27(state, unused, out_7466609574958792057);
}
void car_H_27(double *state, double *unused, double *out_6366436652514726891) {
  H_27(state, unused, out_6366436652514726891);
}
void car_h_29(double *state, double *unused, double *out_4616540520448943698) {
  h_29(state, unused, out_4616540520448943698);
}
void car_H_29(double *state, double *unused, double *out_3681441996399909796) {
  H_29(state, unused, out_3681441996399909796);
}
void car_h_28(double *state, double *unused, double *out_6298865773882650320) {
  h_28(state, unused, out_6298865773882650320);
}
void car_H_28(double *state, double *unused, double *out_8763841013469440370) {
  H_28(state, unused, out_8763841013469440370);
}
void car_h_31(double *state, double *unused, double *out_1396747169130555240) {
  h_31(state, unused, out_1396747169130555240);
}
void car_H_31(double *state, double *unused, double *out_7369026353380593309) {
  H_31(state, unused, out_7369026353380593309);
}
void car_predict(double *in_x, double *in_P, double *in_Q, double dt) {
  predict(in_x, in_P, in_Q, dt);
}
void car_set_rotational_inertia(double x) {
  set_rotational_inertia(x);
}
void car_set_center_to_front(double x) {
  set_center_to_front(x);
}
void car_set_center_to_rear(double x) {
  set_center_to_rear(x);
}
void car_set_stiffness_front(double x) {
  set_stiffness_front(x);
}
void car_set_stiffness_rear(double x) {
  set_stiffness_rear(x);
}
}

const EKF car = {
  .name = "car",
  .kinds = { 25, 24, 30, 26, 27, 29, 28, 31 },
  .feature_kinds = {  },
  .f_fun = car_f_fun,
  .F_fun = car_F_fun,
  .err_fun = car_err_fun,
  .inv_err_fun = car_inv_err_fun,
  .H_mod_fun = car_H_mod_fun,
  .predict = car_predict,
  .hs = {
    { 25, car_h_25 },
    { 24, car_h_24 },
    { 30, car_h_30 },
    { 26, car_h_26 },
    { 27, car_h_27 },
    { 29, car_h_29 },
    { 28, car_h_28 },
    { 31, car_h_31 },
  },
  .Hs = {
    { 25, car_H_25 },
    { 24, car_H_24 },
    { 30, car_H_30 },
    { 26, car_H_26 },
    { 27, car_H_27 },
    { 29, car_H_29 },
    { 28, car_H_28 },
    { 31, car_H_31 },
  },
  .updates = {
    { 25, car_update_25 },
    { 24, car_update_24 },
    { 30, car_update_30 },
    { 26, car_update_26 },
    { 27, car_update_27 },
    { 29, car_update_29 },
    { 28, car_update_28 },
    { 31, car_update_31 },
  },
  .Hes = {
  },
  .sets = {
    { "rotational_inertia", car_set_rotational_inertia },
    { "center_to_front", car_set_center_to_front },
    { "center_to_rear", car_set_center_to_rear },
    { "stiffness_front", car_set_stiffness_front },
    { "stiffness_rear", car_set_stiffness_rear },
  },
  .extra_routines = {
  },
};

ekf_lib_init(car)
