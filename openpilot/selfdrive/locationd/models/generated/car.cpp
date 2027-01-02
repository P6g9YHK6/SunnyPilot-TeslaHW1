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
void err_fun(double *nom_x, double *delta_x, double *out_5975203558056701664) {
   out_5975203558056701664[0] = delta_x[0] + nom_x[0];
   out_5975203558056701664[1] = delta_x[1] + nom_x[1];
   out_5975203558056701664[2] = delta_x[2] + nom_x[2];
   out_5975203558056701664[3] = delta_x[3] + nom_x[3];
   out_5975203558056701664[4] = delta_x[4] + nom_x[4];
   out_5975203558056701664[5] = delta_x[5] + nom_x[5];
   out_5975203558056701664[6] = delta_x[6] + nom_x[6];
   out_5975203558056701664[7] = delta_x[7] + nom_x[7];
   out_5975203558056701664[8] = delta_x[8] + nom_x[8];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_7031796958305025639) {
   out_7031796958305025639[0] = -nom_x[0] + true_x[0];
   out_7031796958305025639[1] = -nom_x[1] + true_x[1];
   out_7031796958305025639[2] = -nom_x[2] + true_x[2];
   out_7031796958305025639[3] = -nom_x[3] + true_x[3];
   out_7031796958305025639[4] = -nom_x[4] + true_x[4];
   out_7031796958305025639[5] = -nom_x[5] + true_x[5];
   out_7031796958305025639[6] = -nom_x[6] + true_x[6];
   out_7031796958305025639[7] = -nom_x[7] + true_x[7];
   out_7031796958305025639[8] = -nom_x[8] + true_x[8];
}
void H_mod_fun(double *state, double *out_3866972865060720571) {
   out_3866972865060720571[0] = 1.0;
   out_3866972865060720571[1] = 0.0;
   out_3866972865060720571[2] = 0.0;
   out_3866972865060720571[3] = 0.0;
   out_3866972865060720571[4] = 0.0;
   out_3866972865060720571[5] = 0.0;
   out_3866972865060720571[6] = 0.0;
   out_3866972865060720571[7] = 0.0;
   out_3866972865060720571[8] = 0.0;
   out_3866972865060720571[9] = 0.0;
   out_3866972865060720571[10] = 1.0;
   out_3866972865060720571[11] = 0.0;
   out_3866972865060720571[12] = 0.0;
   out_3866972865060720571[13] = 0.0;
   out_3866972865060720571[14] = 0.0;
   out_3866972865060720571[15] = 0.0;
   out_3866972865060720571[16] = 0.0;
   out_3866972865060720571[17] = 0.0;
   out_3866972865060720571[18] = 0.0;
   out_3866972865060720571[19] = 0.0;
   out_3866972865060720571[20] = 1.0;
   out_3866972865060720571[21] = 0.0;
   out_3866972865060720571[22] = 0.0;
   out_3866972865060720571[23] = 0.0;
   out_3866972865060720571[24] = 0.0;
   out_3866972865060720571[25] = 0.0;
   out_3866972865060720571[26] = 0.0;
   out_3866972865060720571[27] = 0.0;
   out_3866972865060720571[28] = 0.0;
   out_3866972865060720571[29] = 0.0;
   out_3866972865060720571[30] = 1.0;
   out_3866972865060720571[31] = 0.0;
   out_3866972865060720571[32] = 0.0;
   out_3866972865060720571[33] = 0.0;
   out_3866972865060720571[34] = 0.0;
   out_3866972865060720571[35] = 0.0;
   out_3866972865060720571[36] = 0.0;
   out_3866972865060720571[37] = 0.0;
   out_3866972865060720571[38] = 0.0;
   out_3866972865060720571[39] = 0.0;
   out_3866972865060720571[40] = 1.0;
   out_3866972865060720571[41] = 0.0;
   out_3866972865060720571[42] = 0.0;
   out_3866972865060720571[43] = 0.0;
   out_3866972865060720571[44] = 0.0;
   out_3866972865060720571[45] = 0.0;
   out_3866972865060720571[46] = 0.0;
   out_3866972865060720571[47] = 0.0;
   out_3866972865060720571[48] = 0.0;
   out_3866972865060720571[49] = 0.0;
   out_3866972865060720571[50] = 1.0;
   out_3866972865060720571[51] = 0.0;
   out_3866972865060720571[52] = 0.0;
   out_3866972865060720571[53] = 0.0;
   out_3866972865060720571[54] = 0.0;
   out_3866972865060720571[55] = 0.0;
   out_3866972865060720571[56] = 0.0;
   out_3866972865060720571[57] = 0.0;
   out_3866972865060720571[58] = 0.0;
   out_3866972865060720571[59] = 0.0;
   out_3866972865060720571[60] = 1.0;
   out_3866972865060720571[61] = 0.0;
   out_3866972865060720571[62] = 0.0;
   out_3866972865060720571[63] = 0.0;
   out_3866972865060720571[64] = 0.0;
   out_3866972865060720571[65] = 0.0;
   out_3866972865060720571[66] = 0.0;
   out_3866972865060720571[67] = 0.0;
   out_3866972865060720571[68] = 0.0;
   out_3866972865060720571[69] = 0.0;
   out_3866972865060720571[70] = 1.0;
   out_3866972865060720571[71] = 0.0;
   out_3866972865060720571[72] = 0.0;
   out_3866972865060720571[73] = 0.0;
   out_3866972865060720571[74] = 0.0;
   out_3866972865060720571[75] = 0.0;
   out_3866972865060720571[76] = 0.0;
   out_3866972865060720571[77] = 0.0;
   out_3866972865060720571[78] = 0.0;
   out_3866972865060720571[79] = 0.0;
   out_3866972865060720571[80] = 1.0;
}
void f_fun(double *state, double dt, double *out_2167350661545171061) {
   out_2167350661545171061[0] = state[0];
   out_2167350661545171061[1] = state[1];
   out_2167350661545171061[2] = state[2];
   out_2167350661545171061[3] = state[3];
   out_2167350661545171061[4] = state[4];
   out_2167350661545171061[5] = dt*(stiffness_front*(-state[2] - state[3] + state[7])*state[0]/state[1] + (-stiffness_front*state[0] - stiffness_rear*state[0])*state[5]/state[4] + ((-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/state[4] - state[4])*state[6] - 9.8100000000000005*state[8]) + state[5];
   out_2167350661545171061[6] = dt*(center_to_front*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/(rotational_inertia*state[1]) + (-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])*state[5]/(rotational_inertia*state[4]) + (-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])*state[6]/(rotational_inertia*state[4])) + state[6];
   out_2167350661545171061[7] = state[7];
   out_2167350661545171061[8] = state[8];
}
void F_fun(double *state, double dt, double *out_4648053303385648523) {
   out_4648053303385648523[0] = 1;
   out_4648053303385648523[1] = 0;
   out_4648053303385648523[2] = 0;
   out_4648053303385648523[3] = 0;
   out_4648053303385648523[4] = 0;
   out_4648053303385648523[5] = 0;
   out_4648053303385648523[6] = 0;
   out_4648053303385648523[7] = 0;
   out_4648053303385648523[8] = 0;
   out_4648053303385648523[9] = 0;
   out_4648053303385648523[10] = 1;
   out_4648053303385648523[11] = 0;
   out_4648053303385648523[12] = 0;
   out_4648053303385648523[13] = 0;
   out_4648053303385648523[14] = 0;
   out_4648053303385648523[15] = 0;
   out_4648053303385648523[16] = 0;
   out_4648053303385648523[17] = 0;
   out_4648053303385648523[18] = 0;
   out_4648053303385648523[19] = 0;
   out_4648053303385648523[20] = 1;
   out_4648053303385648523[21] = 0;
   out_4648053303385648523[22] = 0;
   out_4648053303385648523[23] = 0;
   out_4648053303385648523[24] = 0;
   out_4648053303385648523[25] = 0;
   out_4648053303385648523[26] = 0;
   out_4648053303385648523[27] = 0;
   out_4648053303385648523[28] = 0;
   out_4648053303385648523[29] = 0;
   out_4648053303385648523[30] = 1;
   out_4648053303385648523[31] = 0;
   out_4648053303385648523[32] = 0;
   out_4648053303385648523[33] = 0;
   out_4648053303385648523[34] = 0;
   out_4648053303385648523[35] = 0;
   out_4648053303385648523[36] = 0;
   out_4648053303385648523[37] = 0;
   out_4648053303385648523[38] = 0;
   out_4648053303385648523[39] = 0;
   out_4648053303385648523[40] = 1;
   out_4648053303385648523[41] = 0;
   out_4648053303385648523[42] = 0;
   out_4648053303385648523[43] = 0;
   out_4648053303385648523[44] = 0;
   out_4648053303385648523[45] = dt*(stiffness_front*(-state[2] - state[3] + state[7])/state[1] + (-stiffness_front - stiffness_rear)*state[5]/state[4] + (-center_to_front*stiffness_front + center_to_rear*stiffness_rear)*state[6]/state[4]);
   out_4648053303385648523[46] = -dt*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/pow(state[1], 2);
   out_4648053303385648523[47] = -dt*stiffness_front*state[0]/state[1];
   out_4648053303385648523[48] = -dt*stiffness_front*state[0]/state[1];
   out_4648053303385648523[49] = dt*(-(-stiffness_front*state[0] - stiffness_rear*state[0])*state[5]/pow(state[4], 2) + (-(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/pow(state[4], 2) - 1)*state[6]);
   out_4648053303385648523[50] = dt*(-stiffness_front*state[0] - stiffness_rear*state[0])/state[4] + 1;
   out_4648053303385648523[51] = dt*((-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/state[4] - state[4]);
   out_4648053303385648523[52] = dt*stiffness_front*state[0]/state[1];
   out_4648053303385648523[53] = -9.8100000000000005*dt;
   out_4648053303385648523[54] = dt*(center_to_front*stiffness_front*(-state[2] - state[3] + state[7])/(rotational_inertia*state[1]) + (-center_to_front*stiffness_front + center_to_rear*stiffness_rear)*state[5]/(rotational_inertia*state[4]) + (-pow(center_to_front, 2)*stiffness_front - pow(center_to_rear, 2)*stiffness_rear)*state[6]/(rotational_inertia*state[4]));
   out_4648053303385648523[55] = -center_to_front*dt*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/(rotational_inertia*pow(state[1], 2));
   out_4648053303385648523[56] = -center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_4648053303385648523[57] = -center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_4648053303385648523[58] = dt*(-(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])*state[5]/(rotational_inertia*pow(state[4], 2)) - (-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])*state[6]/(rotational_inertia*pow(state[4], 2)));
   out_4648053303385648523[59] = dt*(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/(rotational_inertia*state[4]);
   out_4648053303385648523[60] = dt*(-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])/(rotational_inertia*state[4]) + 1;
   out_4648053303385648523[61] = center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_4648053303385648523[62] = 0;
   out_4648053303385648523[63] = 0;
   out_4648053303385648523[64] = 0;
   out_4648053303385648523[65] = 0;
   out_4648053303385648523[66] = 0;
   out_4648053303385648523[67] = 0;
   out_4648053303385648523[68] = 0;
   out_4648053303385648523[69] = 0;
   out_4648053303385648523[70] = 1;
   out_4648053303385648523[71] = 0;
   out_4648053303385648523[72] = 0;
   out_4648053303385648523[73] = 0;
   out_4648053303385648523[74] = 0;
   out_4648053303385648523[75] = 0;
   out_4648053303385648523[76] = 0;
   out_4648053303385648523[77] = 0;
   out_4648053303385648523[78] = 0;
   out_4648053303385648523[79] = 0;
   out_4648053303385648523[80] = 1;
}
void h_25(double *state, double *unused, double *out_2832318458842371906) {
   out_2832318458842371906[0] = state[6];
}
void H_25(double *state, double *unused, double *out_5171311975252692191) {
   out_5171311975252692191[0] = 0;
   out_5171311975252692191[1] = 0;
   out_5171311975252692191[2] = 0;
   out_5171311975252692191[3] = 0;
   out_5171311975252692191[4] = 0;
   out_5171311975252692191[5] = 0;
   out_5171311975252692191[6] = 1;
   out_5171311975252692191[7] = 0;
   out_5171311975252692191[8] = 0;
}
void h_24(double *state, double *unused, double *out_4738624469311083607) {
   out_4738624469311083607[0] = state[4];
   out_4738624469311083607[1] = state[5];
}
void H_24(double *state, double *unused, double *out_640073655770084774) {
   out_640073655770084774[0] = 0;
   out_640073655770084774[1] = 0;
   out_640073655770084774[2] = 0;
   out_640073655770084774[3] = 0;
   out_640073655770084774[4] = 1;
   out_640073655770084774[5] = 0;
   out_640073655770084774[6] = 0;
   out_640073655770084774[7] = 0;
   out_640073655770084774[8] = 0;
   out_640073655770084774[9] = 0;
   out_640073655770084774[10] = 0;
   out_640073655770084774[11] = 0;
   out_640073655770084774[12] = 0;
   out_640073655770084774[13] = 0;
   out_640073655770084774[14] = 1;
   out_640073655770084774[15] = 0;
   out_640073655770084774[16] = 0;
   out_640073655770084774[17] = 0;
}
void h_30(double *state, double *unused, double *out_2781358344732345319) {
   out_2781358344732345319[0] = state[4];
}
void H_30(double *state, double *unused, double *out_5300650922395932261) {
   out_5300650922395932261[0] = 0;
   out_5300650922395932261[1] = 0;
   out_5300650922395932261[2] = 0;
   out_5300650922395932261[3] = 0;
   out_5300650922395932261[4] = 1;
   out_5300650922395932261[5] = 0;
   out_5300650922395932261[6] = 0;
   out_5300650922395932261[7] = 0;
   out_5300650922395932261[8] = 0;
}
void h_26(double *state, double *unused, double *out_4221404359060720460) {
   out_4221404359060720460[0] = state[7];
}
void H_26(double *state, double *unused, double *out_8912815294126748415) {
   out_8912815294126748415[0] = 0;
   out_8912815294126748415[1] = 0;
   out_8912815294126748415[2] = 0;
   out_8912815294126748415[3] = 0;
   out_8912815294126748415[4] = 0;
   out_8912815294126748415[5] = 0;
   out_8912815294126748415[6] = 0;
   out_8912815294126748415[7] = 1;
   out_8912815294126748415[8] = 0;
}
void h_27(double *state, double *unused, double *out_3045967028716343182) {
   out_3045967028716343182[0] = state[3];
}
void H_27(double *state, double *unused, double *out_7475414234196357172) {
   out_7475414234196357172[0] = 0;
   out_7475414234196357172[1] = 0;
   out_7475414234196357172[2] = 0;
   out_7475414234196357172[3] = 1;
   out_7475414234196357172[4] = 0;
   out_7475414234196357172[5] = 0;
   out_7475414234196357172[6] = 0;
   out_7475414234196357172[7] = 0;
   out_7475414234196357172[8] = 0;
}
void h_29(double *state, double *unused, double *out_4157248928269642788) {
   out_4157248928269642788[0] = state[1];
}
void H_29(double *state, double *unused, double *out_9188776961065908205) {
   out_9188776961065908205[0] = 0;
   out_9188776961065908205[1] = 1;
   out_9188776961065908205[2] = 0;
   out_9188776961065908205[3] = 0;
   out_9188776961065908205[4] = 0;
   out_9188776961065908205[5] = 0;
   out_9188776961065908205[6] = 0;
   out_9188776961065908205[7] = 0;
   out_9188776961065908205[8] = 0;
}
void h_28(double *state, double *unused, double *out_8047640296377188827) {
   out_8047640296377188827[0] = state[0];
}
void H_28(double *state, double *unused, double *out_7225146689500581954) {
   out_7225146689500581954[0] = 1;
   out_7225146689500581954[1] = 0;
   out_7225146689500581954[2] = 0;
   out_7225146689500581954[3] = 0;
   out_7225146689500581954[4] = 0;
   out_7225146689500581954[5] = 0;
   out_7225146689500581954[6] = 0;
   out_7225146689500581954[7] = 0;
   out_7225146689500581954[8] = 0;
}
void h_31(double *state, double *unused, double *out_5807559017876169978) {
   out_5807559017876169978[0] = state[8];
}
void H_31(double *state, double *unused, double *out_5140666013375731763) {
   out_5140666013375731763[0] = 0;
   out_5140666013375731763[1] = 0;
   out_5140666013375731763[2] = 0;
   out_5140666013375731763[3] = 0;
   out_5140666013375731763[4] = 0;
   out_5140666013375731763[5] = 0;
   out_5140666013375731763[6] = 0;
   out_5140666013375731763[7] = 0;
   out_5140666013375731763[8] = 1;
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
void car_err_fun(double *nom_x, double *delta_x, double *out_5975203558056701664) {
  err_fun(nom_x, delta_x, out_5975203558056701664);
}
void car_inv_err_fun(double *nom_x, double *true_x, double *out_7031796958305025639) {
  inv_err_fun(nom_x, true_x, out_7031796958305025639);
}
void car_H_mod_fun(double *state, double *out_3866972865060720571) {
  H_mod_fun(state, out_3866972865060720571);
}
void car_f_fun(double *state, double dt, double *out_2167350661545171061) {
  f_fun(state,  dt, out_2167350661545171061);
}
void car_F_fun(double *state, double dt, double *out_4648053303385648523) {
  F_fun(state,  dt, out_4648053303385648523);
}
void car_h_25(double *state, double *unused, double *out_2832318458842371906) {
  h_25(state, unused, out_2832318458842371906);
}
void car_H_25(double *state, double *unused, double *out_5171311975252692191) {
  H_25(state, unused, out_5171311975252692191);
}
void car_h_24(double *state, double *unused, double *out_4738624469311083607) {
  h_24(state, unused, out_4738624469311083607);
}
void car_H_24(double *state, double *unused, double *out_640073655770084774) {
  H_24(state, unused, out_640073655770084774);
}
void car_h_30(double *state, double *unused, double *out_2781358344732345319) {
  h_30(state, unused, out_2781358344732345319);
}
void car_H_30(double *state, double *unused, double *out_5300650922395932261) {
  H_30(state, unused, out_5300650922395932261);
}
void car_h_26(double *state, double *unused, double *out_4221404359060720460) {
  h_26(state, unused, out_4221404359060720460);
}
void car_H_26(double *state, double *unused, double *out_8912815294126748415) {
  H_26(state, unused, out_8912815294126748415);
}
void car_h_27(double *state, double *unused, double *out_3045967028716343182) {
  h_27(state, unused, out_3045967028716343182);
}
void car_H_27(double *state, double *unused, double *out_7475414234196357172) {
  H_27(state, unused, out_7475414234196357172);
}
void car_h_29(double *state, double *unused, double *out_4157248928269642788) {
  h_29(state, unused, out_4157248928269642788);
}
void car_H_29(double *state, double *unused, double *out_9188776961065908205) {
  H_29(state, unused, out_9188776961065908205);
}
void car_h_28(double *state, double *unused, double *out_8047640296377188827) {
  h_28(state, unused, out_8047640296377188827);
}
void car_H_28(double *state, double *unused, double *out_7225146689500581954) {
  H_28(state, unused, out_7225146689500581954);
}
void car_h_31(double *state, double *unused, double *out_5807559017876169978) {
  h_31(state, unused, out_5807559017876169978);
}
void car_H_31(double *state, double *unused, double *out_5140666013375731763) {
  H_31(state, unused, out_5140666013375731763);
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
