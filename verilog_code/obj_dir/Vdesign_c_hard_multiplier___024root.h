// Verilated -*- C++ -*-
// DESCRIPTION: Verilator output: Design internal header
// See Vdesign_c_hard_multiplier.h for the primary calling header

#ifndef VERILATED_VDESIGN_C_HARD_MULTIPLIER___024ROOT_H_
#define VERILATED_VDESIGN_C_HARD_MULTIPLIER___024ROOT_H_  // guard

#include "verilated.h"


class Vdesign_c_hard_multiplier__Syms;

class alignas(VL_CACHE_LINE_BYTES) Vdesign_c_hard_multiplier___024root final {
  public:

    // DESIGN SPECIFIC STATE
    VL_IN8(clk,0,0);
    VL_IN8(rst,0,0);
    VL_IN8(act_in,7,0);
    CData/*0:0*/ __Vtrigprevexpr___TOP__clk__0;
    CData/*0:0*/ __Vtrigprevexpr___TOP__rst__0;
    CData/*7:0*/ __Vtrigprevexpr___TOP__act_in__0;
    CData/*0:0*/ __VicoDidInit;
    CData/*0:0*/ __Vtrigprevexpr___TOP__clk__1;
    VL_IN16(layer_rom_addr,9,0);
    SData/*9:0*/ __Vtrigprevexpr___TOP__layer_rom_addr__0;
    VL_OUT(mac_accumulator,31,0);
    IData/*31:0*/ design_a_top__DOT__core_mult__DOT__p0_wide;
    IData/*31:0*/ design_a_top__DOT__core_mult__DOT__p1_shift;
    VlUnpacked<SData/*11:0*/, 1024> design_a_top__DOT__weight_mem;
    VlUnpacked<QData/*63:0*/, 1> __VstlTriggered;
    VlUnpacked<QData/*63:0*/, 2> __VicoTriggered;
    VlUnpacked<QData/*63:0*/, 1> __VactTriggered;
    VlUnpacked<QData/*63:0*/, 1> __VnbaTriggered;

    // INTERNAL VARIABLES
    Vdesign_c_hard_multiplier__Syms* vlSymsp;
    const char* vlNamep;

    // CONSTRUCTORS
    Vdesign_c_hard_multiplier___024root(Vdesign_c_hard_multiplier__Syms* symsp, const char* namep);
    ~Vdesign_c_hard_multiplier___024root();
    VL_UNCOPYABLE(Vdesign_c_hard_multiplier___024root);

    // INTERNAL METHODS
    void __Vconfigure(bool first);
};


#endif  // guard
