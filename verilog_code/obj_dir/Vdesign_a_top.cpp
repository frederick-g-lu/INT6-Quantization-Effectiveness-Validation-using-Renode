// Verilated -*- C++ -*-
// DESCRIPTION: Verilator output: Model implementation (design independent parts)

#include "Vdesign_a_top__pch.h"

//============================================================
// Constructors

Vdesign_a_top::Vdesign_a_top(VerilatedContext* _vcontextp__, const char* _vcname__)
    : VerilatedModel{*_vcontextp__}
    , vlSymsp{new Vdesign_a_top__Syms(contextp(), _vcname__, this)}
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

Vdesign_a_top::Vdesign_a_top(const char* _vcname__)
    : Vdesign_a_top(Verilated::threadContextp(), _vcname__)
{
}

//============================================================
// Destructor

Vdesign_a_top::~Vdesign_a_top() {
    delete vlSymsp;
}

//============================================================
// Evaluation function

#ifdef VL_DEBUG
void Vdesign_a_top___024root___eval_debug_assertions(Vdesign_a_top___024root* vlSelf);
#endif  // VL_DEBUG
VL_ATTR_COLD void Vdesign_a_top___024root___eval_static(Vdesign_a_top___024root* vlSelf);
VL_ATTR_COLD void Vdesign_a_top___024root___eval_initial(Vdesign_a_top___024root* vlSelf);
VL_ATTR_COLD bool Vdesign_a_top___024root___eval_stl(Vdesign_a_top___024root* vlSelf, CData/*0:0*/ firstIteration);
void Vdesign_a_top___024root___eval_sample(Vdesign_a_top___024root* vlSelf);
bool Vdesign_a_top___024root___eval_ico(Vdesign_a_top___024root* vlSelf, CData/*0:0*/ firstIteration);
bool Vdesign_a_top___024root___eval_act(Vdesign_a_top___024root* vlSelf);
bool Vdesign_a_top___024root___eval_inact(Vdesign_a_top___024root* vlSelf);
bool Vdesign_a_top___024root___eval_nba(Vdesign_a_top___024root* vlSelf);
bool Vdesign_a_top___024root___eval_obs(Vdesign_a_top___024root* vlSelf);
bool Vdesign_a_top___024root___eval_react(Vdesign_a_top___024root* vlSelf);
void Vdesign_a_top___024root___eval_postponed(Vdesign_a_top___024root* vlSelf);
VL_ATTR_COLD void Vdesign_a_top___024root___eval_final(Vdesign_a_top___024root* vlSelf);
VL_ATTR_COLD void Vdesign_a_top___024root___eval_dump_triggers__stl(Vdesign_a_top___024root* vlSelf);
VL_ATTR_COLD void Vdesign_a_top___024root___eval_dump_triggers__ico(Vdesign_a_top___024root* vlSelf);
VL_ATTR_COLD void Vdesign_a_top___024root___eval_dump_triggers__act(Vdesign_a_top___024root* vlSelf);
VL_ATTR_COLD void Vdesign_a_top___024root___eval_dump_triggers__nba(Vdesign_a_top___024root* vlSelf);
VL_ATTR_COLD void Vdesign_a_top___024root___eval_dump_triggers__obs(Vdesign_a_top___024root* vlSelf);
VL_ATTR_COLD void Vdesign_a_top___024root___eval_dump_triggers__react(Vdesign_a_top___024root* vlSelf);

void Vdesign_a_top::eval_step() {
    VL_DEBUG_IF(VL_DBG_MSGF("+++++TOP Evaluate Vdesign_a_top::eval_step\n"); );
    m_evalLoop.eval();
}

void Vdesign_a_top::evalBegin() {
#ifdef VL_DEBUG
    // Debug assertions
    Vdesign_a_top___024root___eval_debug_assertions(&(vlSymsp->TOP));
#endif  // VL_DEBUG
    vlSymsp->__Vm_deleter.deleteAll();
}

void Vdesign_a_top::evalEnd() {
    // Evaluate cleanup
    Verilated::endOfEval(vlSymsp->__Vm_evalMsgQp);
}

void Vdesign_a_top::evalStatic() {
    Vdesign_a_top___024root___eval_static(&(vlSymsp->TOP));
}

void Vdesign_a_top::evalInitial() {
    Vdesign_a_top___024root___eval_initial(&(vlSymsp->TOP));
}

bool Vdesign_a_top::evalStl(bool firstIteration) {
    return Vdesign_a_top___024root___eval_stl(&(vlSymsp->TOP), firstIteration);
}

void Vdesign_a_top::evalSample() {
    Vdesign_a_top___024root___eval_sample(&(vlSymsp->TOP));
}

bool Vdesign_a_top::evalIco(bool firstIteration) {
    return Vdesign_a_top___024root___eval_ico(&(vlSymsp->TOP), firstIteration);
}

bool Vdesign_a_top::evalAct() {
    return Vdesign_a_top___024root___eval_act(&(vlSymsp->TOP));
}

bool Vdesign_a_top::evalInact() {
    return Vdesign_a_top___024root___eval_inact(&(vlSymsp->TOP));
}

bool Vdesign_a_top::evalNba() {
    return Vdesign_a_top___024root___eval_nba(&(vlSymsp->TOP));
}

bool Vdesign_a_top::evalObs() {
    return Vdesign_a_top___024root___eval_obs(&(vlSymsp->TOP));
}

bool Vdesign_a_top::evalReact() {
    return Vdesign_a_top___024root___eval_react(&(vlSymsp->TOP));
}

void Vdesign_a_top::evalPostponed() {
    Vdesign_a_top___024root___eval_postponed(&(vlSymsp->TOP));
}

void Vdesign_a_top::evalFinal() {
    Vdesign_a_top___024root___eval_final(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_a_top::dumpTriggersStl() {
    Vdesign_a_top___024root___eval_dump_triggers__stl(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_a_top::dumpTriggersIco() {
    Vdesign_a_top___024root___eval_dump_triggers__ico(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_a_top::dumpTriggersAct() {
    Vdesign_a_top___024root___eval_dump_triggers__act(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_a_top::dumpTriggersNba() {
    Vdesign_a_top___024root___eval_dump_triggers__nba(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_a_top::dumpTriggersObs() {
    Vdesign_a_top___024root___eval_dump_triggers__obs(&(vlSymsp->TOP));
}

VL_ATTR_COLD void Vdesign_a_top::dumpTriggersReact() {
    Vdesign_a_top___024root___eval_dump_triggers__react(&(vlSymsp->TOP));
}

//============================================================
// Events and timing
bool Vdesign_a_top::eventsPending() { return false; }

uint64_t Vdesign_a_top::nextTimeSlot() {
    VL_FATAL_MT(__FILE__, __LINE__, "", "No delays in the design");
    return 0;
}

//============================================================
// Utilities

const char* Vdesign_a_top::name() const {
    return vlSymsp->name();
}

//============================================================
// Invoke final blocks

VL_ATTR_COLD void Vdesign_a_top::final() {
    contextp()->executingFinal(true);
    evalFinal();
    contextp()->executingFinal(false);
}

//============================================================
// Implementations of abstract methods from VerilatedModel

const char* Vdesign_a_top::hierName() const { return vlSymsp->name(); }
const char* Vdesign_a_top::modelName() const { return "Vdesign_a_top"; }
unsigned Vdesign_a_top::threads() const { return 1; }
void Vdesign_a_top::prepareClone() const { contextp()->prepareClone(); }
void Vdesign_a_top::atClone() const {
    contextp()->threadPoolpOnClone();
}
