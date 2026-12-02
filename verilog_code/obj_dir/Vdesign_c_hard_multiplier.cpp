// Verilated -*- C++ -*-
// DESCRIPTION: Verilator output: Model implementation (design independent parts)

#include "Vdesign_c_hard_multiplier__pch.h"

//============================================================
// Constructors

Vdesign_c_hard_multiplier::Vdesign_c_hard_multiplier(VerilatedContext* _vcontextp__, const char* _vcname__)
    : VerilatedModel{*_vcontextp__}
    , vlSymsp{new Vdesign_c_hard_multiplier__Syms(contextp(), _vcname__, this)}
    , m_evalLoop{*this, /*convergeLimit:*/ 10000}
    , clk{vlSymsp->TOP.clk}
    , rst{vlSymsp->TOP.rst}
    , act_in{vlSymsp->TOP.act_in}
    , layer_rom_addr{vlSymsp->TOP.layer_rom_addr}
    , mac_accumulator{vlSymsp->TOP.mac_accumulator}
    , rootp{&(vlSymsp->TOP)}
{
    // Register model with the context
    contextp()->addModel(this);
}

Vdesign_c_hard_multiplier::Vdesign_c_hard_multiplier(const char* _vcname__)
    : Vdesign_c_hard_multiplier(Verilated::threadContextp(), _vcname__)
{
}

//============================================================
// Destructor

Vdesign_c_hard_multiplier::~Vdesign_c_hard_multiplier() {
    delete vlSymsp;
}

//============================================================
// Evaluation function

#ifdef VL_DEBUG
void Vdesign_c_hard_multiplier___024root___eval_debug_assertions(Vdesign_c_hard_multiplier___024root* vlSelf);
#endif  // VL_DEBUG
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_static(Vdesign_c_hard_multiplier___024root* vlSelf);
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_initial(Vdesign_c_hard_multiplier___024root* vlSelf);
VL_ATTR_COLD bool Vdesign_c_hard_multiplier___024root___eval_stl(Vdesign_c_hard_multiplier___024root* vlSelf, CData/*0:0*/ firstIteration);
void Vdesign_c_hard_multiplier___024root___eval_sample(Vdesign_c_hard_multiplier___024root* vlSelf);
bool Vdesign_c_hard_multiplier___024root___eval_ico(Vdesign_c_hard_multiplier___024root* vlSelf, CData/*0:0*/ firstIteration);
bool Vdesign_c_hard_multiplier___024root___eval_act(Vdesign_c_hard_multiplier___024root* vlSelf);
bool Vdesign_c_hard_multiplier___024root___eval_inact(Vdesign_c_hard_multiplier___024root* vlSelf);
bool Vdesign_c_hard_multiplier___024root___eval_nba(Vdesign_c_hard_multiplier___024root* vlSelf);
bool Vdesign_c_hard_multiplier___024root___eval_obs(Vdesign_c_hard_multiplier___024root* vlSelf);
bool Vdesign_c_hard_multiplier___024root___eval_react(Vdesign_c_hard_multiplier___024root* vlSelf);
void Vdesign_c_hard_multiplier___024root___eval_postponed(Vdesign_c_hard_multiplier___024root* vlSelf);
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_final(Vdesign_c_hard_multiplier___024root* vlSelf);
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__stl(Vdesign_c_hard_multiplier___024root* vlSelf);
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__ico(Vdesign_c_hard_multiplier___024root* vlSelf);
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__act(Vdesign_c_hard_multiplier___024root* vlSelf);
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__nba(Vdesign_c_hard_multiplier___024root* vlSelf);
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__obs(Vdesign_c_hard_multiplier___024root* vlSelf);
VL_ATTR_COLD void Vdesign_c_hard_multiplier___024root___eval_dump_triggers__react(Vdesign_c_hard_multiplier___024root* vlSelf);

void Vdesign_c_hard_multiplier::eval_step() {
    VL_DEBUG_IF(VL_DBG_MSGF("+++++TOP Evaluate Vdesign_c_hard_multiplier::eval_step\n"); );
    m_evalLoop.eval();
}

