// Verilated -*- C++ -*-
// DESCRIPTION: Verilator output: Design implementation internals
// See Vdesign_c_hard_multiplier.h for the primary calling header

#include "Vdesign_c_hard_multiplier__pch.h"

void Vdesign_c_hard_multiplier___024root___eval_sample(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_sample\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
}

#ifdef VL_DEBUG
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___dump_triggers__ico(const VlUnpacked<QData/*63:0*/, 2> &triggers, const std::string &tag);
#endif  // VL_DEBUG
bool Vdesign_c_hard_multiplier___024root___trigger_anySet__ico(const VlUnpacked<QData/*63:0*/, 2> &in);

bool Vdesign_c_hard_multiplier___024root___eval_ico(Vdesign_c_hard_multiplier___024root* vlSelf, CData/*0:0*/ firstIteration) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_ico\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Locals
    CData/*0:0*/ __VicoExecute;
    // Body
    vlSelfRef.__VicoTriggered[1U] = ((0xfffffffffffffffeULL 
                                      & vlSelfRef.__VicoTriggered[1U]) 
                                     | (IData)((IData)(firstIteration)));
    {
        // Inlined CFunc: _eval_triggers_vec__ico
        vlSelfRef.__VicoTriggered[0U] = (QData)((IData)(
                                                        (((((IData)(vlSelfRef.act_in) 
                                                            != (IData)(vlSelfRef.__Vtrigprevexpr___TOP__act_in__0)) 
                                                           << 3U) 
                                                          | (((IData)(vlSelfRef.layer_rom_addr) 
                                                              != (IData)(vlSelfRef.__Vtrigprevexpr___TOP__layer_rom_addr__0)) 
                                                             << 2U)) 
                                                         | ((((IData)(vlSelfRef.rst) 
                                                              != (IData)(vlSelfRef.__Vtrigprevexpr___TOP__rst__0)) 
                                                             << 1U) 
                                                            | ((IData)(vlSelfRef.clk) 
                                                               != (IData)(vlSelfRef.__Vtrigprevexpr___TOP__clk__0))))));
        vlSelfRef.__Vtrigprevexpr___TOP__clk__0 = vlSelfRef.clk;
        vlSelfRef.__Vtrigprevexpr___TOP__rst__0 = vlSelfRef.rst;
        vlSelfRef.__Vtrigprevexpr___TOP__layer_rom_addr__0 
            = vlSelfRef.layer_rom_addr;
        vlSelfRef.__Vtrigprevexpr___TOP__act_in__0 
            = vlSelfRef.act_in;
        if (VL_UNLIKELY(((1U & (~ (IData)(vlSelfRef.__VicoDidInit)))))) {
            vlSelfRef.__VicoDidInit = 1U;
            vlSelfRef.__VicoTriggered[0U] = (1ULL | vlSelfRef.__VicoTriggered[0U]);
            vlSelfRef.__VicoTriggered[0U] = (2ULL | vlSelfRef.__VicoTriggered[0U]);
            vlSelfRef.__VicoTriggered[0U] = (4ULL | vlSelfRef.__VicoTriggered[0U]);
            vlSelfRef.__VicoTriggered[0U] = (8ULL | vlSelfRef.__VicoTriggered[0U]);
        }
    }
#ifdef VL_DEBUG
    if (VL_UNLIKELY(vlSymsp->_vm_contextp__->debug())) {
        Vdesign_c_hard_multiplier___024root___dump_triggers__ico(vlSelfRef.__VicoTriggered, "ico"s);
    }
