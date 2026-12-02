// Verilated -*- C++ -*-
// DESCRIPTION: Verilator output: Design implementation internals
// See Vdesign_c_hard_multiplier.h for the primary calling header

#include "Vdesign_c_hard_multiplier__pch.h"

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_static(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_static\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
    vlSelfRef.__Vtrigprevexpr___TOP__clk__0 = vlSelfRef.clk;
    vlSelfRef.__Vtrigprevexpr___TOP__rst__0 = vlSelfRef.rst;
    vlSelfRef.__Vtrigprevexpr___TOP__layer_rom_addr__0 
        = vlSelfRef.layer_rom_addr;
    vlSelfRef.__Vtrigprevexpr___TOP__act_in__0 = vlSelfRef.act_in;
    vlSelfRef.__Vtrigprevexpr___TOP__clk__1 = vlSelfRef.clk;
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_initial(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_initial\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
    {
        // Inlined CFunc: _eval_initial__TOP
        VL_READMEM_N(true, 12, 1024, 0, "weights.hex"s
                     ,  &(vlSelfRef.design_a_top__DOT__weight_mem)
                     , 0, ~0ULL);
    }
}

#ifdef VL_DEBUG
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___dump_triggers__stl(const VlUnpacked<QData/*63:0*/, 1> &triggers, const std::string &tag);
#endif  // VL_DEBUG
VL_ATTR_COLD bool Vdesign_c_hard_multiplier___024root___trigger_anySet__stl(const VlUnpacked<QData/*63:0*/, 1> &in);

VL_ATTR_COLD bool Vdesign_c_hard_multiplier___024root___eval_stl(Vdesign_c_hard_multiplier___024root* vlSelf, CData/*0:0*/ firstIteration) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_stl\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Locals
    CData/*0:0*/ __VstlExecute;
    // Body
    vlSelfRef.__VstlTriggered[0U] = ((0xfffffffffffffffeULL 
                                      & vlSelfRef.__VstlTriggered[0U]) 
                                     | (IData)((IData)(firstIteration)));
#ifdef VL_DEBUG
    if (VL_UNLIKELY(vlSymsp->_vm_contextp__->debug())) {
        Vdesign_c_hard_multiplier___024root___dump_triggers__stl(vlSelfRef.__VstlTriggered, "stl"s);
    }
#endif
    __VstlExecute = Vdesign_c_hard_multiplier___024root___trigger_anySet__stl(vlSelfRef.__VstlTriggered);
    if (__VstlExecute) {
        {
            // Inlined CFunc: _eval_body__stl
            if ((1ULL & vlSelfRef.__VstlTriggered[0U])) {
                {
                    // Inlined CFunc: _ico_comb__TOP__0
                    IData/*31:0*/ __Vinline_0__eval_body__stl___Vinline_0__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P;
                    __Vinline_0__eval_body__stl___Vinline_0__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P = 0;
                    __Vinline_0__eval_body__stl___Vinline_0__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P 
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
                        = (((- (IData)((1U & (__Vinline_0__eval_body__stl___Vinline_0__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P 
                                              >> 0x0000000dU)))) 
                            << 0x0000000eU) | (0x00003fffU 
                                               & __Vinline_0__eval_body__stl___Vinline_0__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P));
                    vlSelfRef.design_a_top__DOT__core_mult__DOT__p1_shift 
                        = VL_SHIFTRS_III(32,32,32, 
                                         (__Vinline_0__eval_body__stl___Vinline_0__ico_comb__TOP__0_design_a_top__DOT__core_mult__DOT__P 
                                          - vlSelfRef.design_a_top__DOT__core_mult__DOT__p0_wide), 0x0000000eU);
                }
            }
        }
    }
    return (__VstlExecute);
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__stl(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__stl\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
#ifdef VL_DEBUG
    Vdesign_c_hard_multiplier___024root___dump_triggers__stl(vlSelfRef.__VstlTriggered, "stl"s);
#endif
}

#ifdef VL_DEBUG
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___dump_triggers__ico(const VlUnpacked<QData/*63:0*/, 2> &triggers, const std::string &tag);
#endif  // VL_DEBUG

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__ico(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__ico\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
#ifdef VL_DEBUG
    Vdesign_c_hard_multiplier___024root___dump_triggers__ico(vlSelfRef.__VicoTriggered, "ico"s);
#endif
}

#ifdef VL_DEBUG
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___dump_triggers__act(const VlUnpacked<QData/*63:0*/, 1> &triggers, const std::string &tag);
#endif  // VL_DEBUG

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__act(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__act\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
#ifdef VL_DEBUG
    Vdesign_c_hard_multiplier___024root___dump_triggers__act(vlSelfRef.__VactTriggered, "act"s);
#endif
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__nba(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__nba\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
#ifdef VL_DEBUG
    Vdesign_c_hard_multiplier___024root___dump_triggers__act(vlSelfRef.__VnbaTriggered, "nba"s);
#endif
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__obs(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__obs\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__react(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__react\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_final(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___eval_final\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
}

#ifdef VL_DEBUG
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___dump_triggers__stl(const VlUnpacked<QData/*63:0*/, 1> &triggers, const std::string &tag) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___dump_triggers__stl\n"); );
    // Body
    if ((1U & (~ (IData)(Vdesign_c_hard_multiplier___024root___trigger_anySet__stl(triggers))))) {
        VL_DBG_MSGS("         No '" + tag + "' region triggers active\n");
    }
    if ((1U & (IData)(triggers[0U]))) {
        VL_DBG_MSGS("         '" + tag + "' region trigger index 0 is active: Internal 'stl' trigger - first iteration\n");
    }
}
#endif  // VL_DEBUG

VL_ATTR_COLD bool Vdesign_c_hard_multiplier___024root___trigger_anySet__stl(const VlUnpacked<QData/*63:0*/, 1> &in) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___trigger_anySet__stl\n"); );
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

bool Vdesign_c_hard_multiplier___024root___trigger_anySet__ico(const VlUnpacked<QData/*63:0*/, 2> &in);

#ifdef VL_DEBUG
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___dump_triggers__ico(const VlUnpacked<QData/*63:0*/, 2> &triggers, const std::string &tag) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___dump_triggers__ico\n"); );
    // Body
    if ((1U & (~ (IData)(Vdesign_c_hard_multiplier___024root___trigger_anySet__ico(triggers))))) {
        VL_DBG_MSGS("         No '" + tag + "' region triggers active\n");
    }
    if ((1U & (IData)(triggers[0U]))) {
        VL_DBG_MSGS("         '" + tag + "' region trigger index 0 is active: @( clk)\n");
    }
    if ((1U & (IData)((triggers[0U] >> 1U)))) {
        VL_DBG_MSGS("         '" + tag + "' region trigger index 1 is active: @( rst)\n");
    }
    if ((1U & (IData)((triggers[0U] >> 2U)))) {
        VL_DBG_MSGS("         '" + tag + "' region trigger index 2 is active: @( layer_rom_addr)\n");
    }
    if ((1U & (IData)((triggers[0U] >> 3U)))) {
        VL_DBG_MSGS("         '" + tag + "' region trigger index 3 is active: @( act_in)\n");
    }
    if ((1U & (IData)(triggers[1U]))) {
        VL_DBG_MSGS("         '" + tag + "' region trigger index 64 is active: Internal 'ico' trigger - first iteration\n");
    }
}
#endif  // VL_DEBUG

bool Vdesign_c_hard_multiplier___024root___trigger_anySet__act(const VlUnpacked<QData/*63:0*/, 1> &in);

#ifdef VL_DEBUG
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___dump_triggers__act(const VlUnpacked<QData/*63:0*/, 1> &triggers, const std::string &tag) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___dump_triggers__act\n"); );
    // Body
    if ((1U & (~ (IData)(Vdesign_c_hard_multiplier___024root___trigger_anySet__act(triggers))))) {
        VL_DBG_MSGS("         No '" + tag + "' region triggers active\n");
    }
    if ((1U & (IData)(triggers[0U]))) {
        VL_DBG_MSGS("         '" + tag + "' region trigger index 0 is active: @(posedge clk)\n");
    }
}
#endif  // VL_DEBUG

VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___ctor_var_reset(Vdesign_c_hard_multiplier___024root* vlSelf) {
    VL_DEBUG_IF(VL_DBG_MSGF("+    Vdesign_c_hard_multiplier___024root___ctor_var_reset\n"); );
    Vdesign_c_hard_multiplier__Syms* const __restrict vlSymsp VL_ATTR_UNUSED = vlSelf->vlSymsp;
    auto& vlSelfRef = std::ref(*vlSelf).get();
    // Body
    const uint64_t __VscopeHash = VL_MURMUR64_HASH(vlSelf->vlNamep);
    vlSelf->clk = VL_SCOPED_RAND_RESET_I(1, __VscopeHash, 16707436170211756652ull);
    vlSelf->rst = VL_SCOPED_RAND_RESET_I(1, __VscopeHash, 18209466448985614591ull);
    vlSelf->layer_rom_addr = VL_SCOPED_RAND_RESET_I(10, __VscopeHash, 8493515563626854005ull);
    vlSelf->act_in = VL_SCOPED_RAND_RESET_I(8, __VscopeHash, 3492424077448558534ull);
    vlSelf->mac_accumulator = VL_SCOPED_RAND_RESET_I(32, __VscopeHash, 1140270412816065679ull);
    for (int __Vi0 = 0; __Vi0 < 1024; ++__Vi0) {
        vlSelf->design_a_top__DOT__weight_mem[__Vi0] = VL_SCOPED_RAND_RESET_I(12, __VscopeHash, 4323498014636127637ull);
    }
    vlSelf->design_a_top__DOT__core_mult__DOT__p0_wide = VL_SCOPED_RAND_RESET_I(32, __VscopeHash, 5098459870985703723ull);
    vlSelf->design_a_top__DOT__core_mult__DOT__p1_shift = VL_SCOPED_RAND_RESET_I(32, __VscopeHash, 12138779776045061863ull);
    for (int __Vi0 = 0; __Vi0 < 1; ++__Vi0) {
        vlSelf->__VstlTriggered[__Vi0] = 0;
    }
    for (int __Vi0 = 0; __Vi0 < 2; ++__Vi0) {
        vlSelf->__VicoTriggered[__Vi0] = 0;
    }
    vlSelf->__Vtrigprevexpr___TOP__clk__0 = 0;
    vlSelf->__Vtrigprevexpr___TOP__rst__0 = 0;
    vlSelf->__Vtrigprevexpr___TOP__layer_rom_addr__0 = 0;
    vlSelf->__Vtrigprevexpr___TOP__act_in__0 = 0;
    vlSelf->__VicoDidInit = 0;
    for (int __Vi0 = 0; __Vi0 < 1; ++__Vi0) {
        vlSelf->__VactTriggered[__Vi0] = 0;
    }
    vlSelf->__Vtrigprevexpr___TOP__clk__1 = 0;
    for (int __Vi0 = 0; __Vi0 < 1; ++__Vi0) {
        vlSelf->__VnbaTriggered[__Vi0] = 0;
    }
}
