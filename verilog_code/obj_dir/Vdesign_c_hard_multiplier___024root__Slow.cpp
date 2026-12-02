// Verilated -*- C++ -*-
// DESCRIPTION: Verilator output: Design implementation internals
// See Vdesign_c_hard_multiplier.h for the primary calling header

#include "Vdesign_c_hard_multiplier__pch.h"

void Vdesign_c_hard_multiplier___024root___ctor_var_reset(Vdesign_c_hard_multiplier___024root* vlSelf);

Vdesign_c_hard_multiplier___024root::Vdesign_c_hard_multiplier___024root(Vdesign_c_hard_multiplier__Syms* symsp, const char* namep)
 {
    vlSymsp = symsp;
    vlNamep = strdup(namep);
    // Reset structure values
    Vdesign_c_hard_multiplier___024root___ctor_var_reset(this);
}

void Vdesign_c_hard_multiplier___024root::__Vconfigure(bool first) {
    (void)first;  // Prevent unused variable warning
}

Vdesign_c_hard_multiplier___024root::~Vdesign_c_hard_multiplier___024root() {
    VL_DO_DANGLING(std::free(const_cast<char*>(vlNamep)), vlNamep);
}