#endif
    __VicoExecute = Vdesign_c_hard_multiplier___024root___trigger_anySet__ico(vlSelfRef.__VicoTriggered);
    if (__VicoExecute) {
        {
            // Inlined CFunc: _eval_body__ico
            if ((0x000000000000000cULL & vlSelfRef.__VicoTriggered[0U])) {
                {
                    // Inlined CFunc: _ico_comb__TOP__0
                    IData/*31:0*/ __Vinline_0__eval_body__ico___Vinline_1__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P;
                    __Vinline_0__eval_body__ico___Vinline_1__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P = 0;
                    __Vinline_0__eval_body__ico___Vinline_1__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P 
                        = VL_MULS_III(32, (((- (IData)(
                                                       (1U 
                                                        & ((IData)(vlSelfRef.act_in) 
                                                           >> 7U)))) 
                                            << 8U) 
                                           | (IData)(vlSelfRef.act_in)), 
                                      ((((- (IData)(
                                                    (1U 
                                                     & (vlSelfRef.design_a_top__DOT__weight_mem
                                                        [vlSelfRef.layer_rom_addr] 
                                                        >> 5U)))) 
                                         << 6U) | (0x0000003fU 
                                                   & vlSelfRef.design_a_top__DOT__weight_mem
                                                   [vlSelfRef.layer_rom_addr])) 
                                       + (((- (IData)(
                                                      (1U 
                                                       & (vlSelfRef.design_a_top__DOT__weight_mem
                                                          [vlSelfRef.layer_rom_addr] 
                                                          >> 0x0000000bU)))) 
                                           << 0x00000014U) 
                                          | (0x000fc000U 
                                             & ((vlSelfRef.design_a_top__DOT__weight_mem
                                                 [vlSelfRef.layer_rom_addr] 
                                                 >> 6U) 
                                                << 0x0000000eU)))));
                    vlSelfRef.design_a_top__DOT__core_mult__DOT__p0_wide 
                        = (((- (IData)((1U & (__Vinline_0__eval_body__ico___Vinline_1__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P 
                                              >> 0x0000000dU)))) 
                            << 0x0000000eU) | (0x00003fffU 
                                               & __Vinline_0__eval_body__ico___Vinline_1__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P));
                    vlSelfRef.design_a_top__DOT__core_mult__DOT__p1_shift 
                        = VL_SHIFTRS_III(32,32,32, 
                                         (__Vinline_0__eval_body__ico___Vinline_1__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P 
                                          - vlSelfRef.design_a_top__DOT__core_mult__DOT__p0_wide), 0x0000000eU);
                }
            }
        }
    }
    return (__VicoExecute);
}

#ifdef VL_DEBUG
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___dump_triggers__act(const VlUnpacked<QData/*63:0*/, 1> &triggers, const std::string &tag);
#endif  // VL_DEBUG
void Vdesign_c_hard_multiplier___024root___trigger_orInto__act_vec_vec(VlUnpacked<QData/*63:0*/, 1> &out, const VlUnpacked<QData/*63:0*/, 1> &in);

bool Vdesign_c_hard_multiplier___024root___eval_act(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_act\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
    {
        // Inlined CFunc: _eval_triggers_vec__act
        vlSelfRef.__VactTriggered[0U] = (QData)((IData)(
                                                        ((IData)(vlSelfRef.clk) 
                                                         & (~ (IData)(vlSelfRef.__Vtrigprevexpr___TOP__clk__1)))));
        vlSelfRef.__Vtrigprevexpr___TOP__clk__1 = vlSelfRef.clk;
    }
#ifdef VL_DEBUG
    if (VL_UNLIKELY(vlSymsp->_vm_contextp__->debug())) {
        Vdesign_c_hard_multiplier___024root___dump_triggers__act(vlSelfRef.__VactTriggered, "act"s);
    }
#endif
    Vdesign_c_hard_multiplier___024root___trigger_orInto__act_vec_vec(vlSelfRef.__VnbaTriggered, vlSelfRef.__VactTriggered);
    return (0U);
}

bool Vdesign_c_hard_multiplier___024root___eval_inact(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_inact\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
    return (0U);
}

bool Vdesign_c_hard_multiplier___024root___trigger_anySet__act(const VlUnpacked<QData/*63:0*/, 1> &in);
void Vdesign_c_hard_multiplier___024root___trigger_clear__act(VlUnpacked<QData/*63:0*/, 1> &out);

