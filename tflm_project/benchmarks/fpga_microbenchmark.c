#include <stdint.h>

#include "eos_s3_uart.h"
#include "fpga_driver.h"

static uint8_t packed_weights[768];
static int8_t translated_weights[1024];
static int8_t activations[1024];

static const uint32_t workload_counts[] = {27, 9, 32, 512, 1024, 1024};

int main(void) {
    uint32_t index;
    eos_s3_uart_init();
    for (index = 0; index < sizeof(packed_weights); ++index) {
        packed_weights[index] = (uint8_t)(index & 0x3F);
    }
    for (index = 0; index < sizeof(activations); ++index) {
        activations[index] = (int8_t)(index & 0x7F);
    }
    fpga_bus_reset_operation_counts();
    eos_s3_uart_puts("FPGA_MICROBENCH_START\n");
    for (index = 0; index < sizeof(workload_counts) / sizeof(workload_counts[0]); ++index) {
        uint32_t count = workload_counts[index];
        fpga_int6_to_int8(packed_weights, translated_weights, count);
        fpga_dot_product(packed_weights, activations, (count + 3u) / 4u, 0);
    }
    eos_s3_uart_puts("FPGA_MICROBENCH_DONE\n");
    return 0;
}
