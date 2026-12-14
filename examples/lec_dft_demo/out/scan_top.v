module top (clk,
    en,
    a,
    b,
    op,
    result,
    scan_enable_0,
    scan_in_0,
    scan_out_0,
    scan_in_1,
    scan_out_1,
    scan_in_2,
    scan_out_2,
    scan_in_3);
 input clk;
 input en;
 input [7:0] a;
 input [7:0] b;
 input [1:0] op;
 output [7:0] result;
 input scan_enable_0;
 input scan_in_0;
 output scan_out_0;
 input scan_in_1;
 output scan_out_1;
 input scan_in_2;
 output scan_out_2;
 input scan_in_3;

 wire _001_;
 wire _002_;
 wire _003_;
 wire _004_;
 wire _005_;
 wire _006_;
 wire _007_;
 wire _008_;
 wire _009_;
 wire _010_;
 wire _011_;
 wire _012_;
 wire _013_;
 wire _014_;
 wire _015_;
 wire _016_;
 wire _017_;
 wire _018_;
 wire _019_;
 wire _020_;
 wire _021_;
 wire _022_;
 wire _023_;
 wire _024_;
 wire _025_;
 wire _026_;
 wire _027_;
 wire _028_;
 wire _029_;
 wire _030_;
 wire _031_;
 wire _032_;
 wire _033_;
 wire _034_;
 wire _035_;
 wire _036_;
 wire _037_;
 wire _038_;
 wire _039_;
 wire _040_;
 wire _041_;
 wire _042_;
 wire _043_;
 wire _044_;
 wire _045_;
 wire _046_;
 wire _047_;
 wire _048_;
 wire _049_;
 wire _050_;
 wire _051_;
 wire _052_;
 wire _053_;
 wire _054_;
 wire _055_;
 wire _056_;
 wire _057_;
 wire _058_;
 wire _059_;
 wire _060_;
 wire _061_;
 wire _062_;
 wire _063_;
 wire _064_;
 wire _065_;
 wire _066_;
 wire _067_;
 wire _068_;
 wire _069_;
 wire _070_;
 wire _071_;
 wire _072_;
 wire _073_;
 wire _074_;
 wire _075_;
 wire _076_;
 wire _077_;
 wire _078_;
 wire _079_;
 wire _080_;
 wire _081_;
 wire _082_;
 wire _083_;
 wire _084_;
 wire _085_;
 wire _086_;
 wire _087_;
 wire _088_;
 wire _089_;
 wire _090_;
 wire _091_;
 wire _092_;
 wire _093_;
 wire _094_;
 wire _095_;
 wire _096_;
 wire _097_;
 wire _098_;
 wire _099_;
 wire _100_;
 wire _101_;
 wire _102_;
 wire _103_;
 wire _104_;
 wire _105_;
 wire _106_;
 wire _107_;
 wire _108_;
 wire _109_;
 wire _110_;
 wire _111_;
 wire _112_;
 wire _113_;
 wire _114_;
 wire _115_;
 wire _116_;
 wire _117_;
 wire _118_;
 wire _119_;
 wire _120_;
 wire _121_;
 wire _122_;
 wire _123_;
 wire _124_;
 wire _125_;
 wire _126_;
 wire _127_;
 wire _128_;
 wire _129_;
 wire _130_;
 wire _131_;
 wire _132_;
 wire [7:0] _000_;
 wire [7:0] a_r;
 wire [7:0] acc_r;
 wire [7:0] b_r;
 wire [1:0] op_r;

 sky130_fd_sc_hd__clkinv_1 _133_ (.A(en),
    .Y(_071_));
 sky130_fd_sc_hd__clkinv_1 _134_ (.A(a_r[0]),
    .Y(_072_));
 sky130_fd_sc_hd__nor2_1 _135_ (.A(b_r[0]),
    .B(a_r[0]),
    .Y(_073_));
 sky130_fd_sc_hd__nand2b_1 _136_ (.A_N(op_r[0]),
    .B(op_r[1]),
    .Y(_074_));
 sky130_fd_sc_hd__nand2_1 _137_ (.A(b_r[0]),
    .B(a_r[0]),
    .Y(_075_));
 sky130_fd_sc_hd__xor2_1 _138_ (.A(_074_),
    .B(_075_),
    .X(_076_));
 sky130_fd_sc_hd__nor2_1 _139_ (.A(_073_),
    .B(_076_),
    .Y(_077_));
 sky130_fd_sc_hd__nor2_1 _140_ (.A(op_r[0]),
    .B(op_r[1]),
    .Y(_078_));
 sky130_fd_sc_hd__and2_0 _141_ (.A(b_r[7]),
    .B(a_r[7]),
    .X(_079_));
 sky130_fd_sc_hd__nand2_1 _142_ (.A(b_r[7]),
    .B(a_r[7]),
    .Y(_080_));
 sky130_fd_sc_hd__xnor2_1 _143_ (.A(b_r[7]),
    .B(a_r[7]),
    .Y(_081_));
 sky130_fd_sc_hd__nand2_1 _144_ (.A(b_r[6]),
    .B(a_r[6]),
    .Y(_082_));
 sky130_fd_sc_hd__nand2b_1 _145_ (.A_N(b_r[6]),
    .B(a_r[6]),
    .Y(_083_));
 sky130_fd_sc_hd__xnor2_1 _146_ (.A(b_r[6]),
    .B(a_r[6]),
    .Y(_084_));
 sky130_fd_sc_hd__nand2_1 _147_ (.A(b_r[5]),
    .B(a_r[5]),
    .Y(_085_));
 sky130_fd_sc_hd__lpflow_isobufsrc_1 _148_ (.A(a_r[5]),
    .SLEEP(b_r[5]),
    .X(_086_));
 sky130_fd_sc_hd__xnor2_1 _149_ (.A(b_r[5]),
    .B(a_r[5]),
    .Y(_087_));
 sky130_fd_sc_hd__nand2_1 _150_ (.A(b_r[4]),
    .B(a_r[4]),
    .Y(_088_));
 sky130_fd_sc_hd__lpflow_isobufsrc_1 _151_ (.A(a_r[4]),
    .SLEEP(b_r[4]),
    .X(_089_));
 sky130_fd_sc_hd__xnor2_1 _152_ (.A(b_r[4]),
    .B(a_r[4]),
    .Y(_090_));
 sky130_fd_sc_hd__nand2_1 _153_ (.A(b_r[3]),
    .B(a_r[3]),
    .Y(_091_));
 sky130_fd_sc_hd__lpflow_isobufsrc_1 _154_ (.A(a_r[3]),
    .SLEEP(b_r[3]),
    .X(_092_));
 sky130_fd_sc_hd__xnor2_1 _155_ (.A(b_r[3]),
    .B(a_r[3]),
    .Y(_093_));
 sky130_fd_sc_hd__nand2_1 _156_ (.A(b_r[2]),
    .B(a_r[2]),
    .Y(_094_));
 sky130_fd_sc_hd__lpflow_isobufsrc_1 _157_ (.A(a_r[2]),
    .SLEEP(b_r[2]),
    .X(_095_));
 sky130_fd_sc_hd__xnor2_1 _158_ (.A(b_r[2]),
    .B(a_r[2]),
    .Y(_096_));
 sky130_fd_sc_hd__xor2_1 _159_ (.A(b_r[2]),
    .B(a_r[2]),
    .X(_097_));
 sky130_fd_sc_hd__nand2_1 _160_ (.A(b_r[1]),
    .B(a_r[1]),
    .Y(_098_));
 sky130_fd_sc_hd__lpflow_isobufsrc_1 _161_ (.A(a_r[1]),
    .SLEEP(b_r[1]),
    .X(_099_));
 sky130_fd_sc_hd__xnor2_1 _162_ (.A(b_r[1]),
    .B(a_r[1]),
    .Y(_100_));
 sky130_fd_sc_hd__o21ai_0 _163_ (.A1(_075_),
    .A2(_100_),
    .B1(_098_),
    .Y(_101_));
 sky130_fd_sc_hd__nand2_1 _164_ (.A(_097_),
    .B(_101_),
    .Y(_102_));
 sky130_fd_sc_hd__a21o_1 _165_ (.A1(_094_),
    .A2(_102_),
    .B1(_093_),
    .X(_103_));
 sky130_fd_sc_hd__a21o_1 _166_ (.A1(_091_),
    .A2(_103_),
    .B1(_090_),
    .X(_104_));
 sky130_fd_sc_hd__a21o_1 _167_ (.A1(_088_),
    .A2(_104_),
    .B1(_087_),
    .X(_105_));
 sky130_fd_sc_hd__a21o_1 _168_ (.A1(_085_),
    .A2(_105_),
    .B1(_084_),
    .X(_106_));
 sky130_fd_sc_hd__a21oi_1 _169_ (.A1(_082_),
    .A2(_106_),
    .B1(_081_),
    .Y(_107_));
 sky130_fd_sc_hd__o21ai_0 _170_ (.A1(_079_),
    .A2(_107_),
    .B1(_078_),
    .Y(_108_));
 sky130_fd_sc_hd__and2_0 _171_ (.A(acc_r[0]),
    .B(_077_),
    .X(_109_));
 sky130_fd_sc_hd__xnor2_1 _172_ (.A(acc_r[0]),
    .B(_077_),
    .Y(_110_));
 sky130_fd_sc_hd__clkinv_1 _173_ (.A(_110_),
    .Y(_111_));
 sky130_fd_sc_hd__lpflow_inputiso1p_1 _174_ (.A(_108_),
    .SLEEP(_110_),
    .X(_112_));
 sky130_fd_sc_hd__a21oi_1 _175_ (.A1(_108_),
    .A2(_110_),
    .B1(_071_),
    .Y(_113_));
 sky130_fd_sc_hd__a22o_1 _176_ (.A1(_071_),
    .A2(_077_),
    .B1(_112_),
    .B2(_113_),
    .X(_000_[0]));
 sky130_fd_sc_hd__nor3b_1 _177_ (.A(a_r[0]),
    .B(_100_),
    .C_N(b_r[0]),
    .Y(_114_));
 sky130_fd_sc_hd__nand2b_1 _178_ (.A_N(op_r[1]),
    .B(op_r[0]),
    .Y(_115_));
 sky130_fd_sc_hd__a21boi_0 _179_ (.A1(b_r[0]),
    .A2(_072_),
    .B1_N(_100_),
    .Y(_116_));
 sky130_fd_sc_hd__nor3_1 _180_ (.A(_114_),
    .B(_115_),
    .C(_116_),
    .Y(_117_));
 sky130_fd_sc_hd__o21ai_0 _181_ (.A1(_075_),
    .A2(_100_),
    .B1(_078_),
    .Y(_118_));
 sky130_fd_sc_hd__a21oi_1 _182_ (.A1(_075_),
    .A2(_100_),
    .B1(_118_),
    .Y(_119_));
 sky130_fd_sc_hd__nand2_1 _183_ (.A(op_r[0]),
    .B(op_r[1]),
    .Y(_120_));
 sky130_fd_sc_hd__o22ai_1 _184_ (.A1(_074_),
    .A2(_098_),
    .B1(_100_),
    .B2(_120_),
    .Y(_121_));
 sky130_fd_sc_hd__or3_1 _185_ (.A(_117_),
    .B(_119_),
    .C(_121_),
    .X(_122_));
 sky130_fd_sc_hd__xnor2_1 _186_ (.A(acc_r[1]),
    .B(_122_),
    .Y(_123_));
 sky130_fd_sc_hd__xnor2_1 _187_ (.A(_109_),
    .B(_123_),
    .Y(_124_));
 sky130_fd_sc_hd__lpflow_isobufsrc_1 _188_ (.A(_112_),
    .SLEEP(_124_),
    .X(_125_));
 sky130_fd_sc_hd__o2111ai_1 _189_ (.A1(_079_),
    .A2(_107_),
    .B1(_111_),
    .C1(_124_),
    .D1(_078_),
    .Y(_126_));
 sky130_fd_sc_hd__nand2_1 _190_ (.A(en),
    .B(_126_),
    .Y(_127_));
 sky130_fd_sc_hd__o2bb2ai_1 _191_ (.A1_N(_071_),
    .A2_N(_122_),
    .B1(_125_),
    .B2(_127_),
    .Y(_000_[1]));
 sky130_fd_sc_hd__o21a_1 _192_ (.A1(_099_),
    .A2(_116_),
    .B1(_096_),
    .X(_128_));
 sky130_fd_sc_hd__nor3_1 _193_ (.A(_096_),
    .B(_099_),
    .C(_116_),
    .Y(_129_));
 sky130_fd_sc_hd__nor3_1 _194_ (.A(_115_),
    .B(_128_),
    .C(_129_),
    .Y(_130_));
 sky130_fd_sc_hd__lpflow_inputiso1p_1 _195_ (.A(_097_),
    .SLEEP(_101_),
    .X(_131_));
 sky130_fd_sc_hd__and3_1 _196_ (.A(_078_),
    .B(_102_),
    .C(_131_),
    .X(_132_));
 sky130_fd_sc_hd__o22ai_1 _197_ (.A1(_074_),
    .A2(_094_),
    .B1(_096_),
    .B2(_120_),
    .Y(_001_));
 sky130_fd_sc_hd__nor3_1 _198_ (.A(_130_),
    .B(_132_),
    .C(_001_),
    .Y(_002_));
 sky130_fd_sc_hd__or3_1 _199_ (.A(_130_),
    .B(_132_),
    .C(_001_),
    .X(_003_));
 sky130_fd_sc_hd__maj3_1 _200_ (.A(acc_r[1]),
    .B(_109_),
    .C(_122_),
    .X(_004_));
 sky130_fd_sc_hd__xnor2_1 _201_ (.A(acc_r[2]),
    .B(_002_),
    .Y(_005_));
 sky130_fd_sc_hd__xnor2_1 _202_ (.A(_004_),
    .B(_005_),
    .Y(_006_));
 sky130_fd_sc_hd__nand2_1 _203_ (.A(_126_),
    .B(_006_),
    .Y(_007_));
 sky130_fd_sc_hd__lpflow_inputiso1p_1 _204_ (.A(_126_),
    .SLEEP(_006_),
    .X(_008_));
 sky130_fd_sc_hd__nand3_1 _205_ (.A(en),
    .B(_007_),
    .C(_008_),
    .Y(_009_));
 sky130_fd_sc_hd__o21ai_0 _206_ (.A1(en),
    .A2(_002_),
    .B1(_009_),
    .Y(_000_[2]));
 sky130_fd_sc_hd__o21a_1 _207_ (.A1(_095_),
    .A2(_128_),
    .B1(_093_),
    .X(_010_));
 sky130_fd_sc_hd__nor3_1 _208_ (.A(_093_),
    .B(_095_),
    .C(_128_),
    .Y(_011_));
 sky130_fd_sc_hd__nand3_1 _209_ (.A(_093_),
    .B(_094_),
    .C(_102_),
    .Y(_012_));
 sky130_fd_sc_hd__o22ai_1 _210_ (.A1(_074_),
    .A2(_091_),
    .B1(_093_),
    .B2(_120_),
    .Y(_013_));
 sky130_fd_sc_hd__a31oi_1 _211_ (.A1(_078_),
    .A2(_103_),
    .A3(_012_),
    .B1(_013_),
    .Y(_014_));
 sky130_fd_sc_hd__o31ai_1 _212_ (.A1(_115_),
    .A2(_010_),
    .A3(_011_),
    .B1(_014_),
    .Y(_015_));
 sky130_fd_sc_hd__nand2_1 _213_ (.A(_071_),
    .B(_015_),
    .Y(_016_));
 sky130_fd_sc_hd__maj3_1 _214_ (.A(acc_r[2]),
    .B(_003_),
    .C(_004_),
    .X(_017_));
 sky130_fd_sc_hd__xor2_1 _215_ (.A(acc_r[3]),
    .B(_015_),
    .X(_018_));
 sky130_fd_sc_hd__xnor2_1 _216_ (.A(_017_),
    .B(_018_),
    .Y(_019_));
 sky130_fd_sc_hd__nand2_1 _217_ (.A(_008_),
    .B(_019_),
    .Y(_020_));
 sky130_fd_sc_hd__nor2_1 _218_ (.A(_008_),
    .B(_019_),
    .Y(_021_));
 sky130_fd_sc_hd__nand2_1 _219_ (.A(en),
    .B(_020_),
    .Y(_022_));
 sky130_fd_sc_hd__o21ai_0 _220_ (.A1(_021_),
    .A2(_022_),
    .B1(_016_),
    .Y(_000_[3]));
 sky130_fd_sc_hd__o21a_1 _221_ (.A1(_092_),
    .A2(_010_),
    .B1(_090_),
    .X(_023_));
 sky130_fd_sc_hd__nor3_1 _222_ (.A(_090_),
    .B(_092_),
    .C(_010_),
    .Y(_024_));
 sky130_fd_sc_hd__nand3_1 _223_ (.A(_090_),
    .B(_091_),
    .C(_103_),
    .Y(_025_));
 sky130_fd_sc_hd__o22ai_1 _224_ (.A1(_074_),
    .A2(_088_),
    .B1(_090_),
    .B2(_120_),
    .Y(_026_));
 sky130_fd_sc_hd__a31oi_1 _225_ (.A1(_078_),
    .A2(_104_),
    .A3(_025_),
    .B1(_026_),
    .Y(_027_));
 sky130_fd_sc_hd__o31ai_1 _226_ (.A1(_115_),
    .A2(_023_),
    .A3(_024_),
    .B1(_027_),
    .Y(_028_));
 sky130_fd_sc_hd__maj3_1 _227_ (.A(acc_r[3]),
    .B(_015_),
    .C(_017_),
    .X(_029_));
 sky130_fd_sc_hd__xor2_1 _228_ (.A(acc_r[4]),
    .B(_028_),
    .X(_030_));
 sky130_fd_sc_hd__xnor2_1 _229_ (.A(_029_),
    .B(_030_),
    .Y(_031_));
 sky130_fd_sc_hd__o21ai_0 _230_ (.A1(_008_),
    .A2(_019_),
    .B1(_031_),
    .Y(_032_));
 sky130_fd_sc_hd__nor4_1 _231_ (.A(_126_),
    .B(_006_),
    .C(_019_),
    .D(_031_),
    .Y(_033_));
 sky130_fd_sc_hd__nor2_1 _232_ (.A(_071_),
    .B(_033_),
    .Y(_034_));
 sky130_fd_sc_hd__a22o_1 _233_ (.A1(_071_),
    .A2(_028_),
    .B1(_032_),
    .B2(_034_),
    .X(_000_[4]));
 sky130_fd_sc_hd__nor3_1 _234_ (.A(_087_),
    .B(_089_),
    .C(_023_),
    .Y(_035_));
 sky130_fd_sc_hd__o21a_1 _235_ (.A1(_089_),
    .A2(_023_),
    .B1(_087_),
    .X(_036_));
 sky130_fd_sc_hd__nor3_1 _236_ (.A(_115_),
    .B(_035_),
    .C(_036_),
    .Y(_037_));
 sky130_fd_sc_hd__nand3_1 _237_ (.A(_087_),
    .B(_088_),
    .C(_104_),
    .Y(_038_));
 sky130_fd_sc_hd__and3_1 _238_ (.A(_078_),
    .B(_105_),
    .C(_038_),
    .X(_039_));
 sky130_fd_sc_hd__o22ai_1 _239_ (.A1(_074_),
    .A2(_085_),
    .B1(_087_),
    .B2(_120_),
    .Y(_040_));
 sky130_fd_sc_hd__nor3_1 _240_ (.A(_037_),
    .B(_039_),
    .C(_040_),
    .Y(_041_));
 sky130_fd_sc_hd__or3_1 _241_ (.A(_037_),
    .B(_039_),
    .C(_040_),
    .X(_042_));
 sky130_fd_sc_hd__maj3_1 _242_ (.A(acc_r[4]),
    .B(_028_),
    .C(_029_),
    .X(_043_));
 sky130_fd_sc_hd__xnor2_1 _243_ (.A(acc_r[5]),
    .B(_041_),
    .Y(_044_));
 sky130_fd_sc_hd__xnor2_1 _244_ (.A(_043_),
    .B(_044_),
    .Y(_045_));
 sky130_fd_sc_hd__nand2b_1 _245_ (.A_N(_033_),
    .B(_045_),
    .Y(_046_));
 sky130_fd_sc_hd__nand2b_1 _246_ (.A_N(_045_),
    .B(_033_),
    .Y(_047_));
 sky130_fd_sc_hd__nand3_1 _247_ (.A(en),
    .B(_046_),
    .C(_047_),
    .Y(_048_));
 sky130_fd_sc_hd__o21ai_0 _248_ (.A1(en),
    .A2(_041_),
    .B1(_048_),
    .Y(_000_[5]));
 sky130_fd_sc_hd__maj3_1 _249_ (.A(acc_r[5]),
    .B(_042_),
    .C(_043_),
    .X(_049_));
 sky130_fd_sc_hd__nor3_1 _250_ (.A(_084_),
    .B(_086_),
    .C(_036_),
    .Y(_050_));
 sky130_fd_sc_hd__o21ai_0 _251_ (.A1(_086_),
    .A2(_036_),
    .B1(_084_),
    .Y(_051_));
 sky130_fd_sc_hd__or3b_1 _252_ (.A(_115_),
    .B(_050_),
    .C_N(_051_),
    .X(_052_));
 sky130_fd_sc_hd__nand3_1 _253_ (.A(_084_),
    .B(_085_),
    .C(_105_),
    .Y(_053_));
 sky130_fd_sc_hd__o22ai_1 _254_ (.A1(_074_),
    .A2(_082_),
    .B1(_084_),
    .B2(_120_),
    .Y(_054_));
 sky130_fd_sc_hd__a31oi_1 _255_ (.A1(_078_),
    .A2(_106_),
    .A3(_053_),
    .B1(_054_),
    .Y(_055_));
 sky130_fd_sc_hd__nand2_1 _256_ (.A(_052_),
    .B(_055_),
    .Y(_056_));
 sky130_fd_sc_hd__xnor3_1 _257_ (.A(acc_r[6]),
    .B(_049_),
    .C(_056_),
    .X(_057_));
 sky130_fd_sc_hd__nor3b_1 _258_ (.A(_045_),
    .B(_057_),
    .C_N(_033_),
    .Y(_058_));
 sky130_fd_sc_hd__xnor2_1 _259_ (.A(_047_),
    .B(_057_),
    .Y(_059_));
 sky130_fd_sc_hd__nor2_1 _260_ (.A(en),
    .B(_056_),
    .Y(_060_));
 sky130_fd_sc_hd__a21oi_1 _261_ (.A1(en),
    .A2(_059_),
    .B1(_060_),
    .Y(_000_[6]));
 sky130_fd_sc_hd__a21o_1 _262_ (.A1(_083_),
    .A2(_051_),
    .B1(_081_),
    .X(_061_));
 sky130_fd_sc_hd__nand3_1 _263_ (.A(_081_),
    .B(_083_),
    .C(_051_),
    .Y(_062_));
 sky130_fd_sc_hd__a21oi_1 _264_ (.A1(_061_),
    .A2(_062_),
    .B1(_115_),
    .Y(_063_));
 sky130_fd_sc_hd__and3_1 _265_ (.A(_081_),
    .B(_082_),
    .C(_106_),
    .X(_064_));
 sky130_fd_sc_hd__nor4_1 _266_ (.A(op_r[0]),
    .B(op_r[1]),
    .C(_107_),
    .D(_064_),
    .Y(_065_));
 sky130_fd_sc_hd__o22ai_1 _267_ (.A1(_074_),
    .A2(_080_),
    .B1(_081_),
    .B2(_120_),
    .Y(_066_));
 sky130_fd_sc_hd__nor3_1 _268_ (.A(_063_),
    .B(_065_),
    .C(_066_),
    .Y(_067_));
 sky130_fd_sc_hd__maj3_1 _269_ (.A(acc_r[6]),
    .B(_049_),
    .C(_056_),
    .X(_068_));
 sky130_fd_sc_hd__xnor2_1 _270_ (.A(acc_r[7]),
    .B(_067_),
    .Y(_069_));
 sky130_fd_sc_hd__xnor3_1 _271_ (.A(_058_),
    .B(_068_),
    .C(_069_),
    .X(_070_));
 sky130_fd_sc_hd__mux2i_1 _272_ (.A0(_067_),
    .A1(_070_),
    .S(en),
    .Y(_000_[7]));
 sky130_fd_sc_hd__sdfxtp_1 _273_ (.CLK(clk),
    .D(acc_r[0]),
    .SCD(scan_in_3),
    .SCE(scan_enable_0),
    .Q(result[0]));
 sky130_fd_sc_hd__sdfxtp_1 _274_ (.CLK(clk),
    .D(acc_r[1]),
    .SCD(result[0]),
    .SCE(scan_enable_0),
    .Q(result[1]));
 sky130_fd_sc_hd__sdfxtp_1 _275_ (.CLK(clk),
    .D(acc_r[2]),
    .SCD(result[3]),
    .SCE(scan_enable_0),
    .Q(result[2]));
 sky130_fd_sc_hd__sdfxtp_1 _276_ (.CLK(clk),
    .D(acc_r[3]),
    .SCD(result[1]),
    .SCE(scan_enable_0),
    .Q(result[3]));
 sky130_fd_sc_hd__sdfxtp_1 _277_ (.CLK(clk),
    .D(acc_r[4]),
    .SCD(result[2]),
    .SCE(scan_enable_0),
    .Q(result[4]));
 sky130_fd_sc_hd__sdfxtp_1 _278_ (.CLK(clk),
    .D(acc_r[5]),
    .SCD(result[4]),
    .SCE(scan_enable_0),
    .Q(result[5]));
 sky130_fd_sc_hd__sdfxtp_1 _279_ (.CLK(clk),
    .D(acc_r[6]),
    .SCD(result[5]),
    .SCE(scan_enable_0),
    .Q(result[6]));
 sky130_fd_sc_hd__sdfxtp_1 _280_ (.CLK(clk),
    .D(acc_r[7]),
    .SCD(acc_r[5]),
    .SCE(scan_enable_0),
    .Q(result[7]));
 sky130_fd_sc_hd__sdfxtp_1 _281_ (.CLK(clk),
    .D(_000_[0]),
    .SCD(scan_in_2),
    .SCE(scan_enable_0),
    .Q(acc_r[0]));
 sky130_fd_sc_hd__sdfxtp_1 _282_ (.CLK(clk),
    .D(_000_[1]),
    .SCD(acc_r[0]),
    .SCE(scan_enable_0),
    .Q(acc_r[1]));
 sky130_fd_sc_hd__sdfxtp_1 _283_ (.CLK(clk),
    .D(_000_[2]),
    .SCD(acc_r[1]),
    .SCE(scan_enable_0),
    .Q(acc_r[2]));
 sky130_fd_sc_hd__sdfxtp_1 _284_ (.CLK(clk),
    .D(_000_[3]),
    .SCD(acc_r[2]),
    .SCE(scan_enable_0),
    .Q(acc_r[3]));
 sky130_fd_sc_hd__sdfxtp_1 _285_ (.CLK(clk),
    .D(_000_[4]),
    .SCD(acc_r[3]),
    .SCE(scan_enable_0),
    .Q(acc_r[4]));
 sky130_fd_sc_hd__sdfxtp_1 _286_ (.CLK(clk),
    .D(_000_[5]),
    .SCD(acc_r[4]),
    .SCE(scan_enable_0),
    .Q(acc_r[5]));
 sky130_fd_sc_hd__sdfxtp_1 _287_ (.CLK(clk),
    .D(_000_[6]),
    .SCD(acc_r[7]),
    .SCE(scan_enable_0),
    .Q(acc_r[6]));
 sky130_fd_sc_hd__sdfxtp_1 _288_ (.CLK(clk),
    .D(_000_[7]),
    .SCD(result[7]),
    .SCE(scan_enable_0),
    .Q(acc_r[7]));
 sky130_fd_sc_hd__sdfxtp_1 _289_ (.CLK(clk),
    .D(a[0]),
    .SCD(scan_in_1),
    .SCE(scan_enable_0),
    .Q(a_r[0]));
 sky130_fd_sc_hd__sdfxtp_1 _290_ (.CLK(clk),
    .D(a[1]),
    .SCD(a_r[3]),
    .SCE(scan_enable_0),
    .Q(a_r[1]));
 sky130_fd_sc_hd__sdfxtp_1 _291_ (.CLK(clk),
    .D(a[2]),
    .SCD(b_r[0]),
    .SCE(scan_enable_0),
    .Q(a_r[2]));
 sky130_fd_sc_hd__sdfxtp_1 _292_ (.CLK(clk),
    .D(a[3]),
    .SCD(a_r[5]),
    .SCE(scan_enable_0),
    .Q(a_r[3]));
 sky130_fd_sc_hd__sdfxtp_1 _293_ (.CLK(clk),
    .D(a[4]),
    .SCD(a_r[7]),
    .SCE(scan_enable_0),
    .Q(a_r[4]));
 sky130_fd_sc_hd__sdfxtp_1 _294_ (.CLK(clk),
    .D(a[5]),
    .SCD(a_r[6]),
    .SCE(scan_enable_0),
    .Q(a_r[5]));
 sky130_fd_sc_hd__sdfxtp_1 _295_ (.CLK(clk),
    .D(a[6]),
    .SCD(a_r[4]),
    .SCE(scan_enable_0),
    .Q(a_r[6]));
 sky130_fd_sc_hd__sdfxtp_1 _296_ (.CLK(clk),
    .D(a[7]),
    .SCD(a_r[2]),
    .SCE(scan_enable_0),
    .Q(a_r[7]));
 sky130_fd_sc_hd__sdfxtp_1 _297_ (.CLK(clk),
    .D(b[0]),
    .SCD(a_r[0]),
    .SCE(scan_enable_0),
    .Q(b_r[0]));
 sky130_fd_sc_hd__sdfxtp_1 _298_ (.CLK(clk),
    .D(b[1]),
    .SCD(scan_in_0),
    .SCE(scan_enable_0),
    .Q(b_r[1]));
 sky130_fd_sc_hd__sdfxtp_1 _299_ (.CLK(clk),
    .D(b[2]),
    .SCD(b_r[1]),
    .SCE(scan_enable_0),
    .Q(b_r[2]));
 sky130_fd_sc_hd__sdfxtp_1 _300_ (.CLK(clk),
    .D(b[3]),
    .SCD(b_r[4]),
    .SCE(scan_enable_0),
    .Q(b_r[3]));
 sky130_fd_sc_hd__sdfxtp_1 _301_ (.CLK(clk),
    .D(b[4]),
    .SCD(b_r[5]),
    .SCE(scan_enable_0),
    .Q(b_r[4]));
 sky130_fd_sc_hd__sdfxtp_1 _302_ (.CLK(clk),
    .D(b[5]),
    .SCD(b_r[6]),
    .SCE(scan_enable_0),
    .Q(b_r[5]));
 sky130_fd_sc_hd__sdfxtp_1 _303_ (.CLK(clk),
    .D(b[6]),
    .SCD(b_r[7]),
    .SCE(scan_enable_0),
    .Q(b_r[6]));
 sky130_fd_sc_hd__sdfxtp_1 _304_ (.CLK(clk),
    .D(b[7]),
    .SCD(op_r[1]),
    .SCE(scan_enable_0),
    .Q(b_r[7]));
 sky130_fd_sc_hd__sdfxtp_1 _305_ (.CLK(clk),
    .D(op[0]),
    .SCD(b_r[2]),
    .SCE(scan_enable_0),
    .Q(op_r[0]));
 sky130_fd_sc_hd__sdfxtp_1 _306_ (.CLK(clk),
    .D(op[1]),
    .SCD(op_r[0]),
    .SCE(scan_enable_0),
    .Q(op_r[1]));
 assign scan_out_0 = b_r[3];
 assign scan_out_1 = a_r[1];
 assign scan_out_2 = acc_r[6];
endmodule