void Vdesign_c_hard_multiplier::evalBegin() {
#ifdef VL_DEBUG
    // Debug assertions
    Vdesign_c_hard_multiplier___024root___eval_debug_assertions(&(vlSymsp->TOP));
#endif  // VL_DEBUG
    vlSymsp->__Vm_deleter.deleteAll();
}

void Vdesign_c_hard_multiplier::evalEnd() {
    // Evaluate cleanup
    Verilated::endOfEval(vlSymsp->__Vm_evalMsgQp);
}

void Vdesign_c_hard_multiplier::evalStatic() {
    Vdesign_c_hard_multiplier___024root___eval_static(&(vlSymsp->TOP));
}

void Vdesign_c_hard_multiplier::evalInitial() {
    Vdesign_c_hard_multiplier___024root___eval_initial(&(vlSymsp->TOP));
}

bool Vdesign_c_hard_multiplier::evalStl(bool firstIteration) {
    return Vdesign_c_hard_multiplier___024root___eval_stl(&(vlSymsp->TOP), firstIteration);
}

void Vdesign_c_hard_multiplier::evalSample() {
    Vdesign_c_hard_multiplier___024root___eval_sample(&(vlSymsp->TOP));
}

bool Vdesign_c_hard_multiplier::evalIco(bool firstIteration) {
    return Vdesign_c_hard_multiplier___024root___eval_ico(&(vlSymsp->TOP), firstIteration);
}

bool Vdesign_c_hard_multiplier::evalAct() {
    return Vdesign_c_hard_multiplier___024root___eval_act(&(vlSymsp->TOP));
}

bool Vdesign_c_hard_multiplier::evalInact() {
    return Vdesign_c_hard_multiplier___024root___eval_inact(&(vlSymsp->TOP));
}

bool Vdesign_c_hard_multiplier::evalNba() {
    return Vdesign_c_hard_multiplier___024root___eval_nba(&(vlSymsp->TOP));
}

bool Vdesign_c_hard_multiplier::evalObs() {
    return Vdesign_c_hard_multiplier___024root___eval_obs(&(vlSymsp->TOP));
}

bool Vdesign_c_hard_multiplier::evalReact() {
    return Vdesign_c_hard_multiplier___024root___eval_react(&(vlSymsp->TOP));
}

void Vdesign_c_hard_multiplier::evalPostponed() {
    Vdesign_c_hard_multiplier___024root___eval_postponed(&(vlSymsp->TOP));
}

void Vdesign_c_hard_multiplier::evalFinal() {
    Vdesign_c_hard_multiplier___024root___eval_final(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier::dumpTriggersStl() {
    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__stl(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier::dumpTriggersIco() {
    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__ico(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier::dumpTriggersAct() {
    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__act(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier::dumpTriggersNba() {
    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__nba(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier::dumpTriggersObs() {
    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__obs(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_c_hard_multiplier::dumpTriggersReact() {
    Vdesign_c_hard_multiplier___024root___eval_dump_triggers__react(&(vlSymsp->TOP));
}

//============================================================
// Events and timing
bool Vdesign_c_hard_multiplier::eventsPending() { return false; }

uint64_t Vdesign_c_hard_multiplier::nextTimeSlot() {
    VL_FATAL_MT(__FILE__, __LINE__, "", "No delays in the design");
    return 0;
}

//============================================================
// Utilities

const char* Vdesign_c_hard_multiplier::name() const {
    return vlSymsp->name();
}

//============================================================
// Invoke final blocks

VL_ATTR_COLD void Vdesign_c_hard_multiplier::final() {
    contextp()->executingFinal(true);
    evalFinal();
    contextp()->executingFinal(false);
}

//============================================================
// Implementations of abstract methods from VerilatedModel

const char* Vdesign_c_hard_multiplier::hierName() const { return vlSymsp->name(); }
const char* Vdesign_c_hard_multiplier::modelName() const { return "Vdesign_c_hard_multiplier"; }
unsigned Vdesign_c_hard_multiplier::threads() const { return 1; }
void Vdesign_c_hard_multiplier::prepareClone() const { contextp()->prepareClone(); }
void Vdesign_c_hard_multiplier::atClone() const {
    contextp()->threadPoolpOnClone();
}
