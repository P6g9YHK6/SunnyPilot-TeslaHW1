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
void err_fun(double *nom_x, double *delta_x, double *out_3019418006616986836) {
   out_3019418006616986836[0] = delta_x[0] + nom_x[0];
   out_3019418006616986836[1] = delta_x[1] + nom_x[1];
   out_3019418006616986836[2] = delta_x[2] + nom_x[2];
   out_3019418006616986836[3] = delta_x[3] + nom_x[3];
   out_3019418006616986836[4] = delta_x[4] + nom_x[4];
   out_3019418006616986836[5] = delta_x[5] + nom_x[5];
   out_3019418006616986836[6] = delta_x[6] + nom_x[6];
   out_3019418006616986836[7] = delta_x[7] + nom_x[7];
   out_3019418006616986836[8] = delta_x[8] + nom_x[8];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_1963868500135352852) {
   out_1963868500135352852[0] = -nom_x[0] + true_x[0];
   out_1963868500135352852[1] = -nom_x[1] + true_x[1];
   out_1963868500135352852[2] = -nom_x[2] + true_x[2];
   out_1963868500135352852[3] = -nom_x[3] + true_x[3];
   out_1963868500135352852[4] = -nom_x[4] + true_x[4];
   out_1963868500135352852[5] = -nom_x[5] + true_x[5];
   out_1963868500135352852[6] = -nom_x[6] + true_x[6];
   out_1963868500135352852[7] = -nom_x[7] + true_x[7];
   out_1963868500135352852[8] = -nom_x[8] + true_x[8];
}
void H_mod_fun(double *state, double *out_1896394466760699605) {
   out_1896394466760699605[0] = 1.0;
   out_1896394466760699605[1] = 0.0;
   out_1896394466760699605[2] = 0.0;
   out_1896394466760699605[3] = 0.0;
   out_1896394466760699605[4] = 0.0;
   out_1896394466760699605[5] = 0.0;
   out_1896394466760699605[6] = 0.0;
   out_1896394466760699605[7] = 0.0;
   out_1896394466760699605[8] = 0.0;
   out_1896394466760699605[9] = 0.0;
   out_1896394466760699605[10] = 1.0;
   out_1896394466760699605[11] = 0.0;
   out_1896394466760699605[12] = 0.0;
   out_1896394466760699605[13] = 0.0;
   out_1896394466760699605[14] = 0.0;
   out_1896394466760699605[15] = 0.0;
   out_1896394466760699605[16] = 0.0;
   out_1896394466760699605[17] = 0.0;
   out_1896394466760699605[18] = 0.0;
   out_1896394466760699605[19] = 0.0;
   out_1896394466760699605[20] = 1.0;
   out_1896394466760699605[21] = 0.0;
   out_1896394466760699605[22] = 0.0;
   out_1896394466760699605[23] = 0.0;
   out_1896394466760699605[24] = 0.0;
   out_1896394466760699605[25] = 0.0;
   out_1896394466760699605[26] = 0.0;
   out_1896394466760699605[27] = 0.0;
   out_1896394466760699605[28] = 0.0;
   out_1896394466760699605[29] = 0.0;
   out_1896394466760699605[30] = 1.0;
   out_1896394466760699605[31] = 0.0;
   out_1896394466760699605[32] = 0.0;
   out_1896394466760699605[33] = 0.0;
   out_1896394466760699605[34] = 0.0;
   out_1896394466760699605[35] = 0.0;
   out_1896394466760699605[36] = 0.0;
   out_1896394466760699605[37] = 0.0;
   out_1896394466760699605[38] = 0.0;
   out_1896394466760699605[39] = 0.0;
   out_1896394466760699605[40] = 1.0;
   out_1896394466760699605[41] = 0.0;
   out_1896394466760699605[42] = 0.0;
   out_1896394466760699605[43] = 0.0;
   out_1896394466760699605[44] = 0.0;
   out_1896394466760699605[45] = 0.0;
   out_1896394466760699605[46] = 0.0;
   out_1896394466760699605[47] = 0.0;
   out_1896394466760699605[48] = 0.0;
   out_1896394466760699605[49] = 0.0;
   out_1896394466760699605[50] = 1.0;
   out_1896394466760699605[51] = 0.0;
   out_1896394466760699605[52] = 0.0;
   out_1896394466760699605[53] = 0.0;
   out_1896394466760699605[54] = 0.0;
   out_1896394466760699605[55] = 0.0;
   out_1896394466760699605[56] = 0.0;
   out_1896394466760699605[57] = 0.0;
   out_1896394466760699605[58] = 0.0;
   out_1896394466760699605[59] = 0.0;
   out_1896394466760699605[60] = 1.0;
   out_1896394466760699605[61] = 0.0;
   out_1896394466760699605[62] = 0.0;
   out_1896394466760699605[63] = 0.0;
   out_1896394466760699605[64] = 0.0;
   out_1896394466760699605[65] = 0.0;
   out_1896394466760699605[66] = 0.0;
   out_1896394466760699605[67] = 0.0;
   out_1896394466760699605[68] = 0.0;
   out_1896394466760699605[69] = 0.0;
   out_1896394466760699605[70] = 1.0;
   out_1896394466760699605[71] = 0.0;
   out_1896394466760699605[72] = 0.0;
   out_1896394466760699605[73] = 0.0;
   out_1896394466760699605[74] = 0.0;
   out_1896394466760699605[75] = 0.0;
   out_1896394466760699605[76] = 0.0;
   out_1896394466760699605[77] = 0.0;
   out_1896394466760699605[78] = 0.0;
   out_1896394466760699605[79] = 0.0;
   out_1896394466760699605[80] = 1.0;
}
void f_fun(double *state, double dt, double *out_2176207414698123117) {
   out_2176207414698123117[0] = state[0];
   out_2176207414698123117[1] = state[1];
   out_2176207414698123117[2] = state[2];
   out_2176207414698123117[3] = state[3];
   out_2176207414698123117[4] = state[4];
   out_2176207414698123117[5] = dt*(stiffness_front*(-state[2] - state[3] + state[7])*state[0]/state[1] + (-stiffness_front*state[0] - stiffness_rear*state[0])*state[5]/state[4] + ((-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/state[4] - state[4])*state[6] - 9.8100000000000005*state[8]) + state[5];
   out_2176207414698123117[6] = dt*(center_to_front*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/(rotational_inertia*state[1]) + (-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])*state[5]/(rotational_inertia*state[4]) + (-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])*state[6]/(rotational_inertia*state[4])) + state[6];
   out_2176207414698123117[7] = state[7];
   out_2176207414698123117[8] = state[8];
}
void F_fun(double *state, double dt, double *out_1140642922473652447) {
   out_1140642922473652447[0] = 1;
   out_1140642922473652447[1] = 0;
   out_1140642922473652447[2] = 0;
   out_1140642922473652447[3] = 0;
   out_1140642922473652447[4] = 0;
   out_1140642922473652447[5] = 0;
   out_1140642922473652447[6] = 0;
   out_1140642922473652447[7] = 0;
   out_1140642922473652447[8] = 0;
   out_1140642922473652447[9] = 0;
   out_1140642922473652447[10] = 1;
   out_1140642922473652447[11] = 0;
   out_1140642922473652447[12] = 0;
   out_1140642922473652447[13] = 0;
   out_1140642922473652447[14] = 0;
   out_1140642922473652447[15] = 0;
   out_1140642922473652447[16] = 0;
   out_1140642922473652447[17] = 0;
   out_1140642922473652447[18] = 0;
   out_1140642922473652447[19] = 0;
   out_1140642922473652447[20] = 1;
   out_1140642922473652447[21] = 0;
   out_1140642922473652447[22] = 0;
   out_1140642922473652447[23] = 0;
   out_1140642922473652447[24] = 0;
   out_1140642922473652447[25] = 0;
   out_1140642922473652447[26] = 0;
   out_1140642922473652447[27] = 0;
   out_1140642922473652447[28] = 0;
   out_1140642922473652447[29] = 0;
   out_1140642922473652447[30] = 1;
   out_1140642922473652447[31] = 0;
   out_1140642922473652447[32] = 0;
   out_1140642922473652447[33] = 0;
   out_1140642922473652447[34] = 0;
   out_1140642922473652447[35] = 0;
   out_1140642922473652447[36] = 0;
   out_1140642922473652447[37] = 0;
   out_1140642922473652447[38] = 0;
   out_1140642922473652447[39] = 0;
   out_1140642922473652447[40] = 1;
   out_1140642922473652447[41] = 0;
   out_1140642922473652447[42] = 0;
   out_1140642922473652447[43] = 0;
   out_1140642922473652447[44] = 0;
   out_1140642922473652447[45] = dt*(stiffness_front*(-state[2] - state[3] + state[7])/state[1] + (-stiffness_front - stiffness_rear)*state[5]/state[4] + (-center_to_front*stiffness_front + center_to_rear*stiffness_rear)*state[6]/state[4]);
   out_1140642922473652447[46] = -dt*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/pow(state[1], 2);
   out_1140642922473652447[47] = -dt*stiffness_front*state[0]/state[1];
   out_1140642922473652447[48] = -dt*stiffness_front*state[0]/state[1];
   out_1140642922473652447[49] = dt*(-(-stiffness_front*state[0] - stiffness_rear*state[0])*state[5]/pow(state[4], 2) + (-(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/pow(state[4], 2) - 1)*state[6]);
   out_1140642922473652447[50] = dt*(-stiffness_front*state[0] - stiffness_rear*state[0])/state[4] + 1;
   out_1140642922473652447[51] = dt*((-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/state[4] - state[4]);
   out_1140642922473652447[52] = dt*stiffness_front*state[0]/state[1];
   out_1140642922473652447[53] = -9.8100000000000005*dt;
   out_1140642922473652447[54] = dt*(center_to_front*stiffness_front*(-state[2] - state[3] + state[7])/(rotational_inertia*state[1]) + (-center_to_front*stiffness_front + center_to_rear*stiffness_rear)*state[5]/(rotational_inertia*state[4]) + (-pow(center_to_front, 2)*stiffness_front - pow(center_to_rear, 2)*stiffness_rear)*state[6]/(rotational_inertia*state[4]));
   out_1140642922473652447[55] = -center_to_front*dt*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/(rotational_inertia*pow(state[1], 2));
   out_1140642922473652447[56] = -center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_1140642922473652447[57] = -center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_1140642922473652447[58] = dt*(-(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])*state[5]/(rotational_inertia*pow(state[4], 2)) - (-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])*state[6]/(rotational_inertia*pow(state[4], 2)));
   out_1140642922473652447[59] = dt*(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/(rotational_inertia*state[4]);
   out_1140642922473652447[60] = dt*(-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])/(rotational_inertia*state[4]) + 1;
   out_1140642922473652447[61] = center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_1140642922473652447[62] = 0;
   out_1140642922473652447[63] = 0;
   out_1140642922473652447[64] = 0;
   out_1140642922473652447[65] = 0;
   out_1140642922473652447[66] = 0;
   out_1140642922473652447[67] = 0;
   out_1140642922473652447[68] = 0;
   out_1140642922473652447[69] = 0;
   out_1140642922473652447[70] = 1;
   out_1140642922473652447[71] = 0;
   out_1140642922473652447[72] = 0;
   out_1140642922473652447[73] = 0;
   out_1140642922473652447[74] = 0;
   out_1140642922473652447[75] = 0;
   out_1140642922473652447[76] = 0;
   out_1140642922473652447[77] = 0;
   out_1140642922473652447[78] = 0;
   out_1140642922473652447[79] = 0;
   out_1140642922473652447[80] = 1;
}
void h_25(double *state, double *unused, double *out_8553829422269921217) {
   out_8553829422269921217[0] = state[6];
}
void H_25(double *state, double *unused, double *out_7786191746889583414) {
   out_7786191746889583414[0] = 0;
   out_7786191746889583414[1] = 0;
   out_7786191746889583414[2] = 0;
   out_7786191746889583414[3] = 0;
   out_7786191746889583414[4] = 0;
   out_7786191746889583414[5] = 0;
   out_7786191746889583414[6] = 1;
   out_7786191746889583414[7] = 0;
   out_7786191746889583414[8] = 0;
}
void h_24(double *state, double *unused, double *out_362964223140378141) {
   out_362964223140378141[0] = state[4];
   out_362964223140378141[1] = state[5];
}
void H_24(double *state, double *unused, double *out_4228266148087260278) {
   out_4228266148087260278[0] = 0;
   out_4228266148087260278[1] = 0;
   out_4228266148087260278[2] = 0;
   out_4228266148087260278[3] = 0;
   out_4228266148087260278[4] = 1;
   out_4228266148087260278[5] = 0;
   out_4228266148087260278[6] = 0;
   out_4228266148087260278[7] = 0;
   out_4228266148087260278[8] = 0;
   out_4228266148087260278[9] = 0;
   out_4228266148087260278[10] = 0;
   out_4228266148087260278[11] = 0;
   out_4228266148087260278[12] = 0;
   out_4228266148087260278[13] = 0;
   out_4228266148087260278[14] = 1;
   out_4228266148087260278[15] = 0;
   out_4228266148087260278[16] = 0;
   out_4228266148087260278[17] = 0;
}
void h_30(double *state, double *unused, double *out_4692145945841419565) {
   out_4692145945841419565[0] = state[4];
}
void H_30(double *state, double *unused, double *out_5267858788382334787) {
   out_5267858788382334787[0] = 0;
   out_5267858788382334787[1] = 0;
   out_5267858788382334787[2] = 0;
   out_5267858788382334787[3] = 0;
   out_5267858788382334787[4] = 1;
   out_5267858788382334787[5] = 0;
   out_5267858788382334787[6] = 0;
   out_5267858788382334787[7] = 0;
   out_5267858788382334787[8] = 0;
}
void h_26(double *state, double *unused, double *out_3001698111105738605) {
   out_3001698111105738605[0] = state[7];
}
void H_26(double *state, double *unused, double *out_4481665777128782813) {
   out_4481665777128782813[0] = 0;
   out_4481665777128782813[1] = 0;
   out_4481665777128782813[2] = 0;
   out_4481665777128782813[3] = 0;
   out_4481665777128782813[4] = 0;
   out_4481665777128782813[5] = 0;
   out_4481665777128782813[6] = 0;
   out_4481665777128782813[7] = 1;
   out_4481665777128782813[8] = 0;
}
void h_27(double *state, double *unused, double *out_910945479432789634) {
   out_910945479432789634[0] = state[3];
}
void H_27(double *state, double *unused, double *out_3044264717198391570) {
   out_3044264717198391570[0] = 0;
   out_3044264717198391570[1] = 0;
   out_3044264717198391570[2] = 0;
   out_3044264717198391570[3] = 1;
   out_3044264717198391570[4] = 0;
   out_3044264717198391570[5] = 0;
   out_3044264717198391570[6] = 0;
   out_3044264717198391570[7] = 0;
   out_3044264717198391570[8] = 0;
}
void h_29(double *state, double *unused, double *out_309527321819426080) {
   out_309527321819426080[0] = state[1];
}
void H_29(double *state, double *unused, double *out_4757627444067942603) {
   out_4757627444067942603[0] = 0;
   out_4757627444067942603[1] = 1;
   out_4757627444067942603[2] = 0;
   out_4757627444067942603[3] = 0;
   out_4757627444067942603[4] = 0;
   out_4757627444067942603[5] = 0;
   out_4757627444067942603[6] = 0;
   out_4757627444067942603[7] = 0;
   out_4757627444067942603[8] = 0;
}
void h_28(double *state, double *unused, double *out_6136852695268114581) {
   out_6136852695268114581[0] = state[0];
}
void H_28(double *state, double *unused, double *out_8606717612572078439) {
   out_8606717612572078439[0] = 1;
   out_8606717612572078439[1] = 0;
   out_8606717612572078439[2] = 0;
   out_8606717612572078439[3] = 0;
   out_8606717612572078439[4] = 0;
   out_8606717612572078439[5] = 0;
   out_8606717612572078439[6] = 0;
   out_8606717612572078439[7] = 0;
   out_8606717612572078439[8] = 0;
}
void h_31(double *state, double *unused, double *out_7728177316482078361) {
   out_7728177316482078361[0] = state[8];
}
void H_31(double *state, double *unused, double *out_6292840905712560502) {
   out_6292840905712560502[0] = 0;
   out_6292840905712560502[1] = 0;
   out_6292840905712560502[2] = 0;
   out_6292840905712560502[3] = 0;
   out_6292840905712560502[4] = 0;
   out_6292840905712560502[5] = 0;
   out_6292840905712560502[6] = 0;
   out_6292840905712560502[7] = 0;
   out_6292840905712560502[8] = 1;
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
void car_err_fun(double *nom_x, double *delta_x, double *out_3019418006616986836) {
  err_fun(nom_x, delta_x, out_3019418006616986836);
}
void car_inv_err_fun(double *nom_x, double *true_x, double *out_1963868500135352852) {
  inv_err_fun(nom_x, true_x, out_1963868500135352852);
}
void car_H_mod_fun(double *state, double *out_1896394466760699605) {
  H_mod_fun(state, out_1896394466760699605);
}
void car_f_fun(double *state, double dt, double *out_2176207414698123117) {
  f_fun(state,  dt, out_2176207414698123117);
}
void car_F_fun(double *state, double dt, double *out_1140642922473652447) {
  F_fun(state,  dt, out_1140642922473652447);
}
void car_h_25(double *state, double *unused, double *out_8553829422269921217) {
  h_25(state, unused, out_8553829422269921217);
}
void car_H_25(double *state, double *unused, double *out_7786191746889583414) {
  H_25(state, unused, out_7786191746889583414);
}
void car_h_24(double *state, double *unused, double *out_362964223140378141) {
  h_24(state, unused, out_362964223140378141);
}
void car_H_24(double *state, double *unused, double *out_4228266148087260278) {
  H_24(state, unused, out_4228266148087260278);
}
void car_h_30(double *state, double *unused, double *out_4692145945841419565) {
  h_30(state, unused, out_4692145945841419565);
}
void car_H_30(double *state, double *unused, double *out_5267858788382334787) {
  H_30(state, unused, out_5267858788382334787);
}
void car_h_26(double *state, double *unused, double *out_3001698111105738605) {
  h_26(state, unused, out_3001698111105738605);
}
void car_H_26(double *state, double *unused, double *out_4481665777128782813) {
  H_26(state, unused, out_4481665777128782813);
}
void car_h_27(double *state, double *unused, double *out_910945479432789634) {
  h_27(state, unused, out_910945479432789634);
}
void car_H_27(double *state, double *unused, double *out_3044264717198391570) {
  H_27(state, unused, out_3044264717198391570);
}
void car_h_29(double *state, double *unused, double *out_309527321819426080) {
  h_29(state, unused, out_309527321819426080);
}
void car_H_29(double *state, double *unused, double *out_4757627444067942603) {
  H_29(state, unused, out_4757627444067942603);
}
void car_h_28(double *state, double *unused, double *out_6136852695268114581) {
  h_28(state, unused, out_6136852695268114581);
}
void car_H_28(double *state, double *unused, double *out_8606717612572078439) {
  H_28(state, unused, out_8606717612572078439);
}
void car_h_31(double *state, double *unused, double *out_7728177316482078361) {
  h_31(state, unused, out_7728177316482078361);
}
void car_H_31(double *state, double *unused, double *out_6292840905712560502) {
  H_31(state, unused, out_6292840905712560502);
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
