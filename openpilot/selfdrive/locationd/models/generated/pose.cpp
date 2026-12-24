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
void err_fun(double *nom_x, double *delta_x, double *out_1038938186934991825) {
   out_1038938186934991825[0] = delta_x[0] + nom_x[0];
   out_1038938186934991825[1] = delta_x[1] + nom_x[1];
   out_1038938186934991825[2] = delta_x[2] + nom_x[2];
   out_1038938186934991825[3] = delta_x[3] + nom_x[3];
   out_1038938186934991825[4] = delta_x[4] + nom_x[4];
   out_1038938186934991825[5] = delta_x[5] + nom_x[5];
   out_1038938186934991825[6] = delta_x[6] + nom_x[6];
   out_1038938186934991825[7] = delta_x[7] + nom_x[7];
   out_1038938186934991825[8] = delta_x[8] + nom_x[8];
   out_1038938186934991825[9] = delta_x[9] + nom_x[9];
   out_1038938186934991825[10] = delta_x[10] + nom_x[10];
   out_1038938186934991825[11] = delta_x[11] + nom_x[11];
   out_1038938186934991825[12] = delta_x[12] + nom_x[12];
   out_1038938186934991825[13] = delta_x[13] + nom_x[13];
   out_1038938186934991825[14] = delta_x[14] + nom_x[14];
   out_1038938186934991825[15] = delta_x[15] + nom_x[15];
   out_1038938186934991825[16] = delta_x[16] + nom_x[16];
   out_1038938186934991825[17] = delta_x[17] + nom_x[17];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_2353731551988490729) {
   out_2353731551988490729[0] = -nom_x[0] + true_x[0];
   out_2353731551988490729[1] = -nom_x[1] + true_x[1];
   out_2353731551988490729[2] = -nom_x[2] + true_x[2];
   out_2353731551988490729[3] = -nom_x[3] + true_x[3];
   out_2353731551988490729[4] = -nom_x[4] + true_x[4];
   out_2353731551988490729[5] = -nom_x[5] + true_x[5];
   out_2353731551988490729[6] = -nom_x[6] + true_x[6];
   out_2353731551988490729[7] = -nom_x[7] + true_x[7];
   out_2353731551988490729[8] = -nom_x[8] + true_x[8];
   out_2353731551988490729[9] = -nom_x[9] + true_x[9];
   out_2353731551988490729[10] = -nom_x[10] + true_x[10];
   out_2353731551988490729[11] = -nom_x[11] + true_x[11];
   out_2353731551988490729[12] = -nom_x[12] + true_x[12];
   out_2353731551988490729[13] = -nom_x[13] + true_x[13];
   out_2353731551988490729[14] = -nom_x[14] + true_x[14];
   out_2353731551988490729[15] = -nom_x[15] + true_x[15];
   out_2353731551988490729[16] = -nom_x[16] + true_x[16];
   out_2353731551988490729[17] = -nom_x[17] + true_x[17];
}
void H_mod_fun(double *state, double *out_2286920919571249716) {
   out_2286920919571249716[0] = 1.0;
   out_2286920919571249716[1] = 0.0;
   out_2286920919571249716[2] = 0.0;
   out_2286920919571249716[3] = 0.0;
   out_2286920919571249716[4] = 0.0;
   out_2286920919571249716[5] = 0.0;
   out_2286920919571249716[6] = 0.0;
   out_2286920919571249716[7] = 0.0;
   out_2286920919571249716[8] = 0.0;
   out_2286920919571249716[9] = 0.0;
   out_2286920919571249716[10] = 0.0;
   out_2286920919571249716[11] = 0.0;
   out_2286920919571249716[12] = 0.0;
   out_2286920919571249716[13] = 0.0;
   out_2286920919571249716[14] = 0.0;
   out_2286920919571249716[15] = 0.0;
   out_2286920919571249716[16] = 0.0;
   out_2286920919571249716[17] = 0.0;
   out_2286920919571249716[18] = 0.0;
   out_2286920919571249716[19] = 1.0;
   out_2286920919571249716[20] = 0.0;
   out_2286920919571249716[21] = 0.0;
   out_2286920919571249716[22] = 0.0;
   out_2286920919571249716[23] = 0.0;
   out_2286920919571249716[24] = 0.0;
   out_2286920919571249716[25] = 0.0;
   out_2286920919571249716[26] = 0.0;
   out_2286920919571249716[27] = 0.0;
   out_2286920919571249716[28] = 0.0;
   out_2286920919571249716[29] = 0.0;
   out_2286920919571249716[30] = 0.0;
   out_2286920919571249716[31] = 0.0;
   out_2286920919571249716[32] = 0.0;
   out_2286920919571249716[33] = 0.0;
   out_2286920919571249716[34] = 0.0;
   out_2286920919571249716[35] = 0.0;
   out_2286920919571249716[36] = 0.0;
   out_2286920919571249716[37] = 0.0;
   out_2286920919571249716[38] = 1.0;
   out_2286920919571249716[39] = 0.0;
   out_2286920919571249716[40] = 0.0;
   out_2286920919571249716[41] = 0.0;
   out_2286920919571249716[42] = 0.0;
   out_2286920919571249716[43] = 0.0;
   out_2286920919571249716[44] = 0.0;
   out_2286920919571249716[45] = 0.0;
   out_2286920919571249716[46] = 0.0;
   out_2286920919571249716[47] = 0.0;
   out_2286920919571249716[48] = 0.0;
   out_2286920919571249716[49] = 0.0;
   out_2286920919571249716[50] = 0.0;
   out_2286920919571249716[51] = 0.0;
   out_2286920919571249716[52] = 0.0;
   out_2286920919571249716[53] = 0.0;
   out_2286920919571249716[54] = 0.0;
   out_2286920919571249716[55] = 0.0;
   out_2286920919571249716[56] = 0.0;
   out_2286920919571249716[57] = 1.0;
   out_2286920919571249716[58] = 0.0;
   out_2286920919571249716[59] = 0.0;
   out_2286920919571249716[60] = 0.0;
   out_2286920919571249716[61] = 0.0;
   out_2286920919571249716[62] = 0.0;
   out_2286920919571249716[63] = 0.0;
   out_2286920919571249716[64] = 0.0;
   out_2286920919571249716[65] = 0.0;
   out_2286920919571249716[66] = 0.0;
   out_2286920919571249716[67] = 0.0;
   out_2286920919571249716[68] = 0.0;
   out_2286920919571249716[69] = 0.0;
   out_2286920919571249716[70] = 0.0;
   out_2286920919571249716[71] = 0.0;
   out_2286920919571249716[72] = 0.0;
   out_2286920919571249716[73] = 0.0;
   out_2286920919571249716[74] = 0.0;
   out_2286920919571249716[75] = 0.0;
   out_2286920919571249716[76] = 1.0;
   out_2286920919571249716[77] = 0.0;
   out_2286920919571249716[78] = 0.0;
   out_2286920919571249716[79] = 0.0;
   out_2286920919571249716[80] = 0.0;
   out_2286920919571249716[81] = 0.0;
   out_2286920919571249716[82] = 0.0;
   out_2286920919571249716[83] = 0.0;
   out_2286920919571249716[84] = 0.0;
   out_2286920919571249716[85] = 0.0;
   out_2286920919571249716[86] = 0.0;
   out_2286920919571249716[87] = 0.0;
   out_2286920919571249716[88] = 0.0;
   out_2286920919571249716[89] = 0.0;
   out_2286920919571249716[90] = 0.0;
   out_2286920919571249716[91] = 0.0;
   out_2286920919571249716[92] = 0.0;
   out_2286920919571249716[93] = 0.0;
   out_2286920919571249716[94] = 0.0;
   out_2286920919571249716[95] = 1.0;
   out_2286920919571249716[96] = 0.0;
   out_2286920919571249716[97] = 0.0;
   out_2286920919571249716[98] = 0.0;
   out_2286920919571249716[99] = 0.0;
   out_2286920919571249716[100] = 0.0;
   out_2286920919571249716[101] = 0.0;
   out_2286920919571249716[102] = 0.0;
   out_2286920919571249716[103] = 0.0;
   out_2286920919571249716[104] = 0.0;
   out_2286920919571249716[105] = 0.0;
   out_2286920919571249716[106] = 0.0;
   out_2286920919571249716[107] = 0.0;
   out_2286920919571249716[108] = 0.0;
   out_2286920919571249716[109] = 0.0;
   out_2286920919571249716[110] = 0.0;
   out_2286920919571249716[111] = 0.0;
   out_2286920919571249716[112] = 0.0;
   out_2286920919571249716[113] = 0.0;
   out_2286920919571249716[114] = 1.0;
   out_2286920919571249716[115] = 0.0;
   out_2286920919571249716[116] = 0.0;
   out_2286920919571249716[117] = 0.0;
   out_2286920919571249716[118] = 0.0;
   out_2286920919571249716[119] = 0.0;
   out_2286920919571249716[120] = 0.0;
   out_2286920919571249716[121] = 0.0;
   out_2286920919571249716[122] = 0.0;
   out_2286920919571249716[123] = 0.0;
   out_2286920919571249716[124] = 0.0;
   out_2286920919571249716[125] = 0.0;
   out_2286920919571249716[126] = 0.0;
   out_2286920919571249716[127] = 0.0;
   out_2286920919571249716[128] = 0.0;
   out_2286920919571249716[129] = 0.0;
   out_2286920919571249716[130] = 0.0;
   out_2286920919571249716[131] = 0.0;
   out_2286920919571249716[132] = 0.0;
   out_2286920919571249716[133] = 1.0;
   out_2286920919571249716[134] = 0.0;
   out_2286920919571249716[135] = 0.0;
   out_2286920919571249716[136] = 0.0;
   out_2286920919571249716[137] = 0.0;
   out_2286920919571249716[138] = 0.0;
   out_2286920919571249716[139] = 0.0;
   out_2286920919571249716[140] = 0.0;
   out_2286920919571249716[141] = 0.0;
   out_2286920919571249716[142] = 0.0;
   out_2286920919571249716[143] = 0.0;
   out_2286920919571249716[144] = 0.0;
   out_2286920919571249716[145] = 0.0;
   out_2286920919571249716[146] = 0.0;
   out_2286920919571249716[147] = 0.0;
   out_2286920919571249716[148] = 0.0;
   out_2286920919571249716[149] = 0.0;
   out_2286920919571249716[150] = 0.0;
   out_2286920919571249716[151] = 0.0;
   out_2286920919571249716[152] = 1.0;
   out_2286920919571249716[153] = 0.0;
   out_2286920919571249716[154] = 0.0;
   out_2286920919571249716[155] = 0.0;
   out_2286920919571249716[156] = 0.0;
   out_2286920919571249716[157] = 0.0;
   out_2286920919571249716[158] = 0.0;
   out_2286920919571249716[159] = 0.0;
   out_2286920919571249716[160] = 0.0;
   out_2286920919571249716[161] = 0.0;
   out_2286920919571249716[162] = 0.0;
   out_2286920919571249716[163] = 0.0;
   out_2286920919571249716[164] = 0.0;
   out_2286920919571249716[165] = 0.0;
   out_2286920919571249716[166] = 0.0;
   out_2286920919571249716[167] = 0.0;
   out_2286920919571249716[168] = 0.0;
   out_2286920919571249716[169] = 0.0;
   out_2286920919571249716[170] = 0.0;
   out_2286920919571249716[171] = 1.0;
   out_2286920919571249716[172] = 0.0;
   out_2286920919571249716[173] = 0.0;
   out_2286920919571249716[174] = 0.0;
   out_2286920919571249716[175] = 0.0;
   out_2286920919571249716[176] = 0.0;
   out_2286920919571249716[177] = 0.0;
   out_2286920919571249716[178] = 0.0;
   out_2286920919571249716[179] = 0.0;
   out_2286920919571249716[180] = 0.0;
   out_2286920919571249716[181] = 0.0;
   out_2286920919571249716[182] = 0.0;
   out_2286920919571249716[183] = 0.0;
   out_2286920919571249716[184] = 0.0;
   out_2286920919571249716[185] = 0.0;
   out_2286920919571249716[186] = 0.0;
   out_2286920919571249716[187] = 0.0;
   out_2286920919571249716[188] = 0.0;
   out_2286920919571249716[189] = 0.0;
   out_2286920919571249716[190] = 1.0;
   out_2286920919571249716[191] = 0.0;
   out_2286920919571249716[192] = 0.0;
   out_2286920919571249716[193] = 0.0;
   out_2286920919571249716[194] = 0.0;
   out_2286920919571249716[195] = 0.0;
   out_2286920919571249716[196] = 0.0;
   out_2286920919571249716[197] = 0.0;
   out_2286920919571249716[198] = 0.0;
   out_2286920919571249716[199] = 0.0;
   out_2286920919571249716[200] = 0.0;
   out_2286920919571249716[201] = 0.0;
   out_2286920919571249716[202] = 0.0;
   out_2286920919571249716[203] = 0.0;
   out_2286920919571249716[204] = 0.0;
   out_2286920919571249716[205] = 0.0;
   out_2286920919571249716[206] = 0.0;
   out_2286920919571249716[207] = 0.0;
   out_2286920919571249716[208] = 0.0;
   out_2286920919571249716[209] = 1.0;
   out_2286920919571249716[210] = 0.0;
   out_2286920919571249716[211] = 0.0;
   out_2286920919571249716[212] = 0.0;
   out_2286920919571249716[213] = 0.0;
   out_2286920919571249716[214] = 0.0;
   out_2286920919571249716[215] = 0.0;
   out_2286920919571249716[216] = 0.0;
   out_2286920919571249716[217] = 0.0;
   out_2286920919571249716[218] = 0.0;
   out_2286920919571249716[219] = 0.0;
   out_2286920919571249716[220] = 0.0;
   out_2286920919571249716[221] = 0.0;
   out_2286920919571249716[222] = 0.0;
   out_2286920919571249716[223] = 0.0;
   out_2286920919571249716[224] = 0.0;
   out_2286920919571249716[225] = 0.0;
   out_2286920919571249716[226] = 0.0;
   out_2286920919571249716[227] = 0.0;
   out_2286920919571249716[228] = 1.0;
   out_2286920919571249716[229] = 0.0;
   out_2286920919571249716[230] = 0.0;
   out_2286920919571249716[231] = 0.0;
   out_2286920919571249716[232] = 0.0;
   out_2286920919571249716[233] = 0.0;
   out_2286920919571249716[234] = 0.0;
   out_2286920919571249716[235] = 0.0;
   out_2286920919571249716[236] = 0.0;
   out_2286920919571249716[237] = 0.0;
   out_2286920919571249716[238] = 0.0;
   out_2286920919571249716[239] = 0.0;
   out_2286920919571249716[240] = 0.0;
   out_2286920919571249716[241] = 0.0;
   out_2286920919571249716[242] = 0.0;
   out_2286920919571249716[243] = 0.0;
   out_2286920919571249716[244] = 0.0;
   out_2286920919571249716[245] = 0.0;
   out_2286920919571249716[246] = 0.0;
   out_2286920919571249716[247] = 1.0;
   out_2286920919571249716[248] = 0.0;
   out_2286920919571249716[249] = 0.0;
   out_2286920919571249716[250] = 0.0;
   out_2286920919571249716[251] = 0.0;
   out_2286920919571249716[252] = 0.0;
   out_2286920919571249716[253] = 0.0;
   out_2286920919571249716[254] = 0.0;
   out_2286920919571249716[255] = 0.0;
   out_2286920919571249716[256] = 0.0;
   out_2286920919571249716[257] = 0.0;
   out_2286920919571249716[258] = 0.0;
   out_2286920919571249716[259] = 0.0;
   out_2286920919571249716[260] = 0.0;
   out_2286920919571249716[261] = 0.0;
   out_2286920919571249716[262] = 0.0;
   out_2286920919571249716[263] = 0.0;
   out_2286920919571249716[264] = 0.0;
   out_2286920919571249716[265] = 0.0;
   out_2286920919571249716[266] = 1.0;
   out_2286920919571249716[267] = 0.0;
   out_2286920919571249716[268] = 0.0;
   out_2286920919571249716[269] = 0.0;
   out_2286920919571249716[270] = 0.0;
   out_2286920919571249716[271] = 0.0;
   out_2286920919571249716[272] = 0.0;
   out_2286920919571249716[273] = 0.0;
   out_2286920919571249716[274] = 0.0;
   out_2286920919571249716[275] = 0.0;
   out_2286920919571249716[276] = 0.0;
   out_2286920919571249716[277] = 0.0;
   out_2286920919571249716[278] = 0.0;
   out_2286920919571249716[279] = 0.0;
   out_2286920919571249716[280] = 0.0;
   out_2286920919571249716[281] = 0.0;
   out_2286920919571249716[282] = 0.0;
   out_2286920919571249716[283] = 0.0;
   out_2286920919571249716[284] = 0.0;
   out_2286920919571249716[285] = 1.0;
   out_2286920919571249716[286] = 0.0;
   out_2286920919571249716[287] = 0.0;
   out_2286920919571249716[288] = 0.0;
   out_2286920919571249716[289] = 0.0;
   out_2286920919571249716[290] = 0.0;
   out_2286920919571249716[291] = 0.0;
   out_2286920919571249716[292] = 0.0;
   out_2286920919571249716[293] = 0.0;
   out_2286920919571249716[294] = 0.0;
   out_2286920919571249716[295] = 0.0;
   out_2286920919571249716[296] = 0.0;
   out_2286920919571249716[297] = 0.0;
   out_2286920919571249716[298] = 0.0;
   out_2286920919571249716[299] = 0.0;
   out_2286920919571249716[300] = 0.0;
   out_2286920919571249716[301] = 0.0;
   out_2286920919571249716[302] = 0.0;
   out_2286920919571249716[303] = 0.0;
   out_2286920919571249716[304] = 1.0;
   out_2286920919571249716[305] = 0.0;
   out_2286920919571249716[306] = 0.0;
   out_2286920919571249716[307] = 0.0;
   out_2286920919571249716[308] = 0.0;
   out_2286920919571249716[309] = 0.0;
   out_2286920919571249716[310] = 0.0;
   out_2286920919571249716[311] = 0.0;
   out_2286920919571249716[312] = 0.0;
   out_2286920919571249716[313] = 0.0;
   out_2286920919571249716[314] = 0.0;
   out_2286920919571249716[315] = 0.0;
   out_2286920919571249716[316] = 0.0;
   out_2286920919571249716[317] = 0.0;
   out_2286920919571249716[318] = 0.0;
   out_2286920919571249716[319] = 0.0;
   out_2286920919571249716[320] = 0.0;
   out_2286920919571249716[321] = 0.0;
   out_2286920919571249716[322] = 0.0;
   out_2286920919571249716[323] = 1.0;
}
void f_fun(double *state, double dt, double *out_6960165380111176162) {
   out_6960165380111176162[0] = atan2((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), -(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]));
   out_6960165380111176162[1] = asin(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]));
   out_6960165380111176162[2] = atan2(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), -(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]));
   out_6960165380111176162[3] = dt*state[12] + state[3];
   out_6960165380111176162[4] = dt*state[13] + state[4];
   out_6960165380111176162[5] = dt*state[14] + state[5];
   out_6960165380111176162[6] = state[6];
   out_6960165380111176162[7] = state[7];
   out_6960165380111176162[8] = state[8];
   out_6960165380111176162[9] = state[9];
   out_6960165380111176162[10] = state[10];
   out_6960165380111176162[11] = state[11];
   out_6960165380111176162[12] = state[12];
   out_6960165380111176162[13] = state[13];
   out_6960165380111176162[14] = state[14];
   out_6960165380111176162[15] = state[15];
   out_6960165380111176162[16] = state[16];
   out_6960165380111176162[17] = state[17];
}
void F_fun(double *state, double dt, double *out_7597661223804453426) {
   out_7597661223804453426[0] = ((-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*cos(state[0])*cos(state[1]) - sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*cos(state[0])*cos(state[1]) - sin(dt*state[6])*sin(state[0])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7597661223804453426[1] = ((-sin(dt*state[6])*sin(dt*state[8]) - sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*cos(state[1]) - (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*sin(state[1]) - sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(state[0]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*sin(state[1]) + (-sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) + sin(dt*state[8])*cos(dt*state[6]))*cos(state[1]) - sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(state[0]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7597661223804453426[2] = 0;
   out_7597661223804453426[3] = 0;
   out_7597661223804453426[4] = 0;
   out_7597661223804453426[5] = 0;
   out_7597661223804453426[6] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(dt*cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) - dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7597661223804453426[7] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*sin(dt*state[7])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[6])*sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) - dt*sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[7])*cos(dt*state[6])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[8])*sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]) - dt*sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7597661223804453426[8] = ((dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((dt*sin(dt*state[6])*sin(dt*state[8]) + dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7597661223804453426[9] = 0;
   out_7597661223804453426[10] = 0;
   out_7597661223804453426[11] = 0;
   out_7597661223804453426[12] = 0;
   out_7597661223804453426[13] = 0;
   out_7597661223804453426[14] = 0;
   out_7597661223804453426[15] = 0;
   out_7597661223804453426[16] = 0;
   out_7597661223804453426[17] = 0;
   out_7597661223804453426[18] = (-sin(dt*state[7])*sin(state[0])*cos(state[1]) - sin(dt*state[8])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7597661223804453426[19] = (-sin(dt*state[7])*sin(state[1])*cos(state[0]) + sin(dt*state[8])*sin(state[0])*sin(state[1])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7597661223804453426[20] = 0;
   out_7597661223804453426[21] = 0;
   out_7597661223804453426[22] = 0;
   out_7597661223804453426[23] = 0;
   out_7597661223804453426[24] = 0;
   out_7597661223804453426[25] = (dt*sin(dt*state[7])*sin(dt*state[8])*sin(state[0])*cos(state[1]) - dt*sin(dt*state[7])*sin(state[1])*cos(dt*state[8]) + dt*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7597661223804453426[26] = (-dt*sin(dt*state[8])*sin(state[1])*cos(dt*state[7]) - dt*sin(state[0])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7597661223804453426[27] = 0;
   out_7597661223804453426[28] = 0;
   out_7597661223804453426[29] = 0;
   out_7597661223804453426[30] = 0;
   out_7597661223804453426[31] = 0;
   out_7597661223804453426[32] = 0;
   out_7597661223804453426[33] = 0;
   out_7597661223804453426[34] = 0;
   out_7597661223804453426[35] = 0;
   out_7597661223804453426[36] = ((sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7597661223804453426[37] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-sin(dt*state[7])*sin(state[2])*cos(state[0])*cos(state[1]) + sin(dt*state[8])*sin(state[0])*sin(state[2])*cos(dt*state[7])*cos(state[1]) - sin(state[1])*sin(state[2])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(-sin(dt*state[7])*cos(state[0])*cos(state[1])*cos(state[2]) + sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1])*cos(state[2]) - sin(state[1])*cos(dt*state[7])*cos(dt*state[8])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7597661223804453426[38] = ((-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (-sin(state[0])*sin(state[1])*sin(state[2]) - cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7597661223804453426[39] = 0;
   out_7597661223804453426[40] = 0;
   out_7597661223804453426[41] = 0;
   out_7597661223804453426[42] = 0;
   out_7597661223804453426[43] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(dt*(sin(state[0])*cos(state[2]) - sin(state[1])*sin(state[2])*cos(state[0]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*sin(state[2])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(dt*(-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7597661223804453426[44] = (dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*sin(state[2])*cos(dt*state[7])*cos(state[1]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + (dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[7])*cos(state[1])*cos(state[2]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7597661223804453426[45] = 0;
   out_7597661223804453426[46] = 0;
   out_7597661223804453426[47] = 0;
   out_7597661223804453426[48] = 0;
   out_7597661223804453426[49] = 0;
   out_7597661223804453426[50] = 0;
   out_7597661223804453426[51] = 0;
   out_7597661223804453426[52] = 0;
   out_7597661223804453426[53] = 0;
   out_7597661223804453426[54] = 0;
   out_7597661223804453426[55] = 0;
   out_7597661223804453426[56] = 0;
   out_7597661223804453426[57] = 1;
   out_7597661223804453426[58] = 0;
   out_7597661223804453426[59] = 0;
   out_7597661223804453426[60] = 0;
   out_7597661223804453426[61] = 0;
   out_7597661223804453426[62] = 0;
   out_7597661223804453426[63] = 0;
   out_7597661223804453426[64] = 0;
   out_7597661223804453426[65] = 0;
   out_7597661223804453426[66] = dt;
   out_7597661223804453426[67] = 0;
   out_7597661223804453426[68] = 0;
   out_7597661223804453426[69] = 0;
   out_7597661223804453426[70] = 0;
   out_7597661223804453426[71] = 0;
   out_7597661223804453426[72] = 0;
   out_7597661223804453426[73] = 0;
   out_7597661223804453426[74] = 0;
   out_7597661223804453426[75] = 0;
   out_7597661223804453426[76] = 1;
   out_7597661223804453426[77] = 0;
   out_7597661223804453426[78] = 0;
   out_7597661223804453426[79] = 0;
   out_7597661223804453426[80] = 0;
   out_7597661223804453426[81] = 0;
   out_7597661223804453426[82] = 0;
   out_7597661223804453426[83] = 0;
   out_7597661223804453426[84] = 0;
   out_7597661223804453426[85] = dt;
   out_7597661223804453426[86] = 0;
   out_7597661223804453426[87] = 0;
   out_7597661223804453426[88] = 0;
   out_7597661223804453426[89] = 0;
   out_7597661223804453426[90] = 0;
   out_7597661223804453426[91] = 0;
   out_7597661223804453426[92] = 0;
   out_7597661223804453426[93] = 0;
   out_7597661223804453426[94] = 0;
   out_7597661223804453426[95] = 1;
   out_7597661223804453426[96] = 0;
   out_7597661223804453426[97] = 0;
   out_7597661223804453426[98] = 0;
   out_7597661223804453426[99] = 0;
   out_7597661223804453426[100] = 0;
   out_7597661223804453426[101] = 0;
   out_7597661223804453426[102] = 0;
   out_7597661223804453426[103] = 0;
   out_7597661223804453426[104] = dt;
   out_7597661223804453426[105] = 0;
   out_7597661223804453426[106] = 0;
   out_7597661223804453426[107] = 0;
   out_7597661223804453426[108] = 0;
   out_7597661223804453426[109] = 0;
   out_7597661223804453426[110] = 0;
   out_7597661223804453426[111] = 0;
   out_7597661223804453426[112] = 0;
   out_7597661223804453426[113] = 0;
   out_7597661223804453426[114] = 1;
   out_7597661223804453426[115] = 0;
   out_7597661223804453426[116] = 0;
   out_7597661223804453426[117] = 0;
   out_7597661223804453426[118] = 0;
   out_7597661223804453426[119] = 0;
   out_7597661223804453426[120] = 0;
   out_7597661223804453426[121] = 0;
   out_7597661223804453426[122] = 0;
   out_7597661223804453426[123] = 0;
   out_7597661223804453426[124] = 0;
   out_7597661223804453426[125] = 0;
   out_7597661223804453426[126] = 0;
   out_7597661223804453426[127] = 0;
   out_7597661223804453426[128] = 0;
   out_7597661223804453426[129] = 0;
   out_7597661223804453426[130] = 0;
   out_7597661223804453426[131] = 0;
   out_7597661223804453426[132] = 0;
   out_7597661223804453426[133] = 1;
   out_7597661223804453426[134] = 0;
   out_7597661223804453426[135] = 0;
   out_7597661223804453426[136] = 0;
   out_7597661223804453426[137] = 0;
   out_7597661223804453426[138] = 0;
   out_7597661223804453426[139] = 0;
   out_7597661223804453426[140] = 0;
   out_7597661223804453426[141] = 0;
   out_7597661223804453426[142] = 0;
   out_7597661223804453426[143] = 0;
   out_7597661223804453426[144] = 0;
   out_7597661223804453426[145] = 0;
   out_7597661223804453426[146] = 0;
   out_7597661223804453426[147] = 0;
   out_7597661223804453426[148] = 0;
   out_7597661223804453426[149] = 0;
   out_7597661223804453426[150] = 0;
   out_7597661223804453426[151] = 0;
   out_7597661223804453426[152] = 1;
   out_7597661223804453426[153] = 0;
   out_7597661223804453426[154] = 0;
   out_7597661223804453426[155] = 0;
   out_7597661223804453426[156] = 0;
   out_7597661223804453426[157] = 0;
   out_7597661223804453426[158] = 0;
   out_7597661223804453426[159] = 0;
   out_7597661223804453426[160] = 0;
   out_7597661223804453426[161] = 0;
   out_7597661223804453426[162] = 0;
   out_7597661223804453426[163] = 0;
   out_7597661223804453426[164] = 0;
   out_7597661223804453426[165] = 0;
   out_7597661223804453426[166] = 0;
   out_7597661223804453426[167] = 0;
   out_7597661223804453426[168] = 0;
   out_7597661223804453426[169] = 0;
   out_7597661223804453426[170] = 0;
   out_7597661223804453426[171] = 1;
   out_7597661223804453426[172] = 0;
   out_7597661223804453426[173] = 0;
   out_7597661223804453426[174] = 0;
   out_7597661223804453426[175] = 0;
   out_7597661223804453426[176] = 0;
   out_7597661223804453426[177] = 0;
   out_7597661223804453426[178] = 0;
   out_7597661223804453426[179] = 0;
   out_7597661223804453426[180] = 0;
   out_7597661223804453426[181] = 0;
   out_7597661223804453426[182] = 0;
   out_7597661223804453426[183] = 0;
   out_7597661223804453426[184] = 0;
   out_7597661223804453426[185] = 0;
   out_7597661223804453426[186] = 0;
   out_7597661223804453426[187] = 0;
   out_7597661223804453426[188] = 0;
   out_7597661223804453426[189] = 0;
   out_7597661223804453426[190] = 1;
   out_7597661223804453426[191] = 0;
   out_7597661223804453426[192] = 0;
   out_7597661223804453426[193] = 0;
   out_7597661223804453426[194] = 0;
   out_7597661223804453426[195] = 0;
   out_7597661223804453426[196] = 0;
   out_7597661223804453426[197] = 0;
   out_7597661223804453426[198] = 0;
   out_7597661223804453426[199] = 0;
   out_7597661223804453426[200] = 0;
   out_7597661223804453426[201] = 0;
   out_7597661223804453426[202] = 0;
   out_7597661223804453426[203] = 0;
   out_7597661223804453426[204] = 0;
   out_7597661223804453426[205] = 0;
   out_7597661223804453426[206] = 0;
   out_7597661223804453426[207] = 0;
   out_7597661223804453426[208] = 0;
   out_7597661223804453426[209] = 1;
   out_7597661223804453426[210] = 0;
   out_7597661223804453426[211] = 0;
   out_7597661223804453426[212] = 0;
   out_7597661223804453426[213] = 0;
   out_7597661223804453426[214] = 0;
   out_7597661223804453426[215] = 0;
   out_7597661223804453426[216] = 0;
   out_7597661223804453426[217] = 0;
   out_7597661223804453426[218] = 0;
   out_7597661223804453426[219] = 0;
   out_7597661223804453426[220] = 0;
   out_7597661223804453426[221] = 0;
   out_7597661223804453426[222] = 0;
   out_7597661223804453426[223] = 0;
   out_7597661223804453426[224] = 0;
   out_7597661223804453426[225] = 0;
   out_7597661223804453426[226] = 0;
   out_7597661223804453426[227] = 0;
   out_7597661223804453426[228] = 1;
   out_7597661223804453426[229] = 0;
   out_7597661223804453426[230] = 0;
   out_7597661223804453426[231] = 0;
   out_7597661223804453426[232] = 0;
   out_7597661223804453426[233] = 0;
   out_7597661223804453426[234] = 0;
   out_7597661223804453426[235] = 0;
   out_7597661223804453426[236] = 0;
   out_7597661223804453426[237] = 0;
   out_7597661223804453426[238] = 0;
   out_7597661223804453426[239] = 0;
   out_7597661223804453426[240] = 0;
   out_7597661223804453426[241] = 0;
   out_7597661223804453426[242] = 0;
   out_7597661223804453426[243] = 0;
   out_7597661223804453426[244] = 0;
   out_7597661223804453426[245] = 0;
   out_7597661223804453426[246] = 0;
   out_7597661223804453426[247] = 1;
   out_7597661223804453426[248] = 0;
   out_7597661223804453426[249] = 0;
   out_7597661223804453426[250] = 0;
   out_7597661223804453426[251] = 0;
   out_7597661223804453426[252] = 0;
   out_7597661223804453426[253] = 0;
   out_7597661223804453426[254] = 0;
   out_7597661223804453426[255] = 0;
   out_7597661223804453426[256] = 0;
   out_7597661223804453426[257] = 0;
   out_7597661223804453426[258] = 0;
   out_7597661223804453426[259] = 0;
   out_7597661223804453426[260] = 0;
   out_7597661223804453426[261] = 0;
   out_7597661223804453426[262] = 0;
   out_7597661223804453426[263] = 0;
   out_7597661223804453426[264] = 0;
   out_7597661223804453426[265] = 0;
   out_7597661223804453426[266] = 1;
   out_7597661223804453426[267] = 0;
   out_7597661223804453426[268] = 0;
   out_7597661223804453426[269] = 0;
   out_7597661223804453426[270] = 0;
   out_7597661223804453426[271] = 0;
   out_7597661223804453426[272] = 0;
   out_7597661223804453426[273] = 0;
   out_7597661223804453426[274] = 0;
   out_7597661223804453426[275] = 0;
   out_7597661223804453426[276] = 0;
   out_7597661223804453426[277] = 0;
   out_7597661223804453426[278] = 0;
   out_7597661223804453426[279] = 0;
   out_7597661223804453426[280] = 0;
   out_7597661223804453426[281] = 0;
   out_7597661223804453426[282] = 0;
   out_7597661223804453426[283] = 0;
   out_7597661223804453426[284] = 0;
   out_7597661223804453426[285] = 1;
   out_7597661223804453426[286] = 0;
   out_7597661223804453426[287] = 0;
   out_7597661223804453426[288] = 0;
   out_7597661223804453426[289] = 0;
   out_7597661223804453426[290] = 0;
   out_7597661223804453426[291] = 0;
   out_7597661223804453426[292] = 0;
   out_7597661223804453426[293] = 0;
   out_7597661223804453426[294] = 0;
   out_7597661223804453426[295] = 0;
   out_7597661223804453426[296] = 0;
   out_7597661223804453426[297] = 0;
   out_7597661223804453426[298] = 0;
   out_7597661223804453426[299] = 0;
   out_7597661223804453426[300] = 0;
   out_7597661223804453426[301] = 0;
   out_7597661223804453426[302] = 0;
   out_7597661223804453426[303] = 0;
   out_7597661223804453426[304] = 1;
   out_7597661223804453426[305] = 0;
   out_7597661223804453426[306] = 0;
   out_7597661223804453426[307] = 0;
   out_7597661223804453426[308] = 0;
   out_7597661223804453426[309] = 0;
   out_7597661223804453426[310] = 0;
   out_7597661223804453426[311] = 0;
   out_7597661223804453426[312] = 0;
   out_7597661223804453426[313] = 0;
   out_7597661223804453426[314] = 0;
   out_7597661223804453426[315] = 0;
   out_7597661223804453426[316] = 0;
   out_7597661223804453426[317] = 0;
   out_7597661223804453426[318] = 0;
   out_7597661223804453426[319] = 0;
   out_7597661223804453426[320] = 0;
   out_7597661223804453426[321] = 0;
   out_7597661223804453426[322] = 0;
   out_7597661223804453426[323] = 1;
}
void h_4(double *state, double *unused, double *out_217350653031838510) {
   out_217350653031838510[0] = state[6] + state[9];
   out_217350653031838510[1] = state[7] + state[10];
   out_217350653031838510[2] = state[8] + state[11];
}
void H_4(double *state, double *unused, double *out_2865597465467831019) {
   out_2865597465467831019[0] = 0;
   out_2865597465467831019[1] = 0;
   out_2865597465467831019[2] = 0;
   out_2865597465467831019[3] = 0;
   out_2865597465467831019[4] = 0;
   out_2865597465467831019[5] = 0;
   out_2865597465467831019[6] = 1;
   out_2865597465467831019[7] = 0;
   out_2865597465467831019[8] = 0;
   out_2865597465467831019[9] = 1;
   out_2865597465467831019[10] = 0;
   out_2865597465467831019[11] = 0;
   out_2865597465467831019[12] = 0;
   out_2865597465467831019[13] = 0;
   out_2865597465467831019[14] = 0;
   out_2865597465467831019[15] = 0;
   out_2865597465467831019[16] = 0;
   out_2865597465467831019[17] = 0;
   out_2865597465467831019[18] = 0;
   out_2865597465467831019[19] = 0;
   out_2865597465467831019[20] = 0;
   out_2865597465467831019[21] = 0;
   out_2865597465467831019[22] = 0;
   out_2865597465467831019[23] = 0;
   out_2865597465467831019[24] = 0;
   out_2865597465467831019[25] = 1;
   out_2865597465467831019[26] = 0;
   out_2865597465467831019[27] = 0;
   out_2865597465467831019[28] = 1;
   out_2865597465467831019[29] = 0;
   out_2865597465467831019[30] = 0;
   out_2865597465467831019[31] = 0;
   out_2865597465467831019[32] = 0;
   out_2865597465467831019[33] = 0;
   out_2865597465467831019[34] = 0;
   out_2865597465467831019[35] = 0;
   out_2865597465467831019[36] = 0;
   out_2865597465467831019[37] = 0;
   out_2865597465467831019[38] = 0;
   out_2865597465467831019[39] = 0;
   out_2865597465467831019[40] = 0;
   out_2865597465467831019[41] = 0;
   out_2865597465467831019[42] = 0;
   out_2865597465467831019[43] = 0;
   out_2865597465467831019[44] = 1;
   out_2865597465467831019[45] = 0;
   out_2865597465467831019[46] = 0;
   out_2865597465467831019[47] = 1;
   out_2865597465467831019[48] = 0;
   out_2865597465467831019[49] = 0;
   out_2865597465467831019[50] = 0;
   out_2865597465467831019[51] = 0;
   out_2865597465467831019[52] = 0;
   out_2865597465467831019[53] = 0;
}
void h_10(double *state, double *unused, double *out_6943943676865957100) {
   out_6943943676865957100[0] = 9.8100000000000005*sin(state[1]) - state[4]*state[8] + state[5]*state[7] + state[12] + state[15];
   out_6943943676865957100[1] = -9.8100000000000005*sin(state[0])*cos(state[1]) + state[3]*state[8] - state[5]*state[6] + state[13] + state[16];
   out_6943943676865957100[2] = -9.8100000000000005*cos(state[0])*cos(state[1]) - state[3]*state[7] + state[4]*state[6] + state[14] + state[17];
}
void H_10(double *state, double *unused, double *out_3758248225706097194) {
   out_3758248225706097194[0] = 0;
   out_3758248225706097194[1] = 9.8100000000000005*cos(state[1]);
   out_3758248225706097194[2] = 0;
   out_3758248225706097194[3] = 0;
   out_3758248225706097194[4] = -state[8];
   out_3758248225706097194[5] = state[7];
   out_3758248225706097194[6] = 0;
   out_3758248225706097194[7] = state[5];
   out_3758248225706097194[8] = -state[4];
   out_3758248225706097194[9] = 0;
   out_3758248225706097194[10] = 0;
   out_3758248225706097194[11] = 0;
   out_3758248225706097194[12] = 1;
   out_3758248225706097194[13] = 0;
   out_3758248225706097194[14] = 0;
   out_3758248225706097194[15] = 1;
   out_3758248225706097194[16] = 0;
   out_3758248225706097194[17] = 0;
   out_3758248225706097194[18] = -9.8100000000000005*cos(state[0])*cos(state[1]);
   out_3758248225706097194[19] = 9.8100000000000005*sin(state[0])*sin(state[1]);
   out_3758248225706097194[20] = 0;
   out_3758248225706097194[21] = state[8];
   out_3758248225706097194[22] = 0;
   out_3758248225706097194[23] = -state[6];
   out_3758248225706097194[24] = -state[5];
   out_3758248225706097194[25] = 0;
   out_3758248225706097194[26] = state[3];
   out_3758248225706097194[27] = 0;
   out_3758248225706097194[28] = 0;
   out_3758248225706097194[29] = 0;
   out_3758248225706097194[30] = 0;
   out_3758248225706097194[31] = 1;
   out_3758248225706097194[32] = 0;
   out_3758248225706097194[33] = 0;
   out_3758248225706097194[34] = 1;
   out_3758248225706097194[35] = 0;
   out_3758248225706097194[36] = 9.8100000000000005*sin(state[0])*cos(state[1]);
   out_3758248225706097194[37] = 9.8100000000000005*sin(state[1])*cos(state[0]);
   out_3758248225706097194[38] = 0;
   out_3758248225706097194[39] = -state[7];
   out_3758248225706097194[40] = state[6];
   out_3758248225706097194[41] = 0;
   out_3758248225706097194[42] = state[4];
   out_3758248225706097194[43] = -state[3];
   out_3758248225706097194[44] = 0;
   out_3758248225706097194[45] = 0;
   out_3758248225706097194[46] = 0;
   out_3758248225706097194[47] = 0;
   out_3758248225706097194[48] = 0;
   out_3758248225706097194[49] = 0;
   out_3758248225706097194[50] = 1;
   out_3758248225706097194[51] = 0;
   out_3758248225706097194[52] = 0;
   out_3758248225706097194[53] = 1;
}
void h_13(double *state, double *unused, double *out_6008083182257315752) {
   out_6008083182257315752[0] = state[3];
   out_6008083182257315752[1] = state[4];
   out_6008083182257315752[2] = state[5];
}
void H_13(double *state, double *unused, double *out_968157997834693005) {
   out_968157997834693005[0] = 0;
   out_968157997834693005[1] = 0;
   out_968157997834693005[2] = 0;
   out_968157997834693005[3] = 1;
   out_968157997834693005[4] = 0;
   out_968157997834693005[5] = 0;
   out_968157997834693005[6] = 0;
   out_968157997834693005[7] = 0;
   out_968157997834693005[8] = 0;
   out_968157997834693005[9] = 0;
   out_968157997834693005[10] = 0;
   out_968157997834693005[11] = 0;
   out_968157997834693005[12] = 0;
   out_968157997834693005[13] = 0;
   out_968157997834693005[14] = 0;
   out_968157997834693005[15] = 0;
   out_968157997834693005[16] = 0;
   out_968157997834693005[17] = 0;
   out_968157997834693005[18] = 0;
   out_968157997834693005[19] = 0;
   out_968157997834693005[20] = 0;
   out_968157997834693005[21] = 0;
   out_968157997834693005[22] = 1;
   out_968157997834693005[23] = 0;
   out_968157997834693005[24] = 0;
   out_968157997834693005[25] = 0;
   out_968157997834693005[26] = 0;
   out_968157997834693005[27] = 0;
   out_968157997834693005[28] = 0;
   out_968157997834693005[29] = 0;
   out_968157997834693005[30] = 0;
   out_968157997834693005[31] = 0;
   out_968157997834693005[32] = 0;
   out_968157997834693005[33] = 0;
   out_968157997834693005[34] = 0;
   out_968157997834693005[35] = 0;
   out_968157997834693005[36] = 0;
   out_968157997834693005[37] = 0;
   out_968157997834693005[38] = 0;
   out_968157997834693005[39] = 0;
   out_968157997834693005[40] = 0;
   out_968157997834693005[41] = 1;
   out_968157997834693005[42] = 0;
   out_968157997834693005[43] = 0;
   out_968157997834693005[44] = 0;
   out_968157997834693005[45] = 0;
   out_968157997834693005[46] = 0;
   out_968157997834693005[47] = 0;
   out_968157997834693005[48] = 0;
   out_968157997834693005[49] = 0;
   out_968157997834693005[50] = 0;
   out_968157997834693005[51] = 0;
   out_968157997834693005[52] = 0;
   out_968157997834693005[53] = 0;
}
void h_14(double *state, double *unused, double *out_8345518667307223134) {
   out_8345518667307223134[0] = state[6];
   out_8345518667307223134[1] = state[7];
   out_8345518667307223134[2] = state[8];
}
void H_14(double *state, double *unused, double *out_217190966827541277) {
   out_217190966827541277[0] = 0;
   out_217190966827541277[1] = 0;
   out_217190966827541277[2] = 0;
   out_217190966827541277[3] = 0;
   out_217190966827541277[4] = 0;
   out_217190966827541277[5] = 0;
   out_217190966827541277[6] = 1;
   out_217190966827541277[7] = 0;
   out_217190966827541277[8] = 0;
   out_217190966827541277[9] = 0;
   out_217190966827541277[10] = 0;
   out_217190966827541277[11] = 0;
   out_217190966827541277[12] = 0;
   out_217190966827541277[13] = 0;
   out_217190966827541277[14] = 0;
   out_217190966827541277[15] = 0;
   out_217190966827541277[16] = 0;
   out_217190966827541277[17] = 0;
   out_217190966827541277[18] = 0;
   out_217190966827541277[19] = 0;
   out_217190966827541277[20] = 0;
   out_217190966827541277[21] = 0;
   out_217190966827541277[22] = 0;
   out_217190966827541277[23] = 0;
   out_217190966827541277[24] = 0;
   out_217190966827541277[25] = 1;
   out_217190966827541277[26] = 0;
   out_217190966827541277[27] = 0;
   out_217190966827541277[28] = 0;
   out_217190966827541277[29] = 0;
   out_217190966827541277[30] = 0;
   out_217190966827541277[31] = 0;
   out_217190966827541277[32] = 0;
   out_217190966827541277[33] = 0;
   out_217190966827541277[34] = 0;
   out_217190966827541277[35] = 0;
   out_217190966827541277[36] = 0;
   out_217190966827541277[37] = 0;
   out_217190966827541277[38] = 0;
   out_217190966827541277[39] = 0;
   out_217190966827541277[40] = 0;
   out_217190966827541277[41] = 0;
   out_217190966827541277[42] = 0;
   out_217190966827541277[43] = 0;
   out_217190966827541277[44] = 1;
   out_217190966827541277[45] = 0;
   out_217190966827541277[46] = 0;
   out_217190966827541277[47] = 0;
   out_217190966827541277[48] = 0;
   out_217190966827541277[49] = 0;
   out_217190966827541277[50] = 0;
   out_217190966827541277[51] = 0;
   out_217190966827541277[52] = 0;
   out_217190966827541277[53] = 0;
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
void pose_err_fun(double *nom_x, double *delta_x, double *out_1038938186934991825) {
  err_fun(nom_x, delta_x, out_1038938186934991825);
}
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_2353731551988490729) {
  inv_err_fun(nom_x, true_x, out_2353731551988490729);
}
void pose_H_mod_fun(double *state, double *out_2286920919571249716) {
  H_mod_fun(state, out_2286920919571249716);
}
void pose_f_fun(double *state, double dt, double *out_6960165380111176162) {
  f_fun(state,  dt, out_6960165380111176162);
}
void pose_F_fun(double *state, double dt, double *out_7597661223804453426) {
  F_fun(state,  dt, out_7597661223804453426);
}
void pose_h_4(double *state, double *unused, double *out_217350653031838510) {
  h_4(state, unused, out_217350653031838510);
}
void pose_H_4(double *state, double *unused, double *out_2865597465467831019) {
  H_4(state, unused, out_2865597465467831019);
}
void pose_h_10(double *state, double *unused, double *out_6943943676865957100) {
  h_10(state, unused, out_6943943676865957100);
}
void pose_H_10(double *state, double *unused, double *out_3758248225706097194) {
  H_10(state, unused, out_3758248225706097194);
}
void pose_h_13(double *state, double *unused, double *out_6008083182257315752) {
  h_13(state, unused, out_6008083182257315752);
}
void pose_H_13(double *state, double *unused, double *out_968157997834693005) {
  H_13(state, unused, out_968157997834693005);
}
void pose_h_14(double *state, double *unused, double *out_8345518667307223134) {
  h_14(state, unused, out_8345518667307223134);
}
void pose_H_14(double *state, double *unused, double *out_217190966827541277) {
  H_14(state, unused, out_217190966827541277);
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
