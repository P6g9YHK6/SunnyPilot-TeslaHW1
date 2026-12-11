#include "pose.h"

namespace {
#define DIM 18
#define EDIM 18
#define MEDIM 18
typedef void (*Hfun)(double *, double *, double *);
const static double MAHA_THRESH_4 = 7.814727903251177;
const static double MAHA_THRESH_10 = 7.814727903251177;
const static double MAHA_THRESH_13 = 7.814727903251177;
const static double MAHA_THRESH_14 = 7.814727903251177;

/******************************************************************************
 *                      Code generated with SymPy 1.14.0                      *
 *                                                                            *
 *              See http://www.sympy.org/ for more information.               *
 *                                                                            *
 *                         This file is part of 'ekf'                         *
 ******************************************************************************/
void err_fun(double *nom_x, double *delta_x, double *out_5977759810101415894) {
   out_5977759810101415894[0] = delta_x[0] + nom_x[0];
   out_5977759810101415894[1] = delta_x[1] + nom_x[1];
   out_5977759810101415894[2] = delta_x[2] + nom_x[2];
   out_5977759810101415894[3] = delta_x[3] + nom_x[3];
   out_5977759810101415894[4] = delta_x[4] + nom_x[4];
   out_5977759810101415894[5] = delta_x[5] + nom_x[5];
   out_5977759810101415894[6] = delta_x[6] + nom_x[6];
   out_5977759810101415894[7] = delta_x[7] + nom_x[7];
   out_5977759810101415894[8] = delta_x[8] + nom_x[8];
   out_5977759810101415894[9] = delta_x[9] + nom_x[9];
   out_5977759810101415894[10] = delta_x[10] + nom_x[10];
   out_5977759810101415894[11] = delta_x[11] + nom_x[11];
   out_5977759810101415894[12] = delta_x[12] + nom_x[12];
   out_5977759810101415894[13] = delta_x[13] + nom_x[13];
   out_5977759810101415894[14] = delta_x[14] + nom_x[14];
   out_5977759810101415894[15] = delta_x[15] + nom_x[15];
   out_5977759810101415894[16] = delta_x[16] + nom_x[16];
   out_5977759810101415894[17] = delta_x[17] + nom_x[17];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_5794517198647490842) {
   out_5794517198647490842[0] = -nom_x[0] + true_x[0];
   out_5794517198647490842[1] = -nom_x[1] + true_x[1];
   out_5794517198647490842[2] = -nom_x[2] + true_x[2];
   out_5794517198647490842[3] = -nom_x[3] + true_x[3];
   out_5794517198647490842[4] = -nom_x[4] + true_x[4];
   out_5794517198647490842[5] = -nom_x[5] + true_x[5];
   out_5794517198647490842[6] = -nom_x[6] + true_x[6];
   out_5794517198647490842[7] = -nom_x[7] + true_x[7];
   out_5794517198647490842[8] = -nom_x[8] + true_x[8];
   out_5794517198647490842[9] = -nom_x[9] + true_x[9];
   out_5794517198647490842[10] = -nom_x[10] + true_x[10];
   out_5794517198647490842[11] = -nom_x[11] + true_x[11];
   out_5794517198647490842[12] = -nom_x[12] + true_x[12];
   out_5794517198647490842[13] = -nom_x[13] + true_x[13];
   out_5794517198647490842[14] = -nom_x[14] + true_x[14];
   out_5794517198647490842[15] = -nom_x[15] + true_x[15];
   out_5794517198647490842[16] = -nom_x[16] + true_x[16];
   out_5794517198647490842[17] = -nom_x[17] + true_x[17];
}
void H_mod_fun(double *state, double *out_4019237549445813287) {
   out_4019237549445813287[0] = 1.0;
   out_4019237549445813287[1] = 0.0;
   out_4019237549445813287[2] = 0.0;
   out_4019237549445813287[3] = 0.0;
   out_4019237549445813287[4] = 0.0;
   out_4019237549445813287[5] = 0.0;
   out_4019237549445813287[6] = 0.0;
   out_4019237549445813287[7] = 0.0;
   out_4019237549445813287[8] = 0.0;
   out_4019237549445813287[9] = 0.0;
   out_4019237549445813287[10] = 0.0;
   out_4019237549445813287[11] = 0.0;
   out_4019237549445813287[12] = 0.0;
   out_4019237549445813287[13] = 0.0;
   out_4019237549445813287[14] = 0.0;
   out_4019237549445813287[15] = 0.0;
   out_4019237549445813287[16] = 0.0;
   out_4019237549445813287[17] = 0.0;
   out_4019237549445813287[18] = 0.0;
   out_4019237549445813287[19] = 1.0;
   out_4019237549445813287[20] = 0.0;
   out_4019237549445813287[21] = 0.0;
   out_4019237549445813287[22] = 0.0;
   out_4019237549445813287[23] = 0.0;
   out_4019237549445813287[24] = 0.0;
   out_4019237549445813287[25] = 0.0;
   out_4019237549445813287[26] = 0.0;
   out_4019237549445813287[27] = 0.0;
   out_4019237549445813287[28] = 0.0;
   out_4019237549445813287[29] = 0.0;
   out_4019237549445813287[30] = 0.0;
   out_4019237549445813287[31] = 0.0;
   out_4019237549445813287[32] = 0.0;
   out_4019237549445813287[33] = 0.0;
   out_4019237549445813287[34] = 0.0;
   out_4019237549445813287[35] = 0.0;
   out_4019237549445813287[36] = 0.0;
   out_4019237549445813287[37] = 0.0;
   out_4019237549445813287[38] = 1.0;
   out_4019237549445813287[39] = 0.0;
   out_4019237549445813287[40] = 0.0;
   out_4019237549445813287[41] = 0.0;
   out_4019237549445813287[42] = 0.0;
   out_4019237549445813287[43] = 0.0;
   out_4019237549445813287[44] = 0.0;
   out_4019237549445813287[45] = 0.0;
   out_4019237549445813287[46] = 0.0;
   out_4019237549445813287[47] = 0.0;
   out_4019237549445813287[48] = 0.0;
   out_4019237549445813287[49] = 0.0;
   out_4019237549445813287[50] = 0.0;
   out_4019237549445813287[51] = 0.0;
   out_4019237549445813287[52] = 0.0;
   out_4019237549445813287[53] = 0.0;
   out_4019237549445813287[54] = 0.0;
   out_4019237549445813287[55] = 0.0;
   out_4019237549445813287[56] = 0.0;
   out_4019237549445813287[57] = 1.0;
   out_4019237549445813287[58] = 0.0;
   out_4019237549445813287[59] = 0.0;
   out_4019237549445813287[60] = 0.0;
   out_4019237549445813287[61] = 0.0;
   out_4019237549445813287[62] = 0.0;
   out_4019237549445813287[63] = 0.0;
   out_4019237549445813287[64] = 0.0;
   out_4019237549445813287[65] = 0.0;
   out_4019237549445813287[66] = 0.0;
   out_4019237549445813287[67] = 0.0;
   out_4019237549445813287[68] = 0.0;
   out_4019237549445813287[69] = 0.0;
   out_4019237549445813287[70] = 0.0;
   out_4019237549445813287[71] = 0.0;
   out_4019237549445813287[72] = 0.0;
   out_4019237549445813287[73] = 0.0;
   out_4019237549445813287[74] = 0.0;
   out_4019237549445813287[75] = 0.0;
   out_4019237549445813287[76] = 1.0;
   out_4019237549445813287[77] = 0.0;
   out_4019237549445813287[78] = 0.0;
   out_4019237549445813287[79] = 0.0;
   out_4019237549445813287[80] = 0.0;
   out_4019237549445813287[81] = 0.0;
   out_4019237549445813287[82] = 0.0;
   out_4019237549445813287[83] = 0.0;
   out_4019237549445813287[84] = 0.0;
   out_4019237549445813287[85] = 0.0;
   out_4019237549445813287[86] = 0.0;
   out_4019237549445813287[87] = 0.0;
   out_4019237549445813287[88] = 0.0;
   out_4019237549445813287[89] = 0.0;
   out_4019237549445813287[90] = 0.0;
   out_4019237549445813287[91] = 0.0;
   out_4019237549445813287[92] = 0.0;
   out_4019237549445813287[93] = 0.0;
   out_4019237549445813287[94] = 0.0;
   out_4019237549445813287[95] = 1.0;
   out_4019237549445813287[96] = 0.0;
   out_4019237549445813287[97] = 0.0;
   out_4019237549445813287[98] = 0.0;
   out_4019237549445813287[99] = 0.0;
   out_4019237549445813287[100] = 0.0;
   out_4019237549445813287[101] = 0.0;
   out_4019237549445813287[102] = 0.0;
   out_4019237549445813287[103] = 0.0;
   out_4019237549445813287[104] = 0.0;
   out_4019237549445813287[105] = 0.0;
   out_4019237549445813287[106] = 0.0;
   out_4019237549445813287[107] = 0.0;
   out_4019237549445813287[108] = 0.0;
   out_4019237549445813287[109] = 0.0;
   out_4019237549445813287[110] = 0.0;
   out_4019237549445813287[111] = 0.0;
   out_4019237549445813287[112] = 0.0;
   out_4019237549445813287[113] = 0.0;
   out_4019237549445813287[114] = 1.0;
   out_4019237549445813287[115] = 0.0;
   out_4019237549445813287[116] = 0.0;
   out_4019237549445813287[117] = 0.0;
   out_4019237549445813287[118] = 0.0;
   out_4019237549445813287[119] = 0.0;
   out_4019237549445813287[120] = 0.0;
   out_4019237549445813287[121] = 0.0;
   out_4019237549445813287[122] = 0.0;
   out_4019237549445813287[123] = 0.0;
   out_4019237549445813287[124] = 0.0;
   out_4019237549445813287[125] = 0.0;
   out_4019237549445813287[126] = 0.0;
   out_4019237549445813287[127] = 0.0;
   out_4019237549445813287[128] = 0.0;
   out_4019237549445813287[129] = 0.0;
   out_4019237549445813287[130] = 0.0;
   out_4019237549445813287[131] = 0.0;
   out_4019237549445813287[132] = 0.0;
   out_4019237549445813287[133] = 1.0;
   out_4019237549445813287[134] = 0.0;
   out_4019237549445813287[135] = 0.0;
   out_4019237549445813287[136] = 0.0;
   out_4019237549445813287[137] = 0.0;
   out_4019237549445813287[138] = 0.0;
   out_4019237549445813287[139] = 0.0;
   out_4019237549445813287[140] = 0.0;
   out_4019237549445813287[141] = 0.0;
   out_4019237549445813287[142] = 0.0;
   out_4019237549445813287[143] = 0.0;
   out_4019237549445813287[144] = 0.0;
   out_4019237549445813287[145] = 0.0;
   out_4019237549445813287[146] = 0.0;
   out_4019237549445813287[147] = 0.0;
   out_4019237549445813287[148] = 0.0;
   out_4019237549445813287[149] = 0.0;
   out_4019237549445813287[150] = 0.0;
   out_4019237549445813287[151] = 0.0;
   out_4019237549445813287[152] = 1.0;
   out_4019237549445813287[153] = 0.0;
   out_4019237549445813287[154] = 0.0;
   out_4019237549445813287[155] = 0.0;
   out_4019237549445813287[156] = 0.0;
   out_4019237549445813287[157] = 0.0;
   out_4019237549445813287[158] = 0.0;
   out_4019237549445813287[159] = 0.0;
   out_4019237549445813287[160] = 0.0;
   out_4019237549445813287[161] = 0.0;
   out_4019237549445813287[162] = 0.0;
   out_4019237549445813287[163] = 0.0;
   out_4019237549445813287[164] = 0.0;
   out_4019237549445813287[165] = 0.0;
   out_4019237549445813287[166] = 0.0;
   out_4019237549445813287[167] = 0.0;
   out_4019237549445813287[168] = 0.0;
   out_4019237549445813287[169] = 0.0;
   out_4019237549445813287[170] = 0.0;
   out_4019237549445813287[171] = 1.0;
   out_4019237549445813287[172] = 0.0;
   out_4019237549445813287[173] = 0.0;
   out_4019237549445813287[174] = 0.0;
   out_4019237549445813287[175] = 0.0;
   out_4019237549445813287[176] = 0.0;
   out_4019237549445813287[177] = 0.0;
   out_4019237549445813287[178] = 0.0;
   out_4019237549445813287[179] = 0.0;
   out_4019237549445813287[180] = 0.0;
   out_4019237549445813287[181] = 0.0;
   out_4019237549445813287[182] = 0.0;
   out_4019237549445813287[183] = 0.0;
   out_4019237549445813287[184] = 0.0;
   out_4019237549445813287[185] = 0.0;
   out_4019237549445813287[186] = 0.0;
   out_4019237549445813287[187] = 0.0;
   out_4019237549445813287[188] = 0.0;
   out_4019237549445813287[189] = 0.0;
   out_4019237549445813287[190] = 1.0;
   out_4019237549445813287[191] = 0.0;
   out_4019237549445813287[192] = 0.0;
   out_4019237549445813287[193] = 0.0;
   out_4019237549445813287[194] = 0.0;
   out_4019237549445813287[195] = 0.0;
   out_4019237549445813287[196] = 0.0;
   out_4019237549445813287[197] = 0.0;
   out_4019237549445813287[198] = 0.0;
   out_4019237549445813287[199] = 0.0;
   out_4019237549445813287[200] = 0.0;
   out_4019237549445813287[201] = 0.0;
   out_4019237549445813287[202] = 0.0;
   out_4019237549445813287[203] = 0.0;
   out_4019237549445813287[204] = 0.0;
   out_4019237549445813287[205] = 0.0;
   out_4019237549445813287[206] = 0.0;
   out_4019237549445813287[207] = 0.0;
   out_4019237549445813287[208] = 0.0;
   out_4019237549445813287[209] = 1.0;
   out_4019237549445813287[210] = 0.0;
   out_4019237549445813287[211] = 0.0;
   out_4019237549445813287[212] = 0.0;
   out_4019237549445813287[213] = 0.0;
   out_4019237549445813287[214] = 0.0;
   out_4019237549445813287[215] = 0.0;
   out_4019237549445813287[216] = 0.0;
   out_4019237549445813287[217] = 0.0;
   out_4019237549445813287[218] = 0.0;
   out_4019237549445813287[219] = 0.0;
   out_4019237549445813287[220] = 0.0;
   out_4019237549445813287[221] = 0.0;
   out_4019237549445813287[222] = 0.0;
   out_4019237549445813287[223] = 0.0;
   out_4019237549445813287[224] = 0.0;
   out_4019237549445813287[225] = 0.0;
   out_4019237549445813287[226] = 0.0;
   out_4019237549445813287[227] = 0.0;
   out_4019237549445813287[228] = 1.0;
   out_4019237549445813287[229] = 0.0;
   out_4019237549445813287[230] = 0.0;
   out_4019237549445813287[231] = 0.0;
   out_4019237549445813287[232] = 0.0;
   out_4019237549445813287[233] = 0.0;
   out_4019237549445813287[234] = 0.0;
   out_4019237549445813287[235] = 0.0;
   out_4019237549445813287[236] = 0.0;
   out_4019237549445813287[237] = 0.0;
   out_4019237549445813287[238] = 0.0;
   out_4019237549445813287[239] = 0.0;
   out_4019237549445813287[240] = 0.0;
   out_4019237549445813287[241] = 0.0;
   out_4019237549445813287[242] = 0.0;
   out_4019237549445813287[243] = 0.0;
   out_4019237549445813287[244] = 0.0;
   out_4019237549445813287[245] = 0.0;
   out_4019237549445813287[246] = 0.0;
   out_4019237549445813287[247] = 1.0;
   out_4019237549445813287[248] = 0.0;
   out_4019237549445813287[249] = 0.0;
   out_4019237549445813287[250] = 0.0;
   out_4019237549445813287[251] = 0.0;
   out_4019237549445813287[252] = 0.0;
   out_4019237549445813287[253] = 0.0;
   out_4019237549445813287[254] = 0.0;
   out_4019237549445813287[255] = 0.0;
   out_4019237549445813287[256] = 0.0;
   out_4019237549445813287[257] = 0.0;
   out_4019237549445813287[258] = 0.0;
   out_4019237549445813287[259] = 0.0;
   out_4019237549445813287[260] = 0.0;
   out_4019237549445813287[261] = 0.0;
   out_4019237549445813287[262] = 0.0;
   out_4019237549445813287[263] = 0.0;
   out_4019237549445813287[264] = 0.0;
   out_4019237549445813287[265] = 0.0;
   out_4019237549445813287[266] = 1.0;
   out_4019237549445813287[267] = 0.0;
   out_4019237549445813287[268] = 0.0;
   out_4019237549445813287[269] = 0.0;
   out_4019237549445813287[270] = 0.0;
   out_4019237549445813287[271] = 0.0;
   out_4019237549445813287[272] = 0.0;
   out_4019237549445813287[273] = 0.0;
   out_4019237549445813287[274] = 0.0;
   out_4019237549445813287[275] = 0.0;
   out_4019237549445813287[276] = 0.0;
   out_4019237549445813287[277] = 0.0;
   out_4019237549445813287[278] = 0.0;
   out_4019237549445813287[279] = 0.0;
   out_4019237549445813287[280] = 0.0;
   out_4019237549445813287[281] = 0.0;
   out_4019237549445813287[282] = 0.0;
   out_4019237549445813287[283] = 0.0;
   out_4019237549445813287[284] = 0.0;
   out_4019237549445813287[285] = 1.0;
   out_4019237549445813287[286] = 0.0;
   out_4019237549445813287[287] = 0.0;
   out_4019237549445813287[288] = 0.0;
   out_4019237549445813287[289] = 0.0;
   out_4019237549445813287[290] = 0.0;
   out_4019237549445813287[291] = 0.0;
   out_4019237549445813287[292] = 0.0;
   out_4019237549445813287[293] = 0.0;
   out_4019237549445813287[294] = 0.0;
   out_4019237549445813287[295] = 0.0;
   out_4019237549445813287[296] = 0.0;
   out_4019237549445813287[297] = 0.0;
   out_4019237549445813287[298] = 0.0;
   out_4019237549445813287[299] = 0.0;
   out_4019237549445813287[300] = 0.0;
   out_4019237549445813287[301] = 0.0;
   out_4019237549445813287[302] = 0.0;
   out_4019237549445813287[303] = 0.0;
   out_4019237549445813287[304] = 1.0;
   out_4019237549445813287[305] = 0.0;
   out_4019237549445813287[306] = 0.0;
   out_4019237549445813287[307] = 0.0;
   out_4019237549445813287[308] = 0.0;
   out_4019237549445813287[309] = 0.0;
   out_4019237549445813287[310] = 0.0;
   out_4019237549445813287[311] = 0.0;
   out_4019237549445813287[312] = 0.0;
   out_4019237549445813287[313] = 0.0;
   out_4019237549445813287[314] = 0.0;
   out_4019237549445813287[315] = 0.0;
   out_4019237549445813287[316] = 0.0;
   out_4019237549445813287[317] = 0.0;
   out_4019237549445813287[318] = 0.0;
   out_4019237549445813287[319] = 0.0;
   out_4019237549445813287[320] = 0.0;
   out_4019237549445813287[321] = 0.0;
   out_4019237549445813287[322] = 0.0;
   out_4019237549445813287[323] = 1.0;
}
void f_fun(double *state, double dt, double *out_3305912067703007842) {
   out_3305912067703007842[0] = atan2((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), -(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]));
   out_3305912067703007842[1] = asin(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]));
   out_3305912067703007842[2] = atan2(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), -(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]));
   out_3305912067703007842[3] = dt*state[12] + state[3];
   out_3305912067703007842[4] = dt*state[13] + state[4];
   out_3305912067703007842[5] = dt*state[14] + state[5];
   out_3305912067703007842[6] = state[6];
   out_3305912067703007842[7] = state[7];
   out_3305912067703007842[8] = state[8];
   out_3305912067703007842[9] = state[9];
   out_3305912067703007842[10] = state[10];
   out_3305912067703007842[11] = state[11];
   out_3305912067703007842[12] = state[12];
   out_3305912067703007842[13] = state[13];
   out_3305912067703007842[14] = state[14];
   out_3305912067703007842[15] = state[15];
   out_3305912067703007842[16] = state[16];
   out_3305912067703007842[17] = state[17];
}
void F_fun(double *state, double dt, double *out_7204464064857135915) {
   out_7204464064857135915[0] = ((-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*cos(state[0])*cos(state[1]) - sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*cos(state[0])*cos(state[1]) - sin(dt*state[6])*sin(state[0])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7204464064857135915[1] = ((-sin(dt*state[6])*sin(dt*state[8]) - sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*cos(state[1]) - (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*sin(state[1]) - sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(state[0]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*sin(state[1]) + (-sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) + sin(dt*state[8])*cos(dt*state[6]))*cos(state[1]) - sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(state[0]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7204464064857135915[2] = 0;
   out_7204464064857135915[3] = 0;
   out_7204464064857135915[4] = 0;
   out_7204464064857135915[5] = 0;
   out_7204464064857135915[6] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(dt*cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) - dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7204464064857135915[7] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*sin(dt*state[7])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[6])*sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) - dt*sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[7])*cos(dt*state[6])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[8])*sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]) - dt*sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7204464064857135915[8] = ((dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((dt*sin(dt*state[6])*sin(dt*state[8]) + dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7204464064857135915[9] = 0;
   out_7204464064857135915[10] = 0;
   out_7204464064857135915[11] = 0;
   out_7204464064857135915[12] = 0;
   out_7204464064857135915[13] = 0;
   out_7204464064857135915[14] = 0;
   out_7204464064857135915[15] = 0;
   out_7204464064857135915[16] = 0;
   out_7204464064857135915[17] = 0;
   out_7204464064857135915[18] = (-sin(dt*state[7])*sin(state[0])*cos(state[1]) - sin(dt*state[8])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7204464064857135915[19] = (-sin(dt*state[7])*sin(state[1])*cos(state[0]) + sin(dt*state[8])*sin(state[0])*sin(state[1])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7204464064857135915[20] = 0;
   out_7204464064857135915[21] = 0;
   out_7204464064857135915[22] = 0;
   out_7204464064857135915[23] = 0;
   out_7204464064857135915[24] = 0;
   out_7204464064857135915[25] = (dt*sin(dt*state[7])*sin(dt*state[8])*sin(state[0])*cos(state[1]) - dt*sin(dt*state[7])*sin(state[1])*cos(dt*state[8]) + dt*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7204464064857135915[26] = (-dt*sin(dt*state[8])*sin(state[1])*cos(dt*state[7]) - dt*sin(state[0])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7204464064857135915[27] = 0;
   out_7204464064857135915[28] = 0;
   out_7204464064857135915[29] = 0;
   out_7204464064857135915[30] = 0;
   out_7204464064857135915[31] = 0;
   out_7204464064857135915[32] = 0;
   out_7204464064857135915[33] = 0;
   out_7204464064857135915[34] = 0;
   out_7204464064857135915[35] = 0;
   out_7204464064857135915[36] = ((sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7204464064857135915[37] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-sin(dt*state[7])*sin(state[2])*cos(state[0])*cos(state[1]) + sin(dt*state[8])*sin(state[0])*sin(state[2])*cos(dt*state[7])*cos(state[1]) - sin(state[1])*sin(state[2])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(-sin(dt*state[7])*cos(state[0])*cos(state[1])*cos(state[2]) + sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1])*cos(state[2]) - sin(state[1])*cos(dt*state[7])*cos(dt*state[8])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7204464064857135915[38] = ((-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (-sin(state[0])*sin(state[1])*sin(state[2]) - cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7204464064857135915[39] = 0;
   out_7204464064857135915[40] = 0;
   out_7204464064857135915[41] = 0;
   out_7204464064857135915[42] = 0;
   out_7204464064857135915[43] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(dt*(sin(state[0])*cos(state[2]) - sin(state[1])*sin(state[2])*cos(state[0]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*sin(state[2])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(dt*(-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7204464064857135915[44] = (dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*sin(state[2])*cos(dt*state[7])*cos(state[1]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + (dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[7])*cos(state[1])*cos(state[2]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7204464064857135915[45] = 0;
   out_7204464064857135915[46] = 0;
   out_7204464064857135915[47] = 0;
   out_7204464064857135915[48] = 0;
   out_7204464064857135915[49] = 0;
   out_7204464064857135915[50] = 0;
   out_7204464064857135915[51] = 0;
   out_7204464064857135915[52] = 0;
   out_7204464064857135915[53] = 0;
   out_7204464064857135915[54] = 0;
   out_7204464064857135915[55] = 0;
   out_7204464064857135915[56] = 0;
   out_7204464064857135915[57] = 1;
   out_7204464064857135915[58] = 0;
   out_7204464064857135915[59] = 0;
   out_7204464064857135915[60] = 0;
   out_7204464064857135915[61] = 0;
   out_7204464064857135915[62] = 0;
   out_7204464064857135915[63] = 0;
   out_7204464064857135915[64] = 0;
   out_7204464064857135915[65] = 0;
   out_7204464064857135915[66] = dt;
   out_7204464064857135915[67] = 0;
   out_7204464064857135915[68] = 0;
   out_7204464064857135915[69] = 0;
   out_7204464064857135915[70] = 0;
   out_7204464064857135915[71] = 0;
   out_7204464064857135915[72] = 0;
   out_7204464064857135915[73] = 0;
   out_7204464064857135915[74] = 0;
   out_7204464064857135915[75] = 0;
   out_7204464064857135915[76] = 1;
   out_7204464064857135915[77] = 0;
   out_7204464064857135915[78] = 0;
   out_7204464064857135915[79] = 0;
   out_7204464064857135915[80] = 0;
   out_7204464064857135915[81] = 0;
   out_7204464064857135915[82] = 0;
   out_7204464064857135915[83] = 0;
   out_7204464064857135915[84] = 0;
   out_7204464064857135915[85] = dt;
   out_7204464064857135915[86] = 0;
   out_7204464064857135915[87] = 0;
   out_7204464064857135915[88] = 0;
   out_7204464064857135915[89] = 0;
   out_7204464064857135915[90] = 0;
   out_7204464064857135915[91] = 0;
   out_7204464064857135915[92] = 0;
   out_7204464064857135915[93] = 0;
   out_7204464064857135915[94] = 0;
   out_7204464064857135915[95] = 1;
   out_7204464064857135915[96] = 0;
   out_7204464064857135915[97] = 0;
   out_7204464064857135915[98] = 0;
   out_7204464064857135915[99] = 0;
   out_7204464064857135915[100] = 0;
   out_7204464064857135915[101] = 0;
   out_7204464064857135915[102] = 0;
   out_7204464064857135915[103] = 0;
   out_7204464064857135915[104] = dt;
   out_7204464064857135915[105] = 0;
   out_7204464064857135915[106] = 0;
   out_7204464064857135915[107] = 0;
   out_7204464064857135915[108] = 0;
   out_7204464064857135915[109] = 0;
   out_7204464064857135915[110] = 0;
   out_7204464064857135915[111] = 0;
   out_7204464064857135915[112] = 0;
   out_7204464064857135915[113] = 0;
   out_7204464064857135915[114] = 1;
   out_7204464064857135915[115] = 0;
   out_7204464064857135915[116] = 0;
   out_7204464064857135915[117] = 0;
   out_7204464064857135915[118] = 0;
   out_7204464064857135915[119] = 0;
   out_7204464064857135915[120] = 0;
   out_7204464064857135915[121] = 0;
   out_7204464064857135915[122] = 0;
   out_7204464064857135915[123] = 0;
   out_7204464064857135915[124] = 0;
   out_7204464064857135915[125] = 0;
   out_7204464064857135915[126] = 0;
   out_7204464064857135915[127] = 0;
   out_7204464064857135915[128] = 0;
   out_7204464064857135915[129] = 0;
   out_7204464064857135915[130] = 0;
   out_7204464064857135915[131] = 0;
   out_7204464064857135915[132] = 0;
   out_7204464064857135915[133] = 1;
   out_7204464064857135915[134] = 0;
   out_7204464064857135915[135] = 0;
   out_7204464064857135915[136] = 0;
   out_7204464064857135915[137] = 0;
   out_7204464064857135915[138] = 0;
   out_7204464064857135915[139] = 0;
   out_7204464064857135915[140] = 0;
   out_7204464064857135915[141] = 0;
   out_7204464064857135915[142] = 0;
   out_7204464064857135915[143] = 0;
   out_7204464064857135915[144] = 0;
   out_7204464064857135915[145] = 0;
   out_7204464064857135915[146] = 0;
   out_7204464064857135915[147] = 0;
   out_7204464064857135915[148] = 0;
   out_7204464064857135915[149] = 0;
   out_7204464064857135915[150] = 0;
   out_7204464064857135915[151] = 0;
   out_7204464064857135915[152] = 1;
   out_7204464064857135915[153] = 0;
   out_7204464064857135915[154] = 0;
   out_7204464064857135915[155] = 0;
   out_7204464064857135915[156] = 0;
   out_7204464064857135915[157] = 0;
   out_7204464064857135915[158] = 0;
   out_7204464064857135915[159] = 0;
   out_7204464064857135915[160] = 0;
   out_7204464064857135915[161] = 0;
   out_7204464064857135915[162] = 0;
   out_7204464064857135915[163] = 0;
   out_7204464064857135915[164] = 0;
   out_7204464064857135915[165] = 0;
   out_7204464064857135915[166] = 0;
   out_7204464064857135915[167] = 0;
   out_7204464064857135915[168] = 0;
   out_7204464064857135915[169] = 0;
   out_7204464064857135915[170] = 0;
   out_7204464064857135915[171] = 1;
   out_7204464064857135915[172] = 0;
   out_7204464064857135915[173] = 0;
   out_7204464064857135915[174] = 0;
   out_7204464064857135915[175] = 0;
   out_7204464064857135915[176] = 0;
   out_7204464064857135915[177] = 0;
   out_7204464064857135915[178] = 0;
   out_7204464064857135915[179] = 0;
   out_7204464064857135915[180] = 0;
   out_7204464064857135915[181] = 0;
   out_7204464064857135915[182] = 0;
   out_7204464064857135915[183] = 0;
   out_7204464064857135915[184] = 0;
   out_7204464064857135915[185] = 0;
   out_7204464064857135915[186] = 0;
   out_7204464064857135915[187] = 0;
   out_7204464064857135915[188] = 0;
   out_7204464064857135915[189] = 0;
   out_7204464064857135915[190] = 1;
   out_7204464064857135915[191] = 0;
   out_7204464064857135915[192] = 0;
   out_7204464064857135915[193] = 0;
   out_7204464064857135915[194] = 0;
   out_7204464064857135915[195] = 0;
   out_7204464064857135915[196] = 0;
   out_7204464064857135915[197] = 0;
   out_7204464064857135915[198] = 0;
   out_7204464064857135915[199] = 0;
   out_7204464064857135915[200] = 0;
   out_7204464064857135915[201] = 0;
   out_7204464064857135915[202] = 0;
   out_7204464064857135915[203] = 0;
   out_7204464064857135915[204] = 0;
   out_7204464064857135915[205] = 0;
   out_7204464064857135915[206] = 0;
   out_7204464064857135915[207] = 0;
   out_7204464064857135915[208] = 0;
   out_7204464064857135915[209] = 1;
   out_7204464064857135915[210] = 0;
   out_7204464064857135915[211] = 0;
   out_7204464064857135915[212] = 0;
   out_7204464064857135915[213] = 0;
   out_7204464064857135915[214] = 0;
   out_7204464064857135915[215] = 0;
   out_7204464064857135915[216] = 0;
   out_7204464064857135915[217] = 0;
   out_7204464064857135915[218] = 0;
   out_7204464064857135915[219] = 0;
   out_7204464064857135915[220] = 0;
   out_7204464064857135915[221] = 0;
   out_7204464064857135915[222] = 0;
   out_7204464064857135915[223] = 0;
   out_7204464064857135915[224] = 0;
   out_7204464064857135915[225] = 0;
   out_7204464064857135915[226] = 0;
   out_7204464064857135915[227] = 0;
   out_7204464064857135915[228] = 1;
   out_7204464064857135915[229] = 0;
   out_7204464064857135915[230] = 0;
   out_7204464064857135915[231] = 0;
   out_7204464064857135915[232] = 0;
   out_7204464064857135915[233] = 0;
   out_7204464064857135915[234] = 0;
   out_7204464064857135915[235] = 0;
   out_7204464064857135915[236] = 0;
   out_7204464064857135915[237] = 0;
   out_7204464064857135915[238] = 0;
   out_7204464064857135915[239] = 0;
   out_7204464064857135915[240] = 0;
   out_7204464064857135915[241] = 0;
   out_7204464064857135915[242] = 0;
   out_7204464064857135915[243] = 0;
   out_7204464064857135915[244] = 0;
   out_7204464064857135915[245] = 0;
   out_7204464064857135915[246] = 0;
   out_7204464064857135915[247] = 1;
   out_7204464064857135915[248] = 0;
   out_7204464064857135915[249] = 0;
   out_7204464064857135915[250] = 0;
   out_7204464064857135915[251] = 0;
   out_7204464064857135915[252] = 0;
   out_7204464064857135915[253] = 0;
   out_7204464064857135915[254] = 0;
   out_7204464064857135915[255] = 0;
   out_7204464064857135915[256] = 0;
   out_7204464064857135915[257] = 0;
   out_7204464064857135915[258] = 0;
   out_7204464064857135915[259] = 0;
   out_7204464064857135915[260] = 0;
   out_7204464064857135915[261] = 0;
   out_7204464064857135915[262] = 0;
   out_7204464064857135915[263] = 0;
   out_7204464064857135915[264] = 0;
   out_7204464064857135915[265] = 0;
   out_7204464064857135915[266] = 1;
   out_7204464064857135915[267] = 0;
   out_7204464064857135915[268] = 0;
   out_7204464064857135915[269] = 0;
   out_7204464064857135915[270] = 0;
   out_7204464064857135915[271] = 0;
   out_7204464064857135915[272] = 0;
   out_7204464064857135915[273] = 0;
   out_7204464064857135915[274] = 0;
   out_7204464064857135915[275] = 0;
   out_7204464064857135915[276] = 0;
   out_7204464064857135915[277] = 0;
   out_7204464064857135915[278] = 0;
   out_7204464064857135915[279] = 0;
   out_7204464064857135915[280] = 0;
   out_7204464064857135915[281] = 0;
   out_7204464064857135915[282] = 0;
   out_7204464064857135915[283] = 0;
   out_7204464064857135915[284] = 0;
   out_7204464064857135915[285] = 1;
   out_7204464064857135915[286] = 0;
   out_7204464064857135915[287] = 0;
   out_7204464064857135915[288] = 0;
   out_7204464064857135915[289] = 0;
   out_7204464064857135915[290] = 0;
   out_7204464064857135915[291] = 0;
   out_7204464064857135915[292] = 0;
   out_7204464064857135915[293] = 0;
   out_7204464064857135915[294] = 0;
   out_7204464064857135915[295] = 0;
   out_7204464064857135915[296] = 0;
   out_7204464064857135915[297] = 0;
   out_7204464064857135915[298] = 0;
   out_7204464064857135915[299] = 0;
   out_7204464064857135915[300] = 0;
   out_7204464064857135915[301] = 0;
   out_7204464064857135915[302] = 0;
   out_7204464064857135915[303] = 0;
   out_7204464064857135915[304] = 1;
   out_7204464064857135915[305] = 0;
   out_7204464064857135915[306] = 0;
   out_7204464064857135915[307] = 0;
   out_7204464064857135915[308] = 0;
   out_7204464064857135915[309] = 0;
   out_7204464064857135915[310] = 0;
   out_7204464064857135915[311] = 0;
   out_7204464064857135915[312] = 0;
   out_7204464064857135915[313] = 0;
   out_7204464064857135915[314] = 0;
   out_7204464064857135915[315] = 0;
   out_7204464064857135915[316] = 0;
   out_7204464064857135915[317] = 0;
   out_7204464064857135915[318] = 0;
   out_7204464064857135915[319] = 0;
   out_7204464064857135915[320] = 0;
   out_7204464064857135915[321] = 0;
   out_7204464064857135915[322] = 0;
   out_7204464064857135915[323] = 1;
}
void h_4(double *state, double *unused, double *out_7636701769024127541) {
   out_7636701769024127541[0] = state[6] + state[9];
   out_7636701769024127541[1] = state[7] + state[10];
   out_7636701769024127541[2] = state[8] + state[11];
}
void H_4(double *state, double *unused, double *out_247430339601905715) {
   out_247430339601905715[0] = 0;
   out_247430339601905715[1] = 0;
   out_247430339601905715[2] = 0;
   out_247430339601905715[3] = 0;
   out_247430339601905715[4] = 0;
   out_247430339601905715[5] = 0;
   out_247430339601905715[6] = 1;
   out_247430339601905715[7] = 0;
   out_247430339601905715[8] = 0;
   out_247430339601905715[9] = 1;
   out_247430339601905715[10] = 0;
   out_247430339601905715[11] = 0;
   out_247430339601905715[12] = 0;
   out_247430339601905715[13] = 0;
   out_247430339601905715[14] = 0;
   out_247430339601905715[15] = 0;
   out_247430339601905715[16] = 0;
   out_247430339601905715[17] = 0;
   out_247430339601905715[18] = 0;
   out_247430339601905715[19] = 0;
   out_247430339601905715[20] = 0;
   out_247430339601905715[21] = 0;
   out_247430339601905715[22] = 0;
   out_247430339601905715[23] = 0;
   out_247430339601905715[24] = 0;
   out_247430339601905715[25] = 1;
   out_247430339601905715[26] = 0;
   out_247430339601905715[27] = 0;
   out_247430339601905715[28] = 1;
   out_247430339601905715[29] = 0;
   out_247430339601905715[30] = 0;
   out_247430339601905715[31] = 0;
   out_247430339601905715[32] = 0;
   out_247430339601905715[33] = 0;
   out_247430339601905715[34] = 0;
   out_247430339601905715[35] = 0;
   out_247430339601905715[36] = 0;
   out_247430339601905715[37] = 0;
   out_247430339601905715[38] = 0;
   out_247430339601905715[39] = 0;
   out_247430339601905715[40] = 0;
   out_247430339601905715[41] = 0;
   out_247430339601905715[42] = 0;
   out_247430339601905715[43] = 0;
   out_247430339601905715[44] = 1;
   out_247430339601905715[45] = 0;
   out_247430339601905715[46] = 0;
   out_247430339601905715[47] = 1;
   out_247430339601905715[48] = 0;
   out_247430339601905715[49] = 0;
   out_247430339601905715[50] = 0;
   out_247430339601905715[51] = 0;
   out_247430339601905715[52] = 0;
   out_247430339601905715[53] = 0;
}
void h_10(double *state, double *unused, double *out_7729050413033179489) {
   out_7729050413033179489[0] = 9.8100000000000005*sin(state[1]) - state[4]*state[8] + state[5]*state[7] + state[12] + state[15];
   out_7729050413033179489[1] = -9.8100000000000005*sin(state[0])*cos(state[1]) + state[3]*state[8] - state[5]*state[6] + state[13] + state[16];
   out_7729050413033179489[2] = -9.8100000000000005*cos(state[0])*cos(state[1]) - state[3]*state[7] + state[4]*state[6] + state[14] + state[17];
}
void H_10(double *state, double *unused, double *out_1419101946896687771) {
   out_1419101946896687771[0] = 0;
   out_1419101946896687771[1] = 9.8100000000000005*cos(state[1]);
   out_1419101946896687771[2] = 0;
   out_1419101946896687771[3] = 0;
   out_1419101946896687771[4] = -state[8];
   out_1419101946896687771[5] = state[7];
   out_1419101946896687771[6] = 0;
   out_1419101946896687771[7] = state[5];
   out_1419101946896687771[8] = -state[4];
   out_1419101946896687771[9] = 0;
   out_1419101946896687771[10] = 0;
   out_1419101946896687771[11] = 0;
   out_1419101946896687771[12] = 1;
   out_1419101946896687771[13] = 0;
   out_1419101946896687771[14] = 0;
   out_1419101946896687771[15] = 1;
   out_1419101946896687771[16] = 0;
   out_1419101946896687771[17] = 0;
   out_1419101946896687771[18] = -9.8100000000000005*cos(state[0])*cos(state[1]);
   out_1419101946896687771[19] = 9.8100000000000005*sin(state[0])*sin(state[1]);
   out_1419101946896687771[20] = 0;
   out_1419101946896687771[21] = state[8];
   out_1419101946896687771[22] = 0;
   out_1419101946896687771[23] = -state[6];
   out_1419101946896687771[24] = -state[5];
   out_1419101946896687771[25] = 0;
   out_1419101946896687771[26] = state[3];
   out_1419101946896687771[27] = 0;
   out_1419101946896687771[28] = 0;
   out_1419101946896687771[29] = 0;
   out_1419101946896687771[30] = 0;
   out_1419101946896687771[31] = 1;
   out_1419101946896687771[32] = 0;
   out_1419101946896687771[33] = 0;
   out_1419101946896687771[34] = 1;
   out_1419101946896687771[35] = 0;
   out_1419101946896687771[36] = 9.8100000000000005*sin(state[0])*cos(state[1]);
   out_1419101946896687771[37] = 9.8100000000000005*sin(state[1])*cos(state[0]);
   out_1419101946896687771[38] = 0;
   out_1419101946896687771[39] = -state[7];
   out_1419101946896687771[40] = state[6];
   out_1419101946896687771[41] = 0;
   out_1419101946896687771[42] = state[4];
   out_1419101946896687771[43] = -state[3];
   out_1419101946896687771[44] = 0;
   out_1419101946896687771[45] = 0;
   out_1419101946896687771[46] = 0;
   out_1419101946896687771[47] = 0;
   out_1419101946896687771[48] = 0;
   out_1419101946896687771[49] = 0;
   out_1419101946896687771[50] = 1;
   out_1419101946896687771[51] = 0;
   out_1419101946896687771[52] = 0;
   out_1419101946896687771[53] = 1;
}
void h_13(double *state, double *unused, double *out_4288692828926421262) {
   out_4288692828926421262[0] = state[3];
   out_4288692828926421262[1] = state[4];
   out_4288692828926421262[2] = state[5];
}
void H_13(double *state, double *unused, double *out_2964843485730427086) {
   out_2964843485730427086[0] = 0;
   out_2964843485730427086[1] = 0;
   out_2964843485730427086[2] = 0;
   out_2964843485730427086[3] = 1;
   out_2964843485730427086[4] = 0;
   out_2964843485730427086[5] = 0;
   out_2964843485730427086[6] = 0;
   out_2964843485730427086[7] = 0;
   out_2964843485730427086[8] = 0;
   out_2964843485730427086[9] = 0;
   out_2964843485730427086[10] = 0;
   out_2964843485730427086[11] = 0;
   out_2964843485730427086[12] = 0;
   out_2964843485730427086[13] = 0;
   out_2964843485730427086[14] = 0;
   out_2964843485730427086[15] = 0;
   out_2964843485730427086[16] = 0;
   out_2964843485730427086[17] = 0;
   out_2964843485730427086[18] = 0;
   out_2964843485730427086[19] = 0;
   out_2964843485730427086[20] = 0;
   out_2964843485730427086[21] = 0;
   out_2964843485730427086[22] = 1;
   out_2964843485730427086[23] = 0;
   out_2964843485730427086[24] = 0;
   out_2964843485730427086[25] = 0;
   out_2964843485730427086[26] = 0;
   out_2964843485730427086[27] = 0;
   out_2964843485730427086[28] = 0;
   out_2964843485730427086[29] = 0;
   out_2964843485730427086[30] = 0;
   out_2964843485730427086[31] = 0;
   out_2964843485730427086[32] = 0;
   out_2964843485730427086[33] = 0;
   out_2964843485730427086[34] = 0;
   out_2964843485730427086[35] = 0;
   out_2964843485730427086[36] = 0;
   out_2964843485730427086[37] = 0;
   out_2964843485730427086[38] = 0;
   out_2964843485730427086[39] = 0;
   out_2964843485730427086[40] = 0;
   out_2964843485730427086[41] = 1;
   out_2964843485730427086[42] = 0;
   out_2964843485730427086[43] = 0;
   out_2964843485730427086[44] = 0;
   out_2964843485730427086[45] = 0;
   out_2964843485730427086[46] = 0;
   out_2964843485730427086[47] = 0;
   out_2964843485730427086[48] = 0;
   out_2964843485730427086[49] = 0;
   out_2964843485730427086[50] = 0;
   out_2964843485730427086[51] = 0;
   out_2964843485730427086[52] = 0;
   out_2964843485730427086[53] = 0;
}
void h_14(double *state, double *unused, double *out_8392267324716627306) {
   out_8392267324716627306[0] = state[6];
   out_8392267324716627306[1] = state[7];
   out_8392267324716627306[2] = state[8];
}
void H_14(double *state, double *unused, double *out_3330218771897278011) {
   out_3330218771897278011[0] = 0;
   out_3330218771897278011[1] = 0;
   out_3330218771897278011[2] = 0;
   out_3330218771897278011[3] = 0;
   out_3330218771897278011[4] = 0;
   out_3330218771897278011[5] = 0;
   out_3330218771897278011[6] = 1;
   out_3330218771897278011[7] = 0;
   out_3330218771897278011[8] = 0;
   out_3330218771897278011[9] = 0;
   out_3330218771897278011[10] = 0;
   out_3330218771897278011[11] = 0;
   out_3330218771897278011[12] = 0;
   out_3330218771897278011[13] = 0;
   out_3330218771897278011[14] = 0;
   out_3330218771897278011[15] = 0;
   out_3330218771897278011[16] = 0;
   out_3330218771897278011[17] = 0;
   out_3330218771897278011[18] = 0;
   out_3330218771897278011[19] = 0;
   out_3330218771897278011[20] = 0;
   out_3330218771897278011[21] = 0;
   out_3330218771897278011[22] = 0;
   out_3330218771897278011[23] = 0;
   out_3330218771897278011[24] = 0;
   out_3330218771897278011[25] = 1;
   out_3330218771897278011[26] = 0;
   out_3330218771897278011[27] = 0;
   out_3330218771897278011[28] = 0;
   out_3330218771897278011[29] = 0;
   out_3330218771897278011[30] = 0;
   out_3330218771897278011[31] = 0;
   out_3330218771897278011[32] = 0;
   out_3330218771897278011[33] = 0;
   out_3330218771897278011[34] = 0;
   out_3330218771897278011[35] = 0;
   out_3330218771897278011[36] = 0;
   out_3330218771897278011[37] = 0;
   out_3330218771897278011[38] = 0;
   out_3330218771897278011[39] = 0;
   out_3330218771897278011[40] = 0;
   out_3330218771897278011[41] = 0;
   out_3330218771897278011[42] = 0;
   out_3330218771897278011[43] = 0;
   out_3330218771897278011[44] = 1;
   out_3330218771897278011[45] = 0;
   out_3330218771897278011[46] = 0;
   out_3330218771897278011[47] = 0;
   out_3330218771897278011[48] = 0;
   out_3330218771897278011[49] = 0;
   out_3330218771897278011[50] = 0;
   out_3330218771897278011[51] = 0;
   out_3330218771897278011[52] = 0;
   out_3330218771897278011[53] = 0;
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

void pose_update_4(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_4, H_4, NULL, in_z, in_R, in_ea, MAHA_THRESH_4);
}
void pose_update_10(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_10, H_10, NULL, in_z, in_R, in_ea, MAHA_THRESH_10);
}
void pose_update_13(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_13, H_13, NULL, in_z, in_R, in_ea, MAHA_THRESH_13);
}
void pose_update_14(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_14, H_14, NULL, in_z, in_R, in_ea, MAHA_THRESH_14);
}
void pose_err_fun(double *nom_x, double *delta_x, double *out_5977759810101415894) {
  err_fun(nom_x, delta_x, out_5977759810101415894);
}
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_5794517198647490842) {
  inv_err_fun(nom_x, true_x, out_5794517198647490842);
}
void pose_H_mod_fun(double *state, double *out_4019237549445813287) {
  H_mod_fun(state, out_4019237549445813287);
}
void pose_f_fun(double *state, double dt, double *out_3305912067703007842) {
  f_fun(state,  dt, out_3305912067703007842);
}
void pose_F_fun(double *state, double dt, double *out_7204464064857135915) {
  F_fun(state,  dt, out_7204464064857135915);
}
void pose_h_4(double *state, double *unused, double *out_7636701769024127541) {
  h_4(state, unused, out_7636701769024127541);
}
void pose_H_4(double *state, double *unused, double *out_247430339601905715) {
  H_4(state, unused, out_247430339601905715);
}
void pose_h_10(double *state, double *unused, double *out_7729050413033179489) {
  h_10(state, unused, out_7729050413033179489);
}
void pose_H_10(double *state, double *unused, double *out_1419101946896687771) {
  H_10(state, unused, out_1419101946896687771);
}
void pose_h_13(double *state, double *unused, double *out_4288692828926421262) {
  h_13(state, unused, out_4288692828926421262);
}
void pose_H_13(double *state, double *unused, double *out_2964843485730427086) {
  H_13(state, unused, out_2964843485730427086);
}
void pose_h_14(double *state, double *unused, double *out_8392267324716627306) {
  h_14(state, unused, out_8392267324716627306);
}
void pose_H_14(double *state, double *unused, double *out_3330218771897278011) {
  H_14(state, unused, out_3330218771897278011);
}
void pose_predict(double *in_x, double *in_P, double *in_Q, double dt) {
  predict(in_x, in_P, in_Q, dt);
}
}

const EKF pose = {
  .name = "pose",
  .kinds = { 4, 10, 13, 14 },
  .feature_kinds = {  },
  .f_fun = pose_f_fun,
  .F_fun = pose_F_fun,
  .err_fun = pose_err_fun,
  .inv_err_fun = pose_inv_err_fun,
  .H_mod_fun = pose_H_mod_fun,
  .predict = pose_predict,
  .hs = {
    { 4, pose_h_4 },
    { 10, pose_h_10 },
    { 13, pose_h_13 },
    { 14, pose_h_14 },
  },
  .Hs = {
    { 4, pose_H_4 },
    { 10, pose_H_10 },
    { 13, pose_H_13 },
    { 14, pose_H_14 },
  },
  .updates = {
    { 4, pose_update_4 },
    { 10, pose_update_10 },
    { 13, pose_update_13 },
    { 14, pose_update_14 },
  },
  .Hes = {
  },
  .sets = {
  },
  .extra_routines = {
  },
};

ekf_lib_init(pose)
