// Verilated -*- C++ -*-
// DESCRIPTION: Verilator output: Symbol table internal header
//
// Internal details; most calling programs do not need this header,
// unless using verilator public meta comments.

#ifndef VERILATED_VDESIGN_A_TOP__SYMS_H_
#define VERILATED_VDESIGN_A_TOP__SYMS_H_  // guard

#include "verilated.h"

// INCLUDE MODEL CLASS

#include "Vdesign_a_top.h"

// INCLUDE MODULE CLASSES
#include "Vdesign_a_top___024root.h"

// SYMS CLASS (contains all model state)
class alignas(VL_CACHE_LINE_BYTES) Vdesign_a_top__Syms final : public VerilatedSyms {
  public:
    // INTERNAL STATE
    Vdesign_a_top* const __Vm_modelp;
    VlDeleter __Vm_deleter;
    bool& __Vm_didInit;

    // MODULE INSTANCE STATE
    Vdesign_a_top___024root        TOP;

    // CONSTRUCTORS
    Vdesign_a_top__Syms(VerilatedContext* contextp, const char* namep, Vdesign_a_top* modelp);
    ~Vdesign_a_top__Syms();

    // METHODS
    const char* name() const { return TOP.vlNamep; }
};

#endif  // guard
