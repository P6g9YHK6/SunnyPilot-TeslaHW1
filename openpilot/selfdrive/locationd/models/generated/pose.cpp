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
void err_fun(double *nom_x, double *delta_x, double *out_1960114956415971078) {
   out_1960114956415971078[0] = delta_x[0] + nom_x[0];
   out_1960114956415971078[1] = delta_x[1] + nom_x[1];
   out_1960114956415971078[2] = delta_x[2] + nom_x[2];
   out_1960114956415971078[3] = delta_x[3] + nom_x[3];
   out_1960114956415971078[4] = delta_x[4] + nom_x[4];
   out_1960114956415971078[5] = delta_x[5] + nom_x[5];
   out_1960114956415971078[6] = delta_x[6] + nom_x[6];
   out_1960114956415971078[7] = delta_x[7] + nom_x[7];
   out_1960114956415971078[8] = delta_x[8] + nom_x[8];
   out_1960114956415971078[9] = delta_x[9] + nom_x[9];
   out_1960114956415971078[10] = delta_x[10] + nom_x[10];
   out_1960114956415971078[11] = delta_x[11] + nom_x[11];
   out_1960114956415971078[12] = delta_x[12] + nom_x[12];
   out_1960114956415971078[13] = delta_x[13] + nom_x[13];
   out_1960114956415971078[14] = delta_x[14] + nom_x[14];
   out_1960114956415971078[15] = delta_x[15] + nom_x[15];
   out_1960114956415971078[16] = delta_x[16] + nom_x[16];
   out_1960114956415971078[17] = delta_x[17] + nom_x[17];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_2006475466926383566) {
   out_2006475466926383566[0] = -nom_x[0] + true_x[0];
   out_2006475466926383566[1] = -nom_x[1] + true_x[1];
   out_2006475466926383566[2] = -nom_x[2] + true_x[2];
   out_2006475466926383566[3] = -nom_x[3] + true_x[3];
   out_2006475466926383566[4] = -nom_x[4] + true_x[4];
   out_2006475466926383566[5] = -nom_x[5] + true_x[5];
   out_2006475466926383566[6] = -nom_x[6] + true_x[6];
   out_2006475466926383566[7] = -nom_x[7] + true_x[7];
   out_2006475466926383566[8] = -nom_x[8] + true_x[8];
   out_2006475466926383566[9] = -nom_x[9] + true_x[9];
   out_2006475466926383566[10] = -nom_x[10] + true_x[10];
   out_2006475466926383566[11] = -nom_x[11] + true_x[11];
   out_2006475466926383566[12] = -nom_x[12] + true_x[12];
   out_2006475466926383566[13] = -nom_x[13] + true_x[13];
   out_2006475466926383566[14] = -nom_x[14] + true_x[14];
   out_2006475466926383566[15] = -nom_x[15] + true_x[15];
   out_2006475466926383566[16] = -nom_x[16] + true_x[16];
   out_2006475466926383566[17] = -nom_x[17] + true_x[17];
}
void H_mod_fun(double *state, double *out_902495049955041546) {
   out_902495049955041546[0] = 1.0;
   out_902495049955041546[1] = 0.0;
   out_902495049955041546[2] = 0.0;
   out_902495049955041546[3] = 0.0;
   out_902495049955041546[4] = 0.0;
   out_902495049955041546[5] = 0.0;
   out_902495049955041546[6] = 0.0;
   out_902495049955041546[7] = 0.0;
   out_902495049955041546[8] = 0.0;
   out_902495049955041546[9] = 0.0;
   out_902495049955041546[10] = 0.0;
   out_902495049955041546[11] = 0.0;
   out_902495049955041546[12] = 0.0;
   out_902495049955041546[13] = 0.0;
   out_902495049955041546[14] = 0.0;
   out_902495049955041546[15] = 0.0;
   out_902495049955041546[16] = 0.0;
   out_902495049955041546[17] = 0.0;
   out_902495049955041546[18] = 0.0;
   out_902495049955041546[19] = 1.0;
   out_902495049955041546[20] = 0.0;
   out_902495049955041546[21] = 0.0;
   out_902495049955041546[22] = 0.0;
   out_902495049955041546[23] = 0.0;
   out_902495049955041546[24] = 0.0;
   out_902495049955041546[25] = 0.0;
   out_902495049955041546[26] = 0.0;
   out_902495049955041546[27] = 0.0;
   out_902495049955041546[28] = 0.0;
   out_902495049955041546[29] = 0.0;
   out_902495049955041546[30] = 0.0;
   out_902495049955041546[31] = 0.0;
   out_902495049955041546[32] = 0.0;
   out_902495049955041546[33] = 0.0;
   out_902495049955041546[34] = 0.0;
   out_902495049955041546[35] = 0.0;
   out_902495049955041546[36] = 0.0;
   out_902495049955041546[37] = 0.0;
   out_902495049955041546[38] = 1.0;
   out_902495049955041546[39] = 0.0;
   out_902495049955041546[40] = 0.0;
   out_902495049955041546[41] = 0.0;
   out_902495049955041546[42] = 0.0;
   out_902495049955041546[43] = 0.0;
   out_902495049955041546[44] = 0.0;
   out_902495049955041546[45] = 0.0;
   out_902495049955041546[46] = 0.0;
   out_902495049955041546[47] = 0.0;
   out_902495049955041546[48] = 0.0;
   out_902495049955041546[49] = 0.0;
   out_902495049955041546[50] = 0.0;
   out_902495049955041546[51] = 0.0;
   out_902495049955041546[52] = 0.0;
   out_902495049955041546[53] = 0.0;
   out_902495049955041546[54] = 0.0;
   out_902495049955041546[55] = 0.0;
   out_902495049955041546[56] = 0.0;
   out_902495049955041546[57] = 1.0;
   out_902495049955041546[58] = 0.0;
   out_902495049955041546[59] = 0.0;
   out_902495049955041546[60] = 0.0;
   out_902495049955041546[61] = 0.0;
   out_902495049955041546[62] = 0.0;
   out_902495049955041546[63] = 0.0;
   out_902495049955041546[64] = 0.0;
   out_902495049955041546[65] = 0.0;
   out_902495049955041546[66] = 0.0;
   out_902495049955041546[67] = 0.0;
   out_902495049955041546[68] = 0.0;
   out_902495049955041546[69] = 0.0;
   out_902495049955041546[70] = 0.0;
   out_902495049955041546[71] = 0.0;
   out_902495049955041546[72] = 0.0;
   out_902495049955041546[73] = 0.0;
   out_902495049955041546[74] = 0.0;
   out_902495049955041546[75] = 0.0;
   out_902495049955041546[76] = 1.0;
   out_902495049955041546[77] = 0.0;
   out_902495049955041546[78] = 0.0;
   out_902495049955041546[79] = 0.0;
   out_902495049955041546[80] = 0.0;
   out_902495049955041546[81] = 0.0;
   out_902495049955041546[82] = 0.0;
   out_902495049955041546[83] = 0.0;
   out_902495049955041546[84] = 0.0;
   out_902495049955041546[85] = 0.0;
   out_902495049955041546[86] = 0.0;
   out_902495049955041546[87] = 0.0;
   out_902495049955041546[88] = 0.0;
   out_902495049955041546[89] = 0.0;
   out_902495049955041546[90] = 0.0;
   out_902495049955041546[91] = 0.0;
   out_902495049955041546[92] = 0.0;
   out_902495049955041546[93] = 0.0;
   out_902495049955041546[94] = 0.0;
   out_902495049955041546[95] = 1.0;
   out_902495049955041546[96] = 0.0;
   out_902495049955041546[97] = 0.0;
   out_902495049955041546[98] = 0.0;
   out_902495049955041546[99] = 0.0;
   out_902495049955041546[100] = 0.0;
   out_902495049955041546[101] = 0.0;
   out_902495049955041546[102] = 0.0;
   out_902495049955041546[103] = 0.0;
   out_902495049955041546[104] = 0.0;
   out_902495049955041546[105] = 0.0;
   out_902495049955041546[106] = 0.0;
   out_902495049955041546[107] = 0.0;
   out_902495049955041546[108] = 0.0;
   out_902495049955041546[109] = 0.0;
   out_902495049955041546[110] = 0.0;
   out_902495049955041546[111] = 0.0;
   out_902495049955041546[112] = 0.0;
   out_902495049955041546[113] = 0.0;
   out_902495049955041546[114] = 1.0;
   out_902495049955041546[115] = 0.0;
   out_902495049955041546[116] = 0.0;
   out_902495049955041546[117] = 0.0;
   out_902495049955041546[118] = 0.0;
   out_902495049955041546[119] = 0.0;
   out_902495049955041546[120] = 0.0;
   out_902495049955041546[121] = 0.0;
   out_902495049955041546[122] = 0.0;
   out_902495049955041546[123] = 0.0;
   out_902495049955041546[124] = 0.0;
   out_902495049955041546[125] = 0.0;
   out_902495049955041546[126] = 0.0;
   out_902495049955041546[127] = 0.0;
   out_902495049955041546[128] = 0.0;
   out_902495049955041546[129] = 0.0;
   out_902495049955041546[130] = 0.0;
   out_902495049955041546[131] = 0.0;
   out_902495049955041546[132] = 0.0;
   out_902495049955041546[133] = 1.0;
   out_902495049955041546[134] = 0.0;
   out_902495049955041546[135] = 0.0;
   out_902495049955041546[136] = 0.0;
   out_902495049955041546[137] = 0.0;
   out_902495049955041546[138] = 0.0;
   out_902495049955041546[139] = 0.0;
   out_902495049955041546[140] = 0.0;
   out_902495049955041546[141] = 0.0;
   out_902495049955041546[142] = 0.0;
   out_902495049955041546[143] = 0.0;
   out_902495049955041546[144] = 0.0;
   out_902495049955041546[145] = 0.0;
   out_902495049955041546[146] = 0.0;
   out_902495049955041546[147] = 0.0;
   out_902495049955041546[148] = 0.0;
   out_902495049955041546[149] = 0.0;
   out_902495049955041546[150] = 0.0;
   out_902495049955041546[151] = 0.0;
   out_902495049955041546[152] = 1.0;
   out_902495049955041546[153] = 0.0;
   out_902495049955041546[154] = 0.0;
   out_902495049955041546[155] = 0.0;
   out_902495049955041546[156] = 0.0;
   out_902495049955041546[157] = 0.0;
   out_902495049955041546[158] = 0.0;
   out_902495049955041546[159] = 0.0;
   out_902495049955041546[160] = 0.0;
   out_902495049955041546[161] = 0.0;
   out_902495049955041546[162] = 0.0;
   out_902495049955041546[163] = 0.0;
   out_902495049955041546[164] = 0.0;
   out_902495049955041546[165] = 0.0;
   out_902495049955041546[166] = 0.0;
   out_902495049955041546[167] = 0.0;
   out_902495049955041546[168] = 0.0;
   out_902495049955041546[169] = 0.0;
   out_902495049955041546[170] = 0.0;
   out_902495049955041546[171] = 1.0;
   out_902495049955041546[172] = 0.0;
   out_902495049955041546[173] = 0.0;
   out_902495049955041546[174] = 0.0;
   out_902495049955041546[175] = 0.0;
   out_902495049955041546[176] = 0.0;
   out_902495049955041546[177] = 0.0;
   out_902495049955041546[178] = 0.0;
   out_902495049955041546[179] = 0.0;
   out_902495049955041546[180] = 0.0;
   out_902495049955041546[181] = 0.0;
   out_902495049955041546[182] = 0.0;
   out_902495049955041546[183] = 0.0;
   out_902495049955041546[184] = 0.0;
   out_902495049955041546[185] = 0.0;
   out_902495049955041546[186] = 0.0;
   out_902495049955041546[187] = 0.0;
   out_902495049955041546[188] = 0.0;
   out_902495049955041546[189] = 0.0;
   out_902495049955041546[190] = 1.0;
   out_902495049955041546[191] = 0.0;
   out_902495049955041546[192] = 0.0;
   out_902495049955041546[193] = 0.0;
   out_902495049955041546[194] = 0.0;
   out_902495049955041546[195] = 0.0;
   out_902495049955041546[196] = 0.0;
   out_902495049955041546[197] = 0.0;
   out_902495049955041546[198] = 0.0;
   out_902495049955041546[199] = 0.0;
   out_902495049955041546[200] = 0.0;
   out_902495049955041546[201] = 0.0;
   out_902495049955041546[202] = 0.0;
   out_902495049955041546[203] = 0.0;
   out_902495049955041546[204] = 0.0;
   out_902495049955041546[205] = 0.0;
   out_902495049955041546[206] = 0.0;
   out_902495049955041546[207] = 0.0;
   out_902495049955041546[208] = 0.0;
   out_902495049955041546[209] = 1.0;
   out_902495049955041546[210] = 0.0;
   out_902495049955041546[211] = 0.0;
   out_902495049955041546[212] = 0.0;
   out_902495049955041546[213] = 0.0;
   out_902495049955041546[214] = 0.0;
   out_902495049955041546[215] = 0.0;
   out_902495049955041546[216] = 0.0;
   out_902495049955041546[217] = 0.0;
   out_902495049955041546[218] = 0.0;
   out_902495049955041546[219] = 0.0;
   out_902495049955041546[220] = 0.0;
   out_902495049955041546[221] = 0.0;
   out_902495049955041546[222] = 0.0;
   out_902495049955041546[223] = 0.0;
   out_902495049955041546[224] = 0.0;
   out_902495049955041546[225] = 0.0;
   out_902495049955041546[226] = 0.0;
   out_902495049955041546[227] = 0.0;
   out_902495049955041546[228] = 1.0;
   out_902495049955041546[229] = 0.0;
   out_902495049955041546[230] = 0.0;
   out_902495049955041546[231] = 0.0;
   out_902495049955041546[232] = 0.0;
   out_902495049955041546[233] = 0.0;
   out_902495049955041546[234] = 0.0;
   out_902495049955041546[235] = 0.0;
   out_902495049955041546[236] = 0.0;
   out_902495049955041546[237] = 0.0;
   out_902495049955041546[238] = 0.0;
   out_902495049955041546[239] = 0.0;
   out_902495049955041546[240] = 0.0;
   out_902495049955041546[241] = 0.0;
   out_902495049955041546[242] = 0.0;
   out_902495049955041546[243] = 0.0;
   out_902495049955041546[244] = 0.0;
   out_902495049955041546[245] = 0.0;
   out_902495049955041546[246] = 0.0;
   out_902495049955041546[247] = 1.0;
   out_902495049955041546[248] = 0.0;
   out_902495049955041546[249] = 0.0;
   out_902495049955041546[250] = 0.0;
   out_902495049955041546[251] = 0.0;
   out_902495049955041546[252] = 0.0;
   out_902495049955041546[253] = 0.0;
   out_902495049955041546[254] = 0.0;
   out_902495049955041546[255] = 0.0;
   out_902495049955041546[256] = 0.0;
   out_902495049955041546[257] = 0.0;
   out_902495049955041546[258] = 0.0;
   out_902495049955041546[259] = 0.0;
   out_902495049955041546[260] = 0.0;
   out_902495049955041546[261] = 0.0;
   out_902495049955041546[262] = 0.0;
   out_902495049955041546[263] = 0.0;
   out_902495049955041546[264] = 0.0;
   out_902495049955041546[265] = 0.0;
   out_902495049955041546[266] = 1.0;
   out_902495049955041546[267] = 0.0;
   out_902495049955041546[268] = 0.0;
   out_902495049955041546[269] = 0.0;
   out_902495049955041546[270] = 0.0;
   out_902495049955041546[271] = 0.0;
   out_902495049955041546[272] = 0.0;
   out_902495049955041546[273] = 0.0;
   out_902495049955041546[274] = 0.0;
   out_902495049955041546[275] = 0.0;
   out_902495049955041546[276] = 0.0;
   out_902495049955041546[277] = 0.0;
   out_902495049955041546[278] = 0.0;
   out_902495049955041546[279] = 0.0;
   out_902495049955041546[280] = 0.0;
   out_902495049955041546[281] = 0.0;
   out_902495049955041546[282] = 0.0;
   out_902495049955041546[283] = 0.0;
   out_902495049955041546[284] = 0.0;
   out_902495049955041546[285] = 1.0;
   out_902495049955041546[286] = 0.0;
   out_902495049955041546[287] = 0.0;
   out_902495049955041546[288] = 0.0;
   out_902495049955041546[289] = 0.0;
   out_902495049955041546[290] = 0.0;
   out_902495049955041546[291] = 0.0;
   out_902495049955041546[292] = 0.0;
   out_902495049955041546[293] = 0.0;
   out_902495049955041546[294] = 0.0;
   out_902495049955041546[295] = 0.0;
   out_902495049955041546[296] = 0.0;
   out_902495049955041546[297] = 0.0;
   out_902495049955041546[298] = 0.0;
   out_902495049955041546[299] = 0.0;
   out_902495049955041546[300] = 0.0;
   out_902495049955041546[301] = 0.0;
   out_902495049955041546[302] = 0.0;
   out_902495049955041546[303] = 0.0;
   out_902495049955041546[304] = 1.0;
   out_902495049955041546[305] = 0.0;
   out_902495049955041546[306] = 0.0;
   out_902495049955041546[307] = 0.0;
   out_902495049955041546[308] = 0.0;
   out_902495049955041546[309] = 0.0;
   out_902495049955041546[310] = 0.0;
   out_902495049955041546[311] = 0.0;
   out_902495049955041546[312] = 0.0;
   out_902495049955041546[313] = 0.0;
   out_902495049955041546[314] = 0.0;
   out_902495049955041546[315] = 0.0;
   out_902495049955041546[316] = 0.0;
   out_902495049955041546[317] = 0.0;
   out_902495049955041546[318] = 0.0;
   out_902495049955041546[319] = 0.0;
   out_902495049955041546[320] = 0.0;
   out_902495049955041546[321] = 0.0;
   out_902495049955041546[322] = 0.0;
   out_902495049955041546[323] = 1.0;
}
void f_fun(double *state, double dt, double *out_7574196636600309420) {
   out_7574196636600309420[0] = atan2((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), -(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]));
   out_7574196636600309420[1] = asin(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]));
   out_7574196636600309420[2] = atan2(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), -(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]));
   out_7574196636600309420[3] = dt*state[12] + state[3];
   out_7574196636600309420[4] = dt*state[13] + state[4];
   out_7574196636600309420[5] = dt*state[14] + state[5];
   out_7574196636600309420[6] = state[6];
   out_7574196636600309420[7] = state[7];
   out_7574196636600309420[8] = state[8];
   out_7574196636600309420[9] = state[9];
   out_7574196636600309420[10] = state[10];
   out_7574196636600309420[11] = state[11];
   out_7574196636600309420[12] = state[12];
   out_7574196636600309420[13] = state[13];
   out_7574196636600309420[14] = state[14];
   out_7574196636600309420[15] = state[15];
   out_7574196636600309420[16] = state[16];
   out_7574196636600309420[17] = state[17];
}
void F_fun(double *state, double dt, double *out_4435575338383037352) {
   out_4435575338383037352[0] = ((-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*cos(state[0])*cos(state[1]) - sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*cos(state[0])*cos(state[1]) - sin(dt*state[6])*sin(state[0])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_4435575338383037352[1] = ((-sin(dt*state[6])*sin(dt*state[8]) - sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*cos(state[1]) - (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*sin(state[1]) - sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(state[0]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*sin(state[1]) + (-sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) + sin(dt*state[8])*cos(dt*state[6]))*cos(state[1]) - sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(state[0]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_4435575338383037352[2] = 0;
   out_4435575338383037352[3] = 0;
   out_4435575338383037352[4] = 0;
   out_4435575338383037352[5] = 0;
   out_4435575338383037352[6] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(dt*cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) - dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_4435575338383037352[7] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*sin(dt*state[7])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[6])*sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) - dt*sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[7])*cos(dt*state[6])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[8])*sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]) - dt*sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_4435575338383037352[8] = ((dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((dt*sin(dt*state[6])*sin(dt*state[8]) + dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_4435575338383037352[9] = 0;
   out_4435575338383037352[10] = 0;
   out_4435575338383037352[11] = 0;
   out_4435575338383037352[12] = 0;
   out_4435575338383037352[13] = 0;
   out_4435575338383037352[14] = 0;
   out_4435575338383037352[15] = 0;
   out_4435575338383037352[16] = 0;
   out_4435575338383037352[17] = 0;
   out_4435575338383037352[18] = (-sin(dt*state[7])*sin(state[0])*cos(state[1]) - sin(dt*state[8])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_4435575338383037352[19] = (-sin(dt*state[7])*sin(state[1])*cos(state[0]) + sin(dt*state[8])*sin(state[0])*sin(state[1])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_4435575338383037352[20] = 0;
   out_4435575338383037352[21] = 0;
   out_4435575338383037352[22] = 0;
   out_4435575338383037352[23] = 0;
   out_4435575338383037352[24] = 0;
   out_4435575338383037352[25] = (dt*sin(dt*state[7])*sin(dt*state[8])*sin(state[0])*cos(state[1]) - dt*sin(dt*state[7])*sin(state[1])*cos(dt*state[8]) + dt*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_4435575338383037352[26] = (-dt*sin(dt*state[8])*sin(state[1])*cos(dt*state[7]) - dt*sin(state[0])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_4435575338383037352[27] = 0;
   out_4435575338383037352[28] = 0;
   out_4435575338383037352[29] = 0;
   out_4435575338383037352[30] = 0;
   out_4435575338383037352[31] = 0;
   out_4435575338383037352[32] = 0;
   out_4435575338383037352[33] = 0;
   out_4435575338383037352[34] = 0;
   out_4435575338383037352[35] = 0;
   out_4435575338383037352[36] = ((sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_4435575338383037352[37] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-sin(dt*state[7])*sin(state[2])*cos(state[0])*cos(state[1]) + sin(dt*state[8])*sin(state[0])*sin(state[2])*cos(dt*state[7])*cos(state[1]) - sin(state[1])*sin(state[2])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(-sin(dt*state[7])*cos(state[0])*cos(state[1])*cos(state[2]) + sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1])*cos(state[2]) - sin(state[1])*cos(dt*state[7])*cos(dt*state[8])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_4435575338383037352[38] = ((-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (-sin(state[0])*sin(state[1])*sin(state[2]) - cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_4435575338383037352[39] = 0;
   out_4435575338383037352[40] = 0;
   out_4435575338383037352[41] = 0;
   out_4435575338383037352[42] = 0;
   out_4435575338383037352[43] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(dt*(sin(state[0])*cos(state[2]) - sin(state[1])*sin(state[2])*cos(state[0]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*sin(state[2])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(dt*(-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_4435575338383037352[44] = (dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*sin(state[2])*cos(dt*state[7])*cos(state[1]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + (dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[7])*cos(state[1])*cos(state[2]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_4435575338383037352[45] = 0;
   out_4435575338383037352[46] = 0;
   out_4435575338383037352[47] = 0;
   out_4435575338383037352[48] = 0;
   out_4435575338383037352[49] = 0;
   out_4435575338383037352[50] = 0;
   out_4435575338383037352[51] = 0;
   out_4435575338383037352[52] = 0;
   out_4435575338383037352[53] = 0;
   out_4435575338383037352[54] = 0;
   out_4435575338383037352[55] = 0;
   out_4435575338383037352[56] = 0;
   out_4435575338383037352[57] = 1;
   out_4435575338383037352[58] = 0;
   out_4435575338383037352[59] = 0;
   out_4435575338383037352[60] = 0;
   out_4435575338383037352[61] = 0;
   out_4435575338383037352[62] = 0;
   out_4435575338383037352[63] = 0;
   out_4435575338383037352[64] = 0;
   out_4435575338383037352[65] = 0;
   out_4435575338383037352[66] = dt;
   out_4435575338383037352[67] = 0;
   out_4435575338383037352[68] = 0;
   out_4435575338383037352[69] = 0;
   out_4435575338383037352[70] = 0;
   out_4435575338383037352[71] = 0;
   out_4435575338383037352[72] = 0;
   out_4435575338383037352[73] = 0;
   out_4435575338383037352[74] = 0;
   out_4435575338383037352[75] = 0;
   out_4435575338383037352[76] = 1;
   out_4435575338383037352[77] = 0;
   out_4435575338383037352[78] = 0;
   out_4435575338383037352[79] = 0;
   out_4435575338383037352[80] = 0;
   out_4435575338383037352[81] = 0;
   out_4435575338383037352[82] = 0;
   out_4435575338383037352[83] = 0;
   out_4435575338383037352[84] = 0;
   out_4435575338383037352[85] = dt;
   out_4435575338383037352[86] = 0;
   out_4435575338383037352[87] = 0;
   out_4435575338383037352[88] = 0;
   out_4435575338383037352[89] = 0;
   out_4435575338383037352[90] = 0;
   out_4435575338383037352[91] = 0;
   out_4435575338383037352[92] = 0;
   out_4435575338383037352[93] = 0;
   out_4435575338383037352[94] = 0;
   out_4435575338383037352[95] = 1;
   out_4435575338383037352[96] = 0;
   out_4435575338383037352[97] = 0;
   out_4435575338383037352[98] = 0;
   out_4435575338383037352[99] = 0;
   out_4435575338383037352[100] = 0;
   out_4435575338383037352[101] = 0;
   out_4435575338383037352[102] = 0;
   out_4435575338383037352[103] = 0;
   out_4435575338383037352[104] = dt;
   out_4435575338383037352[105] = 0;
   out_4435575338383037352[106] = 0;
   out_4435575338383037352[107] = 0;
   out_4435575338383037352[108] = 0;
   out_4435575338383037352[109] = 0;
   out_4435575338383037352[110] = 0;
   out_4435575338383037352[111] = 0;
   out_4435575338383037352[112] = 0;
   out_4435575338383037352[113] = 0;
   out_4435575338383037352[114] = 1;
   out_4435575338383037352[115] = 0;
   out_4435575338383037352[116] = 0;
   out_4435575338383037352[117] = 0;
   out_4435575338383037352[118] = 0;
   out_4435575338383037352[119] = 0;
   out_4435575338383037352[120] = 0;
   out_4435575338383037352[121] = 0;
   out_4435575338383037352[122] = 0;
   out_4435575338383037352[123] = 0;
   out_4435575338383037352[124] = 0;
   out_4435575338383037352[125] = 0;
   out_4435575338383037352[126] = 0;
   out_4435575338383037352[127] = 0;
   out_4435575338383037352[128] = 0;
   out_4435575338383037352[129] = 0;
   out_4435575338383037352[130] = 0;
   out_4435575338383037352[131] = 0;
   out_4435575338383037352[132] = 0;
   out_4435575338383037352[133] = 1;
   out_4435575338383037352[134] = 0;
   out_4435575338383037352[135] = 0;
   out_4435575338383037352[136] = 0;
   out_4435575338383037352[137] = 0;
   out_4435575338383037352[138] = 0;
   out_4435575338383037352[139] = 0;
   out_4435575338383037352[140] = 0;
   out_4435575338383037352[141] = 0;
   out_4435575338383037352[142] = 0;
   out_4435575338383037352[143] = 0;
   out_4435575338383037352[144] = 0;
   out_4435575338383037352[145] = 0;
   out_4435575338383037352[146] = 0;
   out_4435575338383037352[147] = 0;
   out_4435575338383037352[148] = 0;
   out_4435575338383037352[149] = 0;
   out_4435575338383037352[150] = 0;
   out_4435575338383037352[151] = 0;
   out_4435575338383037352[152] = 1;
   out_4435575338383037352[153] = 0;
   out_4435575338383037352[154] = 0;
   out_4435575338383037352[155] = 0;
   out_4435575338383037352[156] = 0;
   out_4435575338383037352[157] = 0;
   out_4435575338383037352[158] = 0;
   out_4435575338383037352[159] = 0;
   out_4435575338383037352[160] = 0;
   out_4435575338383037352[161] = 0;
   out_4435575338383037352[162] = 0;
   out_4435575338383037352[163] = 0;
   out_4435575338383037352[164] = 0;
   out_4435575338383037352[165] = 0;
   out_4435575338383037352[166] = 0;
   out_4435575338383037352[167] = 0;
   out_4435575338383037352[168] = 0;
   out_4435575338383037352[169] = 0;
   out_4435575338383037352[170] = 0;
   out_4435575338383037352[171] = 1;
   out_4435575338383037352[172] = 0;
   out_4435575338383037352[173] = 0;
   out_4435575338383037352[174] = 0;
   out_4435575338383037352[175] = 0;
   out_4435575338383037352[176] = 0;
   out_4435575338383037352[177] = 0;
   out_4435575338383037352[178] = 0;
   out_4435575338383037352[179] = 0;
   out_4435575338383037352[180] = 0;
   out_4435575338383037352[181] = 0;
   out_4435575338383037352[182] = 0;
   out_4435575338383037352[183] = 0;
   out_4435575338383037352[184] = 0;
   out_4435575338383037352[185] = 0;
   out_4435575338383037352[186] = 0;
   out_4435575338383037352[187] = 0;
   out_4435575338383037352[188] = 0;
   out_4435575338383037352[189] = 0;
   out_4435575338383037352[190] = 1;
   out_4435575338383037352[191] = 0;
   out_4435575338383037352[192] = 0;
   out_4435575338383037352[193] = 0;
   out_4435575338383037352[194] = 0;
   out_4435575338383037352[195] = 0;
   out_4435575338383037352[196] = 0;
   out_4435575338383037352[197] = 0;
   out_4435575338383037352[198] = 0;
   out_4435575338383037352[199] = 0;
   out_4435575338383037352[200] = 0;
   out_4435575338383037352[201] = 0;
   out_4435575338383037352[202] = 0;
   out_4435575338383037352[203] = 0;
   out_4435575338383037352[204] = 0;
   out_4435575338383037352[205] = 0;
   out_4435575338383037352[206] = 0;
   out_4435575338383037352[207] = 0;
   out_4435575338383037352[208] = 0;
   out_4435575338383037352[209] = 1;
   out_4435575338383037352[210] = 0;
   out_4435575338383037352[211] = 0;
   out_4435575338383037352[212] = 0;
   out_4435575338383037352[213] = 0;
   out_4435575338383037352[214] = 0;
   out_4435575338383037352[215] = 0;
   out_4435575338383037352[216] = 0;
   out_4435575338383037352[217] = 0;
   out_4435575338383037352[218] = 0;
   out_4435575338383037352[219] = 0;
   out_4435575338383037352[220] = 0;
   out_4435575338383037352[221] = 0;
   out_4435575338383037352[222] = 0;
   out_4435575338383037352[223] = 0;
   out_4435575338383037352[224] = 0;
   out_4435575338383037352[225] = 0;
   out_4435575338383037352[226] = 0;
   out_4435575338383037352[227] = 0;
   out_4435575338383037352[228] = 1;
   out_4435575338383037352[229] = 0;
   out_4435575338383037352[230] = 0;
   out_4435575338383037352[231] = 0;
   out_4435575338383037352[232] = 0;
   out_4435575338383037352[233] = 0;
   out_4435575338383037352[234] = 0;
   out_4435575338383037352[235] = 0;
   out_4435575338383037352[236] = 0;
   out_4435575338383037352[237] = 0;
   out_4435575338383037352[238] = 0;
   out_4435575338383037352[239] = 0;
   out_4435575338383037352[240] = 0;
   out_4435575338383037352[241] = 0;
   out_4435575338383037352[242] = 0;
   out_4435575338383037352[243] = 0;
   out_4435575338383037352[244] = 0;
   out_4435575338383037352[245] = 0;
   out_4435575338383037352[246] = 0;
   out_4435575338383037352[247] = 1;
   out_4435575338383037352[248] = 0;
   out_4435575338383037352[249] = 0;
   out_4435575338383037352[250] = 0;
   out_4435575338383037352[251] = 0;
   out_4435575338383037352[252] = 0;
   out_4435575338383037352[253] = 0;
   out_4435575338383037352[254] = 0;
   out_4435575338383037352[255] = 0;
   out_4435575338383037352[256] = 0;
   out_4435575338383037352[257] = 0;
   out_4435575338383037352[258] = 0;
   out_4435575338383037352[259] = 0;
   out_4435575338383037352[260] = 0;
   out_4435575338383037352[261] = 0;
   out_4435575338383037352[262] = 0;
   out_4435575338383037352[263] = 0;
   out_4435575338383037352[264] = 0;
   out_4435575338383037352[265] = 0;
   out_4435575338383037352[266] = 1;
   out_4435575338383037352[267] = 0;
   out_4435575338383037352[268] = 0;
   out_4435575338383037352[269] = 0;
   out_4435575338383037352[270] = 0;
   out_4435575338383037352[271] = 0;
   out_4435575338383037352[272] = 0;
   out_4435575338383037352[273] = 0;
   out_4435575338383037352[274] = 0;
   out_4435575338383037352[275] = 0;
   out_4435575338383037352[276] = 0;
   out_4435575338383037352[277] = 0;
   out_4435575338383037352[278] = 0;
   out_4435575338383037352[279] = 0;
   out_4435575338383037352[280] = 0;
   out_4435575338383037352[281] = 0;
   out_4435575338383037352[282] = 0;
   out_4435575338383037352[283] = 0;
   out_4435575338383037352[284] = 0;
   out_4435575338383037352[285] = 1;
   out_4435575338383037352[286] = 0;
   out_4435575338383037352[287] = 0;
   out_4435575338383037352[288] = 0;
   out_4435575338383037352[289] = 0;
   out_4435575338383037352[290] = 0;
   out_4435575338383037352[291] = 0;
   out_4435575338383037352[292] = 0;
   out_4435575338383037352[293] = 0;
   out_4435575338383037352[294] = 0;
   out_4435575338383037352[295] = 0;
   out_4435575338383037352[296] = 0;
   out_4435575338383037352[297] = 0;
   out_4435575338383037352[298] = 0;
   out_4435575338383037352[299] = 0;
   out_4435575338383037352[300] = 0;
   out_4435575338383037352[301] = 0;
   out_4435575338383037352[302] = 0;
   out_4435575338383037352[303] = 0;
   out_4435575338383037352[304] = 1;
   out_4435575338383037352[305] = 0;
   out_4435575338383037352[306] = 0;
   out_4435575338383037352[307] = 0;
   out_4435575338383037352[308] = 0;
   out_4435575338383037352[309] = 0;
   out_4435575338383037352[310] = 0;
   out_4435575338383037352[311] = 0;
   out_4435575338383037352[312] = 0;
   out_4435575338383037352[313] = 0;
   out_4435575338383037352[314] = 0;
   out_4435575338383037352[315] = 0;
   out_4435575338383037352[316] = 0;
   out_4435575338383037352[317] = 0;
   out_4435575338383037352[318] = 0;
   out_4435575338383037352[319] = 0;
   out_4435575338383037352[320] = 0;
   out_4435575338383037352[321] = 0;
   out_4435575338383037352[322] = 0;
   out_4435575338383037352[323] = 1;
}
void h_4(double *state, double *unused, double *out_6570718166173293336) {
   out_6570718166173293336[0] = state[6] + state[9];
   out_6570718166173293336[1] = state[7] + state[10];
   out_6570718166173293336[2] = state[8] + state[11];
}
void H_4(double *state, double *unused, double *out_3910116084230207982) {
   out_3910116084230207982[0] = 0;
   out_3910116084230207982[1] = 0;
   out_3910116084230207982[2] = 0;
   out_3910116084230207982[3] = 0;
   out_3910116084230207982[4] = 0;
   out_3910116084230207982[5] = 0;
   out_3910116084230207982[6] = 1;
   out_3910116084230207982[7] = 0;
   out_3910116084230207982[8] = 0;
   out_3910116084230207982[9] = 1;
   out_3910116084230207982[10] = 0;
   out_3910116084230207982[11] = 0;
   out_3910116084230207982[12] = 0;
   out_3910116084230207982[13] = 0;
   out_3910116084230207982[14] = 0;
   out_3910116084230207982[15] = 0;
   out_3910116084230207982[16] = 0;
   out_3910116084230207982[17] = 0;
   out_3910116084230207982[18] = 0;
   out_3910116084230207982[19] = 0;
   out_3910116084230207982[20] = 0;
   out_3910116084230207982[21] = 0;
   out_3910116084230207982[22] = 0;
   out_3910116084230207982[23] = 0;
   out_3910116084230207982[24] = 0;
   out_3910116084230207982[25] = 1;
   out_3910116084230207982[26] = 0;
   out_3910116084230207982[27] = 0;
   out_3910116084230207982[28] = 1;
   out_3910116084230207982[29] = 0;
   out_3910116084230207982[30] = 0;
   out_3910116084230207982[31] = 0;
   out_3910116084230207982[32] = 0;
   out_3910116084230207982[33] = 0;
   out_3910116084230207982[34] = 0;
   out_3910116084230207982[35] = 0;
   out_3910116084230207982[36] = 0;
   out_3910116084230207982[37] = 0;
   out_3910116084230207982[38] = 0;
   out_3910116084230207982[39] = 0;
   out_3910116084230207982[40] = 0;
   out_3910116084230207982[41] = 0;
   out_3910116084230207982[42] = 0;
   out_3910116084230207982[43] = 0;
   out_3910116084230207982[44] = 1;
   out_3910116084230207982[45] = 0;
   out_3910116084230207982[46] = 0;
   out_3910116084230207982[47] = 1;
   out_3910116084230207982[48] = 0;
   out_3910116084230207982[49] = 0;
   out_3910116084230207982[50] = 0;
   out_3910116084230207982[51] = 0;
   out_3910116084230207982[52] = 0;
   out_3910116084230207982[53] = 0;
}
void h_10(double *state, double *unused, double *out_6911270385569292210) {
   out_6911270385569292210[0] = 9.8100000000000005*sin(state[1]) - state[4]*state[8] + state[5]*state[7] + state[12] + state[15];
   out_6911270385569292210[1] = -9.8100000000000005*sin(state[0])*cos(state[1]) + state[3]*state[8] - state[5]*state[6] + state[13] + state[16];
   out_6911270385569292210[2] = -9.8100000000000005*cos(state[0])*cos(state[1]) - state[3]*state[7] + state[4]*state[6] + state[14] + state[17];
}
void H_10(double *state, double *unused, double *out_2938230346861354752) {
   out_2938230346861354752[0] = 0;
   out_2938230346861354752[1] = 9.8100000000000005*cos(state[1]);
   out_2938230346861354752[2] = 0;
   out_2938230346861354752[3] = 0;
   out_2938230346861354752[4] = -state[8];
   out_2938230346861354752[5] = state[7];
   out_2938230346861354752[6] = 0;
   out_2938230346861354752[7] = state[5];
   out_2938230346861354752[8] = -state[4];
   out_2938230346861354752[9] = 0;
   out_2938230346861354752[10] = 0;
   out_2938230346861354752[11] = 0;
   out_2938230346861354752[12] = 1;
   out_2938230346861354752[13] = 0;
   out_2938230346861354752[14] = 0;
   out_2938230346861354752[15] = 1;
   out_2938230346861354752[16] = 0;
   out_2938230346861354752[17] = 0;
   out_2938230346861354752[18] = -9.8100000000000005*cos(state[0])*cos(state[1]);
   out_2938230346861354752[19] = 9.8100000000000005*sin(state[0])*sin(state[1]);
   out_2938230346861354752[20] = 0;
   out_2938230346861354752[21] = state[8];
   out_2938230346861354752[22] = 0;
   out_2938230346861354752[23] = -state[6];
   out_2938230346861354752[24] = -state[5];
   out_2938230346861354752[25] = 0;
   out_2938230346861354752[26] = state[3];
   out_2938230346861354752[27] = 0;
   out_2938230346861354752[28] = 0;
   out_2938230346861354752[29] = 0;
   out_2938230346861354752[30] = 0;
   out_2938230346861354752[31] = 1;
   out_2938230346861354752[32] = 0;
   out_2938230346861354752[33] = 0;
   out_2938230346861354752[34] = 1;
   out_2938230346861354752[35] = 0;
   out_2938230346861354752[36] = 9.8100000000000005*sin(state[0])*cos(state[1]);
   out_2938230346861354752[37] = 9.8100000000000005*sin(state[1])*cos(state[0]);
   out_2938230346861354752[38] = 0;
   out_2938230346861354752[39] = -state[7];
   out_2938230346861354752[40] = state[6];
   out_2938230346861354752[41] = 0;
   out_2938230346861354752[42] = state[4];
   out_2938230346861354752[43] = -state[3];
   out_2938230346861354752[44] = 0;
   out_2938230346861354752[45] = 0;
   out_2938230346861354752[46] = 0;
   out_2938230346861354752[47] = 0;
   out_2938230346861354752[48] = 0;
   out_2938230346861354752[49] = 0;
   out_2938230346861354752[50] = 1;
   out_2938230346861354752[51] = 0;
   out_2938230346861354752[52] = 0;
   out_2938230346861354752[53] = 1;
}
void h_13(double *state, double *unused, double *out_8645796931003291833) {
   out_8645796931003291833[0] = state[3];
   out_8645796931003291833[1] = state[4];
   out_8645796931003291833[2] = state[5];
}
void H_13(double *state, double *unused, double *out_7122389909562540783) {
   out_7122389909562540783[0] = 0;
   out_7122389909562540783[1] = 0;
   out_7122389909562540783[2] = 0;
   out_7122389909562540783[3] = 1;
   out_7122389909562540783[4] = 0;
   out_7122389909562540783[5] = 0;
   out_7122389909562540783[6] = 0;
   out_7122389909562540783[7] = 0;
   out_7122389909562540783[8] = 0;
   out_7122389909562540783[9] = 0;
   out_7122389909562540783[10] = 0;
   out_7122389909562540783[11] = 0;
   out_7122389909562540783[12] = 0;
   out_7122389909562540783[13] = 0;
   out_7122389909562540783[14] = 0;
   out_7122389909562540783[15] = 0;
   out_7122389909562540783[16] = 0;
   out_7122389909562540783[17] = 0;
   out_7122389909562540783[18] = 0;
   out_7122389909562540783[19] = 0;
   out_7122389909562540783[20] = 0;
   out_7122389909562540783[21] = 0;
   out_7122389909562540783[22] = 1;
   out_7122389909562540783[23] = 0;
   out_7122389909562540783[24] = 0;
   out_7122389909562540783[25] = 0;
   out_7122389909562540783[26] = 0;
   out_7122389909562540783[27] = 0;
   out_7122389909562540783[28] = 0;
   out_7122389909562540783[29] = 0;
   out_7122389909562540783[30] = 0;
   out_7122389909562540783[31] = 0;
   out_7122389909562540783[32] = 0;
   out_7122389909562540783[33] = 0;
   out_7122389909562540783[34] = 0;
   out_7122389909562540783[35] = 0;
   out_7122389909562540783[36] = 0;
   out_7122389909562540783[37] = 0;
   out_7122389909562540783[38] = 0;
   out_7122389909562540783[39] = 0;
   out_7122389909562540783[40] = 0;
   out_7122389909562540783[41] = 1;
   out_7122389909562540783[42] = 0;
   out_7122389909562540783[43] = 0;
   out_7122389909562540783[44] = 0;
   out_7122389909562540783[45] = 0;
   out_7122389909562540783[46] = 0;
   out_7122389909562540783[47] = 0;
   out_7122389909562540783[48] = 0;
   out_7122389909562540783[49] = 0;
   out_7122389909562540783[50] = 0;
   out_7122389909562540783[51] = 0;
   out_7122389909562540783[52] = 0;
   out_7122389909562540783[53] = 0;
}
void h_14(double *state, double *unused, double *out_7976765389315298219) {
   out_7976765389315298219[0] = state[6];
   out_7976765389315298219[1] = state[7];
   out_7976765389315298219[2] = state[8];
}
void H_14(double *state, double *unused, double *out_7873356940569692511) {
   out_7873356940569692511[0] = 0;
   out_7873356940569692511[1] = 0;
   out_7873356940569692511[2] = 0;
   out_7873356940569692511[3] = 0;
   out_7873356940569692511[4] = 0;
   out_7873356940569692511[5] = 0;
   out_7873356940569692511[6] = 1;
   out_7873356940569692511[7] = 0;
   out_7873356940569692511[8] = 0;
   out_7873356940569692511[9] = 0;
   out_7873356940569692511[10] = 0;
   out_7873356940569692511[11] = 0;
   out_7873356940569692511[12] = 0;
   out_7873356940569692511[13] = 0;
   out_7873356940569692511[14] = 0;
   out_7873356940569692511[15] = 0;
   out_7873356940569692511[16] = 0;
   out_7873356940569692511[17] = 0;
   out_7873356940569692511[18] = 0;
   out_7873356940569692511[19] = 0;
   out_7873356940569692511[20] = 0;
   out_7873356940569692511[21] = 0;
   out_7873356940569692511[22] = 0;
   out_7873356940569692511[23] = 0;
   out_7873356940569692511[24] = 0;
   out_7873356940569692511[25] = 1;
   out_7873356940569692511[26] = 0;
   out_7873356940569692511[27] = 0;
   out_7873356940569692511[28] = 0;
   out_7873356940569692511[29] = 0;
   out_7873356940569692511[30] = 0;
   out_7873356940569692511[31] = 0;
   out_7873356940569692511[32] = 0;
   out_7873356940569692511[33] = 0;
   out_7873356940569692511[34] = 0;
   out_7873356940569692511[35] = 0;
   out_7873356940569692511[36] = 0;
   out_7873356940569692511[37] = 0;
   out_7873356940569692511[38] = 0;
   out_7873356940569692511[39] = 0;
   out_7873356940569692511[40] = 0;
   out_7873356940569692511[41] = 0;
   out_7873356940569692511[42] = 0;
   out_7873356940569692511[43] = 0;
   out_7873356940569692511[44] = 1;
   out_7873356940569692511[45] = 0;
   out_7873356940569692511[46] = 0;
   out_7873356940569692511[47] = 0;
   out_7873356940569692511[48] = 0;
   out_7873356940569692511[49] = 0;
   out_7873356940569692511[50] = 0;
   out_7873356940569692511[51] = 0;
   out_7873356940569692511[52] = 0;
   out_7873356940569692511[53] = 0;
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
void pose_err_fun(double *nom_x, double *delta_x, double *out_1960114956415971078) {
  err_fun(nom_x, delta_x, out_1960114956415971078);
}
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_2006475466926383566) {
  inv_err_fun(nom_x, true_x, out_2006475466926383566);
}
void pose_H_mod_fun(double *state, double *out_902495049955041546) {
  H_mod_fun(state, out_902495049955041546);
}
void pose_f_fun(double *state, double dt, double *out_7574196636600309420) {
  f_fun(state,  dt, out_7574196636600309420);
}
void pose_F_fun(double *state, double dt, double *out_4435575338383037352) {
  F_fun(state,  dt, out_4435575338383037352);
}
void pose_h_4(double *state, double *unused, double *out_6570718166173293336) {
  h_4(state, unused, out_6570718166173293336);
}
void pose_H_4(double *state, double *unused, double *out_3910116084230207982) {
  H_4(state, unused, out_3910116084230207982);
}
void pose_h_10(double *state, double *unused, double *out_6911270385569292210) {
  h_10(state, unused, out_6911270385569292210);
}
void pose_H_10(double *state, double *unused, double *out_2938230346861354752) {
  H_10(state, unused, out_2938230346861354752);
}
void pose_h_13(double *state, double *unused, double *out_8645796931003291833) {
  h_13(state, unused, out_8645796931003291833);
}
void pose_H_13(double *state, double *unused, double *out_7122389909562540783) {
  H_13(state, unused, out_7122389909562540783);
}
void pose_h_14(double *state, double *unused, double *out_7976765389315298219) {
  h_14(state, unused, out_7976765389315298219);
}
void pose_H_14(double *state, double *unused, double *out_7873356940569692511) {
  H_14(state, unused, out_7873356940569692511);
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
