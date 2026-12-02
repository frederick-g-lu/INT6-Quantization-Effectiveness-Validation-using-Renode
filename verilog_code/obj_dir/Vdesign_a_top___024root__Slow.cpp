// Verilated -*- C++ -*-
// DESCRIPTION: Verilator output: Design implementation internals
// See Vdesign_a_top.h for the primary calling header

#include "Vdesign_a_top__pch.h"

void Vdesign_a_top___024root___ctor_var_reset(Vdesign_a_top___024root* vlSelf);

Vdesign_a_top___024root::Vdesign_a_top___024root(Vdesign_a_top__Syms* symsp, const char* namep)
 {
    vlSymsp = symsp;
    vlNamep = strdup(namep);
    // Reset structure values
    Vdesign_a_top___024root___ctor_var_reset(this);
}

void Vdesign_a_top___024root::__Vconfigure(bool first) {
    (void)first;  // Prevent unused variable warning
}

Vdesign_a_top___024root::~Vdesign_a_top___024root() {
    VL_DO_DANGLING(std::free(const_cast<char*>(vlNamep)), vlNamep);
}