bool Vdesign_c_hard_multiplier___024root___eval_nba(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_nba\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Locals
    CData/*0:0*/ __VnbaExecute;
    // Body
    __VnbaExecute = Vdesign_c_hard_multiplier___024root___trigger_anySet__act(vlSelfRef.__VnbaTriggered);
    if (__VnbaExecute) {
        {
            // Inlined CFunc: _eval_body__nba
            if ((1ULL & vlSelfRef.__VnbaTriggered[0U])) {
                {
                    // Inlined CFunc: _nba_sequent__TOP__0
                    vlSelfRef.mac_accumulator = ((IData)(vlSelfRef.rst)
                                                  ? 0U
                                                  : 
                                                 ((vlSelfRef.mac_accumulator 
                                                   + vlSelfRef.design_a_top__DOT__core_mult__DOT__p0_wide) 
                                                  + 
                                                  (((- (IData)(
                                                               (1U 
                                                                & (vlSelfRef.design_a_top__DOT__core_mult__DOT__p1_shift 
                                                                   >> 0x0000000dU)))) 
                                                    << 0x0000000eU) 
                                                   | (0x00003fffU 
                                                      & vlSelfRef.design_a_top__DOT__core_mult__DOT__p1_shift))));
                }
            }
        }
        Vdesign_c_hard_multiplier___024root___trigger_clear__act(vlSelfRef.__VnbaTriggered);
    }
    return (__VnbaExecute);
}

bool Vdesign_c_hard_multiplier___024root___eval_obs(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_obs\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
    return (0U);
}

bool Vdesign_c_hard_multiplier___024root___eval_react(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_react\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
    return (0U);
}

void Vdesign_c_hard_multiplier___024root___eval_postponed(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_postponed\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
}

bool Vdesign_c_hard_multiplier___024root___trigger_anySet__ico(const VlUnpacked<QData/*63:0*/, 2> &in) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___trigger_anySet__ico\n"); );
    // Locals
    IData/*31:0*/ n;
    // Body
    n = 0U;
    do {
        if (in[n]) {
            return (1U);
        }
        n = ((IData)(1U) + n);
    } while ((2U > n));
    return (0U);
}

bool Vdesign_c_hard_multiplier___024root___trigger_anySet__act(const VlUnpacked<QData/*63:0*/, 1> &in) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___trigger_anySet__act\n"); );
    // Locals
    IData/*31:0*/ n;
    // Body
    n = 0U;
    do {
        if (in[n]) {
            return (1U);
        }
        n = ((IData)(1U) + n);
    } while ((1U > n));
    return (0U);
}

void Vdesign_c_hard_multiplier___024root___trigger_orInto__act_vec_vec(VlUnpacked<QData/*63:0*/, 1> &out, const VlUnpacked<QData/*63:0*/, 1> &in) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___trigger_orInto__act_vec_vec\n"); );
    // Locals
    IData/*31:0*/ n;
    // Body
    n = 0U;
    do {
        out[n] = (out[n] | in[n]);
        n = ((IData)(1U) + n);
    } while ((0U >= n));
}

void Vdesign_c_hard_multiplier___024root___trigger_clear__act(VlUnpacked<QData/*63:0*/, 1> &out) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___trigger_clear__act\n"); );
    // Locals
    IData/*31:0*/ n;
    // Body
    n = 0U;
    do {
        out[n] = 0ULL;
        n = ((IData)(1U) + n);
    } while ((1U > n));
}

#ifdef VL_DEBUG
void Vdesign_c_hard_multiplier___024root___eval_debug_assertions(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_debug_assertions\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
    if (VL_UNLIKELY(((vlSelfRef.clk & 0xfeU)))) {
        Verilated::overWidthError("clk");
    }
    if (VL_UNLIKELY(((vlSelfRef.rst & 0xfeU)))) {
        Verilated::overWidthError("rst");
    }
    if (VL_UNLIKELY(((vlSelfRef.layer_rom_addr & 0xfc00U)))) {
        Verilated::overWidthError("layer_rom_addr");
    }
}
#endif  // VL_DEBUG
