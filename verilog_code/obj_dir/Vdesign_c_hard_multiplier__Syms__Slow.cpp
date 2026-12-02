// Verilated -*- C++ -*-
// DESCRIPTION: Verilator output: Symbol table implementation internals

#include "Vdesign_c_hard_multiplier__pch.h"

Vdesign_c_hard_multiplier__Syms::Vdesign_c_hard_multiplier__Syms(VerilatedContext* contextp, const char* namep, Vdesign_c_hard_multiplier* modelp)
    : VerilatedSyms{contextp}
    // Setup internal state of the Syms class
    , __Vm_modelp{modelp}
    , __Vm_didInit{modelp->m_didInit}
    // Setup top module instance
    , TOP{this, namep}
{
    // Check resources
    Verilated::stackCheck(217);
    // Setup sub module instances
    // Configure time unit / time precision
    _vm_contextp__->timeunit(-9);
    _vm_contextp__->timeprecision(-12);
    // Setup each module's pointers to their submodules
    // Setup each module's pointer back to symbol table (for public functions)
    TOP.__Vconfigure(true);
}

Vdesign_c_hard_multiplier__Syms::~Vdesign_c_hard_multiplier__Syms() {
    // Tear down scopes
    // Tear down sub module instances
}
