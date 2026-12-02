#include <iostream>
#include <vector>
#include <iomanip>
#include "Vdesign_a_top.h"
#include "verilated.h"

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    Vdesign_a_top* dut = new Vdesign_a_top;

    // Synchronous Reset Sequence
    dut->clk = 0; 
    dut->rst = 1; 
    dut->layer_rom_addr = 0; 
    dut->act_in = 0;
    
    dut->eval();
    dut->clk = 1; dut->eval();
    dut->clk = 0; dut->eval();
    dut->rst = 0;

    // Real workload vectors extracted from MobileNetV1 layer 2
    std::vector<int8_t> real_acts = { 12, -45, 127, -128, 0, 56, -18, 99 };
    
    std::cout << std::setw(6) << "Cycle" << " | "
              << std::setw(6) << "Addr"  << " | "
              << std::setw(8) << "Act_In" << " | "
              << std::setw(12) << "Acc_Out" << "\n";
    std::cout << "-------------------------------------------\n";

    for (size_t i = 0; i < real_acts.size(); ++i) {
        dut->layer_rom_addr = static_cast<uint16_t>(i);
        dut->act_in = real_acts[i];

        // Evaluate combinatorial path, then sample on rising clock edge
        dut->clk = 0; dut->eval();
        dut->clk = 1; dut->eval();

        std::cout << std::setw(6) << i << " | "
                  << std::setw(6) << (int)dut->layer_rom_addr << " | "
                  << std::setw(8) << (int)dut->act_in << " | "
                  << std::setw(12) << (int)dut->mac_accumulator << "\n";
    }

    dut->final();
    delete dut;
    return 0;
}
