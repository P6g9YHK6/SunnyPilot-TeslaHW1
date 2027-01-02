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
void err_fun(double *nom_x, double *delta_x, double *out_3792414577302721046) {
   out_3792414577302721046[0] = delta_x[0] + nom_x[0];
   out_3792414577302721046[1] = delta_x[1] + nom_x[1];
   out_3792414577302721046[2] = delta_x[2] + nom_x[2];
   out_3792414577302721046[3] = delta_x[3] + nom_x[3];
   out_3792414577302721046[4] = delta_x[4] + nom_x[4];
   out_3792414577302721046[5] = delta_x[5] + nom_x[5];
   out_3792414577302721046[6] = delta_x[6] + nom_x[6];
   out_3792414577302721046[7] = delta_x[7] + nom_x[7];
   out_3792414577302721046[8] = delta_x[8] + nom_x[8];
   out_3792414577302721046[9] = delta_x[9] + nom_x[9];
   out_3792414577302721046[10] = delta_x[10] + nom_x[10];
   out_3792414577302721046[11] = delta_x[11] + nom_x[11];
   out_3792414577302721046[12] = delta_x[12] + nom_x[12];
   out_3792414577302721046[13] = delta_x[13] + nom_x[13];
   out_3792414577302721046[14] = delta_x[14] + nom_x[14];
   out_3792414577302721046[15] = delta_x[15] + nom_x[15];
   out_3792414577302721046[16] = delta_x[16] + nom_x[16];
   out_3792414577302721046[17] = delta_x[17] + nom_x[17];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_440650256314213582) {
   out_440650256314213582[0] = -nom_x[0] + true_x[0];
   out_440650256314213582[1] = -nom_x[1] + true_x[1];
   out_440650256314213582[2] = -nom_x[2] + true_x[2];
   out_440650256314213582[3] = -nom_x[3] + true_x[3];
   out_440650256314213582[4] = -nom_x[4] + true_x[4];
   out_440650256314213582[5] = -nom_x[5] + true_x[5];
   out_440650256314213582[6] = -nom_x[6] + true_x[6];
   out_440650256314213582[7] = -nom_x[7] + true_x[7];
   out_440650256314213582[8] = -nom_x[8] + true_x[8];
   out_440650256314213582[9] = -nom_x[9] + true_x[9];
   out_440650256314213582[10] = -nom_x[10] + true_x[10];
   out_440650256314213582[11] = -nom_x[11] + true_x[11];
   out_440650256314213582[12] = -nom_x[12] + true_x[12];
   out_440650256314213582[13] = -nom_x[13] + true_x[13];
   out_440650256314213582[14] = -nom_x[14] + true_x[14];
   out_440650256314213582[15] = -nom_x[15] + true_x[15];
   out_440650256314213582[16] = -nom_x[16] + true_x[16];
   out_440650256314213582[17] = -nom_x[17] + true_x[17];
}
void H_mod_fun(double *state, double *out_3675336190152080576) {
   out_3675336190152080576[0] = 1.0;
   out_3675336190152080576[1] = 0.0;
   out_3675336190152080576[2] = 0.0;
   out_3675336190152080576[3] = 0.0;
   out_3675336190152080576[4] = 0.0;
   out_3675336190152080576[5] = 0.0;
   out_3675336190152080576[6] = 0.0;
   out_3675336190152080576[7] = 0.0;
   out_3675336190152080576[8] = 0.0;
   out_3675336190152080576[9] = 0.0;
   out_3675336190152080576[10] = 0.0;
   out_3675336190152080576[11] = 0.0;
   out_3675336190152080576[12] = 0.0;
   out_3675336190152080576[13] = 0.0;
   out_3675336190152080576[14] = 0.0;
   out_3675336190152080576[15] = 0.0;
   out_3675336190152080576[16] = 0.0;
   out_3675336190152080576[17] = 0.0;
   out_3675336190152080576[18] = 0.0;
   out_3675336190152080576[19] = 1.0;
   out_3675336190152080576[20] = 0.0;
   out_3675336190152080576[21] = 0.0;
   out_3675336190152080576[22] = 0.0;
   out_3675336190152080576[23] = 0.0;
   out_3675336190152080576[24] = 0.0;
   out_3675336190152080576[25] = 0.0;
   out_3675336190152080576[26] = 0.0;
   out_3675336190152080576[27] = 0.0;
   out_3675336190152080576[28] = 0.0;
   out_3675336190152080576[29] = 0.0;
   out_3675336190152080576[30] = 0.0;
   out_3675336190152080576[31] = 0.0;
   out_3675336190152080576[32] = 0.0;
   out_3675336190152080576[33] = 0.0;
   out_3675336190152080576[34] = 0.0;
   out_3675336190152080576[35] = 0.0;
   out_3675336190152080576[36] = 0.0;
   out_3675336190152080576[37] = 0.0;
   out_3675336190152080576[38] = 1.0;
   out_3675336190152080576[39] = 0.0;
   out_3675336190152080576[40] = 0.0;
   out_3675336190152080576[41] = 0.0;
   out_3675336190152080576[42] = 0.0;
   out_3675336190152080576[43] = 0.0;
   out_3675336190152080576[44] = 0.0;
   out_3675336190152080576[45] = 0.0;
   out_3675336190152080576[46] = 0.0;
   out_3675336190152080576[47] = 0.0;
   out_3675336190152080576[48] = 0.0;
   out_3675336190152080576[49] = 0.0;
   out_3675336190152080576[50] = 0.0;
   out_3675336190152080576[51] = 0.0;
   out_3675336190152080576[52] = 0.0;
   out_3675336190152080576[53] = 0.0;
   out_3675336190152080576[54] = 0.0;
   out_3675336190152080576[55] = 0.0;
   out_3675336190152080576[56] = 0.0;
   out_3675336190152080576[57] = 1.0;
   out_3675336190152080576[58] = 0.0;
   out_3675336190152080576[59] = 0.0;
   out_3675336190152080576[60] = 0.0;
   out_3675336190152080576[61] = 0.0;
   out_3675336190152080576[62] = 0.0;
   out_3675336190152080576[63] = 0.0;
   out_3675336190152080576[64] = 0.0;
   out_3675336190152080576[65] = 0.0;
   out_3675336190152080576[66] = 0.0;
   out_3675336190152080576[67] = 0.0;
   out_3675336190152080576[68] = 0.0;
   out_3675336190152080576[69] = 0.0;
   out_3675336190152080576[70] = 0.0;
   out_3675336190152080576[71] = 0.0;
   out_3675336190152080576[72] = 0.0;
   out_3675336190152080576[73] = 0.0;
   out_3675336190152080576[74] = 0.0;
   out_3675336190152080576[75] = 0.0;
   out_3675336190152080576[76] = 1.0;
   out_3675336190152080576[77] = 0.0;
   out_3675336190152080576[78] = 0.0;
   out_3675336190152080576[79] = 0.0;
   out_3675336190152080576[80] = 0.0;
   out_3675336190152080576[81] = 0.0;
   out_3675336190152080576[82] = 0.0;
   out_3675336190152080576[83] = 0.0;
   out_3675336190152080576[84] = 0.0;
   out_3675336190152080576[85] = 0.0;
   out_3675336190152080576[86] = 0.0;
   out_3675336190152080576[87] = 0.0;
   out_3675336190152080576[88] = 0.0;
   out_3675336190152080576[89] = 0.0;
   out_3675336190152080576[90] = 0.0;
   out_3675336190152080576[91] = 0.0;
   out_3675336190152080576[92] = 0.0;
   out_3675336190152080576[93] = 0.0;
   out_3675336190152080576[94] = 0.0;
   out_3675336190152080576[95] = 1.0;
   out_3675336190152080576[96] = 0.0;
   out_3675336190152080576[97] = 0.0;
   out_3675336190152080576[98] = 0.0;
   out_3675336190152080576[99] = 0.0;
   out_3675336190152080576[100] = 0.0;
   out_3675336190152080576[101] = 0.0;
   out_3675336190152080576[102] = 0.0;
   out_3675336190152080576[103] = 0.0;
   out_3675336190152080576[104] = 0.0;
   out_3675336190152080576[105] = 0.0;
   out_3675336190152080576[106] = 0.0;
   out_3675336190152080576[107] = 0.0;
   out_3675336190152080576[108] = 0.0;
   out_3675336190152080576[109] = 0.0;
   out_3675336190152080576[110] = 0.0;
   out_3675336190152080576[111] = 0.0;
   out_3675336190152080576[112] = 0.0;
   out_3675336190152080576[113] = 0.0;
   out_3675336190152080576[114] = 1.0;
   out_3675336190152080576[115] = 0.0;
   out_3675336190152080576[116] = 0.0;
   out_3675336190152080576[117] = 0.0;
   out_3675336190152080576[118] = 0.0;
   out_3675336190152080576[119] = 0.0;
   out_3675336190152080576[120] = 0.0;
   out_3675336190152080576[121] = 0.0;
   out_3675336190152080576[122] = 0.0;
   out_3675336190152080576[123] = 0.0;
   out_3675336190152080576[124] = 0.0;
   out_3675336190152080576[125] = 0.0;
   out_3675336190152080576[126] = 0.0;
   out_3675336190152080576[127] = 0.0;
   out_3675336190152080576[128] = 0.0;
   out_3675336190152080576[129] = 0.0;
   out_3675336190152080576[130] = 0.0;
   out_3675336190152080576[131] = 0.0;
   out_3675336190152080576[132] = 0.0;
   out_3675336190152080576[133] = 1.0;
   out_3675336190152080576[134] = 0.0;
   out_3675336190152080576[135] = 0.0;
   out_3675336190152080576[136] = 0.0;
   out_3675336190152080576[137] = 0.0;
   out_3675336190152080576[138] = 0.0;
   out_3675336190152080576[139] = 0.0;
   out_3675336190152080576[140] = 0.0;
   out_3675336190152080576[141] = 0.0;
   out_3675336190152080576[142] = 0.0;
   out_3675336190152080576[143] = 0.0;
   out_3675336190152080576[144] = 0.0;
   out_3675336190152080576[145] = 0.0;
   out_3675336190152080576[146] = 0.0;
   out_3675336190152080576[147] = 0.0;
   out_3675336190152080576[148] = 0.0;
   out_3675336190152080576[149] = 0.0;
   out_3675336190152080576[150] = 0.0;
   out_3675336190152080576[151] = 0.0;
   out_3675336190152080576[152] = 1.0;
   out_3675336190152080576[153] = 0.0;
   out_3675336190152080576[154] = 0.0;
   out_3675336190152080576[155] = 0.0;
   out_3675336190152080576[156] = 0.0;
   out_3675336190152080576[157] = 0.0;
   out_3675336190152080576[158] = 0.0;
   out_3675336190152080576[159] = 0.0;
   out_3675336190152080576[160] = 0.0;
   out_3675336190152080576[161] = 0.0;
   out_3675336190152080576[162] = 0.0;
   out_3675336190152080576[163] = 0.0;
   out_3675336190152080576[164] = 0.0;
   out_3675336190152080576[165] = 0.0;
   out_3675336190152080576[166] = 0.0;
   out_3675336190152080576[167] = 0.0;
   out_3675336190152080576[168] = 0.0;
   out_3675336190152080576[169] = 0.0;
   out_3675336190152080576[170] = 0.0;
   out_3675336190152080576[171] = 1.0;
   out_3675336190152080576[172] = 0.0;
   out_3675336190152080576[173] = 0.0;
   out_3675336190152080576[174] = 0.0;
   out_3675336190152080576[175] = 0.0;
   out_3675336190152080576[176] = 0.0;
   out_3675336190152080576[177] = 0.0;
   out_3675336190152080576[178] = 0.0;
   out_3675336190152080576[179] = 0.0;
   out_3675336190152080576[180] = 0.0;
   out_3675336190152080576[181] = 0.0;
   out_3675336190152080576[182] = 0.0;
   out_3675336190152080576[183] = 0.0;
   out_3675336190152080576[184] = 0.0;
   out_3675336190152080576[185] = 0.0;
   out_3675336190152080576[186] = 0.0;
   out_3675336190152080576[187] = 0.0;
   out_3675336190152080576[188] = 0.0;
   out_3675336190152080576[189] = 0.0;
   out_3675336190152080576[190] = 1.0;
   out_3675336190152080576[191] = 0.0;
   out_3675336190152080576[192] = 0.0;
   out_3675336190152080576[193] = 0.0;
   out_3675336190152080576[194] = 0.0;
   out_3675336190152080576[195] = 0.0;
   out_3675336190152080576[196] = 0.0;
   out_3675336190152080576[197] = 0.0;
   out_3675336190152080576[198] = 0.0;
   out_3675336190152080576[199] = 0.0;
   out_3675336190152080576[200] = 0.0;
   out_3675336190152080576[201] = 0.0;
   out_3675336190152080576[202] = 0.0;
   out_3675336190152080576[203] = 0.0;
   out_3675336190152080576[204] = 0.0;
   out_3675336190152080576[205] = 0.0;
   out_3675336190152080576[206] = 0.0;
   out_3675336190152080576[207] = 0.0;
   out_3675336190152080576[208] = 0.0;
   out_3675336190152080576[209] = 1.0;
   out_3675336190152080576[210] = 0.0;
   out_3675336190152080576[211] = 0.0;
   out_3675336190152080576[212] = 0.0;
   out_3675336190152080576[213] = 0.0;
   out_3675336190152080576[214] = 0.0;
   out_3675336190152080576[215] = 0.0;
   out_3675336190152080576[216] = 0.0;
   out_3675336190152080576[217] = 0.0;
   out_3675336190152080576[218] = 0.0;
   out_3675336190152080576[219] = 0.0;
   out_3675336190152080576[220] = 0.0;
   out_3675336190152080576[221] = 0.0;
   out_3675336190152080576[222] = 0.0;
   out_3675336190152080576[223] = 0.0;
   out_3675336190152080576[224] = 0.0;
   out_3675336190152080576[225] = 0.0;
   out_3675336190152080576[226] = 0.0;
   out_3675336190152080576[227] = 0.0;
   out_3675336190152080576[228] = 1.0;
   out_3675336190152080576[229] = 0.0;
   out_3675336190152080576[230] = 0.0;
   out_3675336190152080576[231] = 0.0;
   out_3675336190152080576[232] = 0.0;
   out_3675336190152080576[233] = 0.0;
   out_3675336190152080576[234] = 0.0;
   out_3675336190152080576[235] = 0.0;
   out_3675336190152080576[236] = 0.0;
   out_3675336190152080576[237] = 0.0;
   out_3675336190152080576[238] = 0.0;
   out_3675336190152080576[239] = 0.0;
   out_3675336190152080576[240] = 0.0;
   out_3675336190152080576[241] = 0.0;
   out_3675336190152080576[242] = 0.0;
   out_3675336190152080576[243] = 0.0;
   out_3675336190152080576[244] = 0.0;
   out_3675336190152080576[245] = 0.0;
   out_3675336190152080576[246] = 0.0;
   out_3675336190152080576[247] = 1.0;
   out_3675336190152080576[248] = 0.0;
   out_3675336190152080576[249] = 0.0;
   out_3675336190152080576[250] = 0.0;
   out_3675336190152080576[251] = 0.0;
   out_3675336190152080576[252] = 0.0;
   out_3675336190152080576[253] = 0.0;
   out_3675336190152080576[254] = 0.0;
   out_3675336190152080576[255] = 0.0;
   out_3675336190152080576[256] = 0.0;
   out_3675336190152080576[257] = 0.0;
   out_3675336190152080576[258] = 0.0;
   out_3675336190152080576[259] = 0.0;
   out_3675336190152080576[260] = 0.0;
   out_3675336190152080576[261] = 0.0;
   out_3675336190152080576[262] = 0.0;
   out_3675336190152080576[263] = 0.0;
   out_3675336190152080576[264] = 0.0;
   out_3675336190152080576[265] = 0.0;
   out_3675336190152080576[266] = 1.0;
   out_3675336190152080576[267] = 0.0;
   out_3675336190152080576[268] = 0.0;
   out_3675336190152080576[269] = 0.0;
   out_3675336190152080576[270] = 0.0;
   out_3675336190152080576[271] = 0.0;
   out_3675336190152080576[272] = 0.0;
   out_3675336190152080576[273] = 0.0;
   out_3675336190152080576[274] = 0.0;
   out_3675336190152080576[275] = 0.0;
   out_3675336190152080576[276] = 0.0;
   out_3675336190152080576[277] = 0.0;
   out_3675336190152080576[278] = 0.0;
   out_3675336190152080576[279] = 0.0;
   out_3675336190152080576[280] = 0.0;
   out_3675336190152080576[281] = 0.0;
   out_3675336190152080576[282] = 0.0;
   out_3675336190152080576[283] = 0.0;
   out_3675336190152080576[284] = 0.0;
   out_3675336190152080576[285] = 1.0;
   out_3675336190152080576[286] = 0.0;
   out_3675336190152080576[287] = 0.0;
   out_3675336190152080576[288] = 0.0;
   out_3675336190152080576[289] = 0.0;
   out_3675336190152080576[290] = 0.0;
   out_3675336190152080576[291] = 0.0;
   out_3675336190152080576[292] = 0.0;
   out_3675336190152080576[293] = 0.0;
   out_3675336190152080576[294] = 0.0;
   out_3675336190152080576[295] = 0.0;
   out_3675336190152080576[296] = 0.0;
   out_3675336190152080576[297] = 0.0;
   out_3675336190152080576[298] = 0.0;
   out_3675336190152080576[299] = 0.0;
   out_3675336190152080576[300] = 0.0;
   out_3675336190152080576[301] = 0.0;
   out_3675336190152080576[302] = 0.0;
   out_3675336190152080576[303] = 0.0;
   out_3675336190152080576[304] = 1.0;
   out_3675336190152080576[305] = 0.0;
   out_3675336190152080576[306] = 0.0;
   out_3675336190152080576[307] = 0.0;
   out_3675336190152080576[308] = 0.0;
   out_3675336190152080576[309] = 0.0;
   out_3675336190152080576[310] = 0.0;
   out_3675336190152080576[311] = 0.0;
   out_3675336190152080576[312] = 0.0;
   out_3675336190152080576[313] = 0.0;
   out_3675336190152080576[314] = 0.0;
   out_3675336190152080576[315] = 0.0;
   out_3675336190152080576[316] = 0.0;
   out_3675336190152080576[317] = 0.0;
   out_3675336190152080576[318] = 0.0;
   out_3675336190152080576[319] = 0.0;
   out_3675336190152080576[320] = 0.0;
   out_3675336190152080576[321] = 0.0;
   out_3675336190152080576[322] = 0.0;
   out_3675336190152080576[323] = 1.0;
}
void f_fun(double *state, double dt, double *out_175689716523970410) {
   out_175689716523970410[0] = atan2((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), -(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]));
   out_175689716523970410[1] = asin(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]));
   out_175689716523970410[2] = atan2(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), -(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]));
   out_175689716523970410[3] = dt*state[12] + state[3];
   out_175689716523970410[4] = dt*state[13] + state[4];
   out_175689716523970410[5] = dt*state[14] + state[5];
   out_175689716523970410[6] = state[6];
   out_175689716523970410[7] = state[7];
   out_175689716523970410[8] = state[8];
   out_175689716523970410[9] = state[9];
   out_175689716523970410[10] = state[10];
   out_175689716523970410[11] = state[11];
   out_175689716523970410[12] = state[12];
   out_175689716523970410[13] = state[13];
   out_175689716523970410[14] = state[14];
   out_175689716523970410[15] = state[15];
   out_175689716523970410[16] = state[16];
   out_175689716523970410[17] = state[17];
}
void F_fun(double *state, double dt, double *out_6903601499415287481) {
   out_6903601499415287481[0] = ((-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*cos(state[0])*cos(state[1]) - sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*cos(state[0])*cos(state[1]) - sin(dt*state[6])*sin(state[0])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_6903601499415287481[1] = ((-sin(dt*state[6])*sin(dt*state[8]) - sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*cos(state[1]) - (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*sin(state[1]) - sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(state[0]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*sin(state[1]) + (-sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) + sin(dt*state[8])*cos(dt*state[6]))*cos(state[1]) - sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(state[0]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_6903601499415287481[2] = 0;
   out_6903601499415287481[3] = 0;
   out_6903601499415287481[4] = 0;
   out_6903601499415287481[5] = 0;
   out_6903601499415287481[6] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(dt*cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) - dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_6903601499415287481[7] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*sin(dt*state[7])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[6])*sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) - dt*sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[7])*cos(dt*state[6])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[8])*sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]) - dt*sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_6903601499415287481[8] = ((dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((dt*sin(dt*state[6])*sin(dt*state[8]) + dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_6903601499415287481[9] = 0;
   out_6903601499415287481[10] = 0;
   out_6903601499415287481[11] = 0;
   out_6903601499415287481[12] = 0;
   out_6903601499415287481[13] = 0;
   out_6903601499415287481[14] = 0;
   out_6903601499415287481[15] = 0;
   out_6903601499415287481[16] = 0;
   out_6903601499415287481[17] = 0;
   out_6903601499415287481[18] = (-sin(dt*state[7])*sin(state[0])*cos(state[1]) - sin(dt*state[8])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_6903601499415287481[19] = (-sin(dt*state[7])*sin(state[1])*cos(state[0]) + sin(dt*state[8])*sin(state[0])*sin(state[1])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_6903601499415287481[20] = 0;
   out_6903601499415287481[21] = 0;
   out_6903601499415287481[22] = 0;
   out_6903601499415287481[23] = 0;
   out_6903601499415287481[24] = 0;
   out_6903601499415287481[25] = (dt*sin(dt*state[7])*sin(dt*state[8])*sin(state[0])*cos(state[1]) - dt*sin(dt*state[7])*sin(state[1])*cos(dt*state[8]) + dt*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_6903601499415287481[26] = (-dt*sin(dt*state[8])*sin(state[1])*cos(dt*state[7]) - dt*sin(state[0])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_6903601499415287481[27] = 0;
   out_6903601499415287481[28] = 0;
   out_6903601499415287481[29] = 0;
   out_6903601499415287481[30] = 0;
   out_6903601499415287481[31] = 0;
   out_6903601499415287481[32] = 0;
   out_6903601499415287481[33] = 0;
   out_6903601499415287481[34] = 0;
   out_6903601499415287481[35] = 0;
   out_6903601499415287481[36] = ((sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_6903601499415287481[37] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-sin(dt*state[7])*sin(state[2])*cos(state[0])*cos(state[1]) + sin(dt*state[8])*sin(state[0])*sin(state[2])*cos(dt*state[7])*cos(state[1]) - sin(state[1])*sin(state[2])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(-sin(dt*state[7])*cos(state[0])*cos(state[1])*cos(state[2]) + sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1])*cos(state[2]) - sin(state[1])*cos(dt*state[7])*cos(dt*state[8])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_6903601499415287481[38] = ((-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (-sin(state[0])*sin(state[1])*sin(state[2]) - cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_6903601499415287481[39] = 0;
   out_6903601499415287481[40] = 0;
   out_6903601499415287481[41] = 0;
   out_6903601499415287481[42] = 0;
   out_6903601499415287481[43] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(dt*(sin(state[0])*cos(state[2]) - sin(state[1])*sin(state[2])*cos(state[0]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*sin(state[2])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(dt*(-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_6903601499415287481[44] = (dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*sin(state[2])*cos(dt*state[7])*cos(state[1]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + (dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[7])*cos(state[1])*cos(state[2]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_6903601499415287481[45] = 0;
   out_6903601499415287481[46] = 0;
   out_6903601499415287481[47] = 0;
   out_6903601499415287481[48] = 0;
   out_6903601499415287481[49] = 0;
   out_6903601499415287481[50] = 0;
   out_6903601499415287481[51] = 0;
   out_6903601499415287481[52] = 0;
   out_6903601499415287481[53] = 0;
   out_6903601499415287481[54] = 0;
   out_6903601499415287481[55] = 0;
   out_6903601499415287481[56] = 0;
   out_6903601499415287481[57] = 1;
   out_6903601499415287481[58] = 0;
   out_6903601499415287481[59] = 0;
   out_6903601499415287481[60] = 0;
   out_6903601499415287481[61] = 0;
   out_6903601499415287481[62] = 0;
   out_6903601499415287481[63] = 0;
   out_6903601499415287481[64] = 0;
   out_6903601499415287481[65] = 0;
   out_6903601499415287481[66] = dt;
   out_6903601499415287481[67] = 0;
   out_6903601499415287481[68] = 0;
   out_6903601499415287481[69] = 0;
   out_6903601499415287481[70] = 0;
   out_6903601499415287481[71] = 0;
   out_6903601499415287481[72] = 0;
   out_6903601499415287481[73] = 0;
   out_6903601499415287481[74] = 0;
   out_6903601499415287481[75] = 0;
   out_6903601499415287481[76] = 1;
   out_6903601499415287481[77] = 0;
   out_6903601499415287481[78] = 0;
   out_6903601499415287481[79] = 0;
   out_6903601499415287481[80] = 0;
   out_6903601499415287481[81] = 0;
   out_6903601499415287481[82] = 0;
   out_6903601499415287481[83] = 0;
   out_6903601499415287481[84] = 0;
   out_6903601499415287481[85] = dt;
   out_6903601499415287481[86] = 0;
   out_6903601499415287481[87] = 0;
   out_6903601499415287481[88] = 0;
   out_6903601499415287481[89] = 0;
   out_6903601499415287481[90] = 0;
   out_6903601499415287481[91] = 0;
   out_6903601499415287481[92] = 0;
   out_6903601499415287481[93] = 0;
   out_6903601499415287481[94] = 0;
   out_6903601499415287481[95] = 1;
   out_6903601499415287481[96] = 0;
   out_6903601499415287481[97] = 0;
   out_6903601499415287481[98] = 0;
   out_6903601499415287481[99] = 0;
   out_6903601499415287481[100] = 0;
   out_6903601499415287481[101] = 0;
   out_6903601499415287481[102] = 0;
   out_6903601499415287481[103] = 0;
   out_6903601499415287481[104] = dt;
   out_6903601499415287481[105] = 0;
   out_6903601499415287481[106] = 0;
   out_6903601499415287481[107] = 0;
   out_6903601499415287481[108] = 0;
   out_6903601499415287481[109] = 0;
   out_6903601499415287481[110] = 0;
   out_6903601499415287481[111] = 0;
   out_6903601499415287481[112] = 0;
   out_6903601499415287481[113] = 0;
   out_6903601499415287481[114] = 1;
   out_6903601499415287481[115] = 0;
   out_6903601499415287481[116] = 0;
   out_6903601499415287481[117] = 0;
   out_6903601499415287481[118] = 0;
   out_6903601499415287481[119] = 0;
   out_6903601499415287481[120] = 0;
   out_6903601499415287481[121] = 0;
   out_6903601499415287481[122] = 0;
   out_6903601499415287481[123] = 0;
   out_6903601499415287481[124] = 0;
   out_6903601499415287481[125] = 0;
   out_6903601499415287481[126] = 0;
   out_6903601499415287481[127] = 0;
   out_6903601499415287481[128] = 0;
   out_6903601499415287481[129] = 0;
   out_6903601499415287481[130] = 0;
   out_6903601499415287481[131] = 0;
   out_6903601499415287481[132] = 0;
   out_6903601499415287481[133] = 1;
   out_6903601499415287481[134] = 0;
   out_6903601499415287481[135] = 0;
   out_6903601499415287481[136] = 0;
   out_6903601499415287481[137] = 0;
   out_6903601499415287481[138] = 0;
   out_6903601499415287481[139] = 0;
   out_6903601499415287481[140] = 0;
   out_6903601499415287481[141] = 0;
   out_6903601499415287481[142] = 0;
   out_6903601499415287481[143] = 0;
   out_6903601499415287481[144] = 0;
   out_6903601499415287481[145] = 0;
   out_6903601499415287481[146] = 0;
   out_6903601499415287481[147] = 0;
   out_6903601499415287481[148] = 0;
   out_6903601499415287481[149] = 0;
   out_6903601499415287481[150] = 0;
   out_6903601499415287481[151] = 0;
   out_6903601499415287481[152] = 1;
   out_6903601499415287481[153] = 0;
   out_6903601499415287481[154] = 0;
   out_6903601499415287481[155] = 0;
   out_6903601499415287481[156] = 0;
   out_6903601499415287481[157] = 0;
   out_6903601499415287481[158] = 0;
   out_6903601499415287481[159] = 0;
   out_6903601499415287481[160] = 0;
   out_6903601499415287481[161] = 0;
   out_6903601499415287481[162] = 0;
   out_6903601499415287481[163] = 0;
   out_6903601499415287481[164] = 0;
   out_6903601499415287481[165] = 0;
   out_6903601499415287481[166] = 0;
   out_6903601499415287481[167] = 0;
   out_6903601499415287481[168] = 0;
   out_6903601499415287481[169] = 0;
   out_6903601499415287481[170] = 0;
   out_6903601499415287481[171] = 1;
   out_6903601499415287481[172] = 0;
   out_6903601499415287481[173] = 0;
   out_6903601499415287481[174] = 0;
   out_6903601499415287481[175] = 0;
   out_6903601499415287481[176] = 0;
   out_6903601499415287481[177] = 0;
   out_6903601499415287481[178] = 0;
   out_6903601499415287481[179] = 0;
   out_6903601499415287481[180] = 0;
   out_6903601499415287481[181] = 0;
   out_6903601499415287481[182] = 0;
   out_6903601499415287481[183] = 0;
   out_6903601499415287481[184] = 0;
   out_6903601499415287481[185] = 0;
   out_6903601499415287481[186] = 0;
   out_6903601499415287481[187] = 0;
   out_6903601499415287481[188] = 0;
   out_6903601499415287481[189] = 0;
   out_6903601499415287481[190] = 1;
   out_6903601499415287481[191] = 0;
   out_6903601499415287481[192] = 0;
   out_6903601499415287481[193] = 0;
   out_6903601499415287481[194] = 0;
   out_6903601499415287481[195] = 0;
   out_6903601499415287481[196] = 0;
   out_6903601499415287481[197] = 0;
   out_6903601499415287481[198] = 0;
   out_6903601499415287481[199] = 0;
   out_6903601499415287481[200] = 0;
   out_6903601499415287481[201] = 0;
   out_6903601499415287481[202] = 0;
   out_6903601499415287481[203] = 0;
   out_6903601499415287481[204] = 0;
   out_6903601499415287481[205] = 0;
   out_6903601499415287481[206] = 0;
   out_6903601499415287481[207] = 0;
   out_6903601499415287481[208] = 0;
   out_6903601499415287481[209] = 1;
   out_6903601499415287481[210] = 0;
   out_6903601499415287481[211] = 0;
   out_6903601499415287481[212] = 0;
   out_6903601499415287481[213] = 0;
   out_6903601499415287481[214] = 0;
   out_6903601499415287481[215] = 0;
   out_6903601499415287481[216] = 0;
   out_6903601499415287481[217] = 0;
   out_6903601499415287481[218] = 0;
   out_6903601499415287481[219] = 0;
   out_6903601499415287481[220] = 0;
   out_6903601499415287481[221] = 0;
   out_6903601499415287481[222] = 0;
   out_6903601499415287481[223] = 0;
   out_6903601499415287481[224] = 0;
   out_6903601499415287481[225] = 0;
   out_6903601499415287481[226] = 0;
   out_6903601499415287481[227] = 0;
   out_6903601499415287481[228] = 1;
   out_6903601499415287481[229] = 0;
   out_6903601499415287481[230] = 0;
   out_6903601499415287481[231] = 0;
   out_6903601499415287481[232] = 0;
   out_6903601499415287481[233] = 0;
   out_6903601499415287481[234] = 0;
   out_6903601499415287481[235] = 0;
   out_6903601499415287481[236] = 0;
   out_6903601499415287481[237] = 0;
   out_6903601499415287481[238] = 0;
   out_6903601499415287481[239] = 0;
   out_6903601499415287481[240] = 0;
   out_6903601499415287481[241] = 0;
   out_6903601499415287481[242] = 0;
   out_6903601499415287481[243] = 0;
   out_6903601499415287481[244] = 0;
   out_6903601499415287481[245] = 0;
   out_6903601499415287481[246] = 0;
   out_6903601499415287481[247] = 1;
   out_6903601499415287481[248] = 0;
   out_6903601499415287481[249] = 0;
   out_6903601499415287481[250] = 0;
   out_6903601499415287481[251] = 0;
   out_6903601499415287481[252] = 0;
   out_6903601499415287481[253] = 0;
   out_6903601499415287481[254] = 0;
   out_6903601499415287481[255] = 0;
   out_6903601499415287481[256] = 0;
   out_6903601499415287481[257] = 0;
   out_6903601499415287481[258] = 0;
   out_6903601499415287481[259] = 0;
   out_6903601499415287481[260] = 0;
   out_6903601499415287481[261] = 0;
   out_6903601499415287481[262] = 0;
   out_6903601499415287481[263] = 0;
   out_6903601499415287481[264] = 0;
   out_6903601499415287481[265] = 0;
   out_6903601499415287481[266] = 1;
   out_6903601499415287481[267] = 0;
   out_6903601499415287481[268] = 0;
   out_6903601499415287481[269] = 0;
   out_6903601499415287481[270] = 0;
   out_6903601499415287481[271] = 0;
   out_6903601499415287481[272] = 0;
   out_6903601499415287481[273] = 0;
   out_6903601499415287481[274] = 0;
   out_6903601499415287481[275] = 0;
   out_6903601499415287481[276] = 0;
   out_6903601499415287481[277] = 0;
   out_6903601499415287481[278] = 0;
   out_6903601499415287481[279] = 0;
   out_6903601499415287481[280] = 0;
   out_6903601499415287481[281] = 0;
   out_6903601499415287481[282] = 0;
   out_6903601499415287481[283] = 0;
   out_6903601499415287481[284] = 0;
   out_6903601499415287481[285] = 1;
   out_6903601499415287481[286] = 0;
   out_6903601499415287481[287] = 0;
   out_6903601499415287481[288] = 0;
   out_6903601499415287481[289] = 0;
   out_6903601499415287481[290] = 0;
   out_6903601499415287481[291] = 0;
   out_6903601499415287481[292] = 0;
   out_6903601499415287481[293] = 0;
   out_6903601499415287481[294] = 0;
   out_6903601499415287481[295] = 0;
   out_6903601499415287481[296] = 0;
   out_6903601499415287481[297] = 0;
   out_6903601499415287481[298] = 0;
   out_6903601499415287481[299] = 0;
   out_6903601499415287481[300] = 0;
   out_6903601499415287481[301] = 0;
   out_6903601499415287481[302] = 0;
   out_6903601499415287481[303] = 0;
   out_6903601499415287481[304] = 1;
   out_6903601499415287481[305] = 0;
   out_6903601499415287481[306] = 0;
   out_6903601499415287481[307] = 0;
   out_6903601499415287481[308] = 0;
   out_6903601499415287481[309] = 0;
   out_6903601499415287481[310] = 0;
   out_6903601499415287481[311] = 0;
   out_6903601499415287481[312] = 0;
   out_6903601499415287481[313] = 0;
   out_6903601499415287481[314] = 0;
   out_6903601499415287481[315] = 0;
   out_6903601499415287481[316] = 0;
   out_6903601499415287481[317] = 0;
   out_6903601499415287481[318] = 0;
   out_6903601499415287481[319] = 0;
   out_6903601499415287481[320] = 0;
   out_6903601499415287481[321] = 0;
   out_6903601499415287481[322] = 0;
   out_6903601499415287481[323] = 1;
}
void h_4(double *state, double *unused, double *out_5941510939634663487) {
   out_5941510939634663487[0] = state[6] + state[9];
   out_5941510939634663487[1] = state[7] + state[10];
   out_5941510939634663487[2] = state[8] + state[11];
}
void H_4(double *state, double *unused, double *out_1477182194887000159) {
   out_1477182194887000159[0] = 0;
   out_1477182194887000159[1] = 0;
   out_1477182194887000159[2] = 0;
   out_1477182194887000159[3] = 0;
   out_1477182194887000159[4] = 0;
   out_1477182194887000159[5] = 0;
   out_1477182194887000159[6] = 1;
   out_1477182194887000159[7] = 0;
   out_1477182194887000159[8] = 0;
   out_1477182194887000159[9] = 1;
   out_1477182194887000159[10] = 0;
   out_1477182194887000159[11] = 0;
   out_1477182194887000159[12] = 0;
   out_1477182194887000159[13] = 0;
   out_1477182194887000159[14] = 0;
   out_1477182194887000159[15] = 0;
   out_1477182194887000159[16] = 0;
   out_1477182194887000159[17] = 0;
   out_1477182194887000159[18] = 0;
   out_1477182194887000159[19] = 0;
   out_1477182194887000159[20] = 0;
   out_1477182194887000159[21] = 0;
   out_1477182194887000159[22] = 0;
   out_1477182194887000159[23] = 0;
   out_1477182194887000159[24] = 0;
   out_1477182194887000159[25] = 1;
   out_1477182194887000159[26] = 0;
   out_1477182194887000159[27] = 0;
   out_1477182194887000159[28] = 1;
   out_1477182194887000159[29] = 0;
   out_1477182194887000159[30] = 0;
   out_1477182194887000159[31] = 0;
   out_1477182194887000159[32] = 0;
   out_1477182194887000159[33] = 0;
   out_1477182194887000159[34] = 0;
   out_1477182194887000159[35] = 0;
   out_1477182194887000159[36] = 0;
   out_1477182194887000159[37] = 0;
   out_1477182194887000159[38] = 0;
   out_1477182194887000159[39] = 0;
   out_1477182194887000159[40] = 0;
   out_1477182194887000159[41] = 0;
   out_1477182194887000159[42] = 0;
   out_1477182194887000159[43] = 0;
   out_1477182194887000159[44] = 1;
   out_1477182194887000159[45] = 0;
   out_1477182194887000159[46] = 0;
   out_1477182194887000159[47] = 1;
   out_1477182194887000159[48] = 0;
   out_1477182194887000159[49] = 0;
   out_1477182194887000159[50] = 0;
   out_1477182194887000159[51] = 0;
   out_1477182194887000159[52] = 0;
   out_1477182194887000159[53] = 0;
}
void h_10(double *state, double *unused, double *out_1026838650214160226) {
   out_1026838650214160226[0] = 9.8100000000000005*sin(state[1]) - state[4]*state[8] + state[5]*state[7] + state[12] + state[15];
   out_1026838650214160226[1] = -9.8100000000000005*sin(state[0])*cos(state[1]) + state[3]*state[8] - state[5]*state[6] + state[13] + state[16];
   out_1026838650214160226[2] = -9.8100000000000005*cos(state[0])*cos(state[1]) - state[3]*state[7] + state[4]*state[6] + state[14] + state[17];
}
void H_10(double *state, double *unused, double *out_7233876926899998853) {
   out_7233876926899998853[0] = 0;
   out_7233876926899998853[1] = 9.8100000000000005*cos(state[1]);
   out_7233876926899998853[2] = 0;
   out_7233876926899998853[3] = 0;
   out_7233876926899998853[4] = -state[8];
   out_7233876926899998853[5] = state[7];
   out_7233876926899998853[6] = 0;
   out_7233876926899998853[7] = state[5];
   out_7233876926899998853[8] = -state[4];
   out_7233876926899998853[9] = 0;
   out_7233876926899998853[10] = 0;
   out_7233876926899998853[11] = 0;
   out_7233876926899998853[12] = 1;
   out_7233876926899998853[13] = 0;
   out_7233876926899998853[14] = 0;
   out_7233876926899998853[15] = 1;
   out_7233876926899998853[16] = 0;
   out_7233876926899998853[17] = 0;
   out_7233876926899998853[18] = -9.8100000000000005*cos(state[0])*cos(state[1]);
   out_7233876926899998853[19] = 9.8100000000000005*sin(state[0])*sin(state[1]);
   out_7233876926899998853[20] = 0;
   out_7233876926899998853[21] = state[8];
   out_7233876926899998853[22] = 0;
   out_7233876926899998853[23] = -state[6];
   out_7233876926899998853[24] = -state[5];
   out_7233876926899998853[25] = 0;
   out_7233876926899998853[26] = state[3];
   out_7233876926899998853[27] = 0;
   out_7233876926899998853[28] = 0;
   out_7233876926899998853[29] = 0;
   out_7233876926899998853[30] = 0;
   out_7233876926899998853[31] = 1;
   out_7233876926899998853[32] = 0;
   out_7233876926899998853[33] = 0;
   out_7233876926899998853[34] = 1;
   out_7233876926899998853[35] = 0;
   out_7233876926899998853[36] = 9.8100000000000005*sin(state[0])*cos(state[1]);
   out_7233876926899998853[37] = 9.8100000000000005*sin(state[1])*cos(state[0]);
   out_7233876926899998853[38] = 0;
   out_7233876926899998853[39] = -state[7];
   out_7233876926899998853[40] = state[6];
   out_7233876926899998853[41] = 0;
   out_7233876926899998853[42] = state[4];
   out_7233876926899998853[43] = -state[3];
   out_7233876926899998853[44] = 0;
   out_7233876926899998853[45] = 0;
   out_7233876926899998853[46] = 0;
   out_7233876926899998853[47] = 0;
   out_7233876926899998853[48] = 0;
   out_7233876926899998853[49] = 0;
   out_7233876926899998853[50] = 1;
   out_7233876926899998853[51] = 0;
   out_7233876926899998853[52] = 0;
   out_7233876926899998853[53] = 1;
}
void h_13(double *state, double *unused, double *out_8447188345687719305) {
   out_8447188345687719305[0] = state[3];
   out_8447188345687719305[1] = state[4];
   out_8447188345687719305[2] = state[5];
}
void H_13(double *state, double *unused, double *out_4689456020219332960) {
   out_4689456020219332960[0] = 0;
   out_4689456020219332960[1] = 0;
   out_4689456020219332960[2] = 0;
   out_4689456020219332960[3] = 1;
   out_4689456020219332960[4] = 0;
   out_4689456020219332960[5] = 0;
   out_4689456020219332960[6] = 0;
   out_4689456020219332960[7] = 0;
   out_4689456020219332960[8] = 0;
   out_4689456020219332960[9] = 0;
   out_4689456020219332960[10] = 0;
   out_4689456020219332960[11] = 0;
   out_4689456020219332960[12] = 0;
   out_4689456020219332960[13] = 0;
   out_4689456020219332960[14] = 0;
   out_4689456020219332960[15] = 0;
   out_4689456020219332960[16] = 0;
   out_4689456020219332960[17] = 0;
   out_4689456020219332960[18] = 0;
   out_4689456020219332960[19] = 0;
   out_4689456020219332960[20] = 0;
   out_4689456020219332960[21] = 0;
   out_4689456020219332960[22] = 1;
   out_4689456020219332960[23] = 0;
   out_4689456020219332960[24] = 0;
   out_4689456020219332960[25] = 0;
   out_4689456020219332960[26] = 0;
   out_4689456020219332960[27] = 0;
   out_4689456020219332960[28] = 0;
   out_4689456020219332960[29] = 0;
   out_4689456020219332960[30] = 0;
   out_4689456020219332960[31] = 0;
   out_4689456020219332960[32] = 0;
   out_4689456020219332960[33] = 0;
   out_4689456020219332960[34] = 0;
   out_4689456020219332960[35] = 0;
   out_4689456020219332960[36] = 0;
   out_4689456020219332960[37] = 0;
   out_4689456020219332960[38] = 0;
   out_4689456020219332960[39] = 0;
   out_4689456020219332960[40] = 0;
   out_4689456020219332960[41] = 1;
   out_4689456020219332960[42] = 0;
   out_4689456020219332960[43] = 0;
   out_4689456020219332960[44] = 0;
   out_4689456020219332960[45] = 0;
   out_4689456020219332960[46] = 0;
   out_4689456020219332960[47] = 0;
   out_4689456020219332960[48] = 0;
   out_4689456020219332960[49] = 0;
   out_4689456020219332960[50] = 0;
   out_4689456020219332960[51] = 0;
   out_4689456020219332960[52] = 0;
   out_4689456020219332960[53] = 0;
}
void h_14(double *state, double *unused, double *out_4855635881478978707) {
   out_4855635881478978707[0] = state[6];
   out_4855635881478978707[1] = state[7];
   out_4855635881478978707[2] = state[8];
}
void H_14(double *state, double *unused, double *out_5440423051226484688) {
   out_5440423051226484688[0] = 0;
   out_5440423051226484688[1] = 0;
   out_5440423051226484688[2] = 0;
   out_5440423051226484688[3] = 0;
   out_5440423051226484688[4] = 0;
   out_5440423051226484688[5] = 0;
   out_5440423051226484688[6] = 1;
   out_5440423051226484688[7] = 0;
   out_5440423051226484688[8] = 0;
   out_5440423051226484688[9] = 0;
   out_5440423051226484688[10] = 0;
   out_5440423051226484688[11] = 0;
   out_5440423051226484688[12] = 0;
   out_5440423051226484688[13] = 0;
   out_5440423051226484688[14] = 0;
   out_5440423051226484688[15] = 0;
   out_5440423051226484688[16] = 0;
   out_5440423051226484688[17] = 0;
   out_5440423051226484688[18] = 0;
   out_5440423051226484688[19] = 0;
   out_5440423051226484688[20] = 0;
   out_5440423051226484688[21] = 0;
   out_5440423051226484688[22] = 0;
   out_5440423051226484688[23] = 0;
   out_5440423051226484688[24] = 0;
   out_5440423051226484688[25] = 1;
   out_5440423051226484688[26] = 0;
   out_5440423051226484688[27] = 0;
   out_5440423051226484688[28] = 0;
   out_5440423051226484688[29] = 0;
   out_5440423051226484688[30] = 0;
   out_5440423051226484688[31] = 0;
   out_5440423051226484688[32] = 0;
   out_5440423051226484688[33] = 0;
   out_5440423051226484688[34] = 0;
   out_5440423051226484688[35] = 0;
   out_5440423051226484688[36] = 0;
   out_5440423051226484688[37] = 0;
   out_5440423051226484688[38] = 0;
   out_5440423051226484688[39] = 0;
   out_5440423051226484688[40] = 0;
   out_5440423051226484688[41] = 0;
   out_5440423051226484688[42] = 0;
   out_5440423051226484688[43] = 0;
   out_5440423051226484688[44] = 1;
   out_5440423051226484688[45] = 0;
   out_5440423051226484688[46] = 0;
   out_5440423051226484688[47] = 0;
   out_5440423051226484688[48] = 0;
   out_5440423051226484688[49] = 0;
   out_5440423051226484688[50] = 0;
   out_5440423051226484688[51] = 0;
   out_5440423051226484688[52] = 0;
   out_5440423051226484688[53] = 0;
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
void pose_err_fun(double *nom_x, double *delta_x, double *out_3792414577302721046) {
  err_fun(nom_x, delta_x, out_3792414577302721046);
}
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_440650256314213582) {
  inv_err_fun(nom_x, true_x, out_440650256314213582);
}
void pose_H_mod_fun(double *state, double *out_3675336190152080576) {
  H_mod_fun(state, out_3675336190152080576);
}
void pose_f_fun(double *state, double dt, double *out_175689716523970410) {
  f_fun(state,  dt, out_175689716523970410);
}
void pose_F_fun(double *state, double dt, double *out_6903601499415287481) {
  F_fun(state,  dt, out_6903601499415287481);
}
void pose_h_4(double *state, double *unused, double *out_5941510939634663487) {
  h_4(state, unused, out_5941510939634663487);
}
void pose_H_4(double *state, double *unused, double *out_1477182194887000159) {
  H_4(state, unused, out_1477182194887000159);
}
void pose_h_10(double *state, double *unused, double *out_1026838650214160226) {
  h_10(state, unused, out_1026838650214160226);
}
void pose_H_10(double *state, double *unused, double *out_7233876926899998853) {
  H_10(state, unused, out_7233876926899998853);
}
void pose_h_13(double *state, double *unused, double *out_8447188345687719305) {
  h_13(state, unused, out_8447188345687719305);
}
void pose_H_13(double *state, double *unused, double *out_4689456020219332960) {
  H_13(state, unused, out_4689456020219332960);
}
void pose_h_14(double *state, double *unused, double *out_4855635881478978707) {
  h_14(state, unused, out_4855635881478978707);
}
void pose_H_14(double *state, double *unused, double *out_5440423051226484688) {
  H_14(state, unused, out_5440423051226484688);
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
