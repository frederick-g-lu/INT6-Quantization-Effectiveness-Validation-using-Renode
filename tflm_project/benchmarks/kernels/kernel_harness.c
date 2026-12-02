#include "kernel_api.h"

#ifdef HOST_TEST
#include <stdio.h>
#else
#include "eos_s3_uart.h"
#endif

int main(void) {
    const uint8_t packed_weights[3] = {0x40, 0x20, 0x00};
    const int8_t activations[4] = {1, 1, 1, 1};
    int8_t unpacked_weights[4];
    unpack_i6_to_i8(packed_weights, unpacked_weights, 4);
    int32_t fused = dot_i6(packed_weights, activations, 4);
    int32_t naive = dot_i6_naive(packed_weights, activations, 4);
    int32_t prepacked = dot_i8_prepacked(unpacked_weights, activations, 4);
#ifdef HOST_TEST
    printf("KERNEL_HARNESS fused=%ld naive=%ld prepacked=%ld\n", (long)fused, (long)naive, (long)prepacked);
    return (fused == naive && naive == prepacked) ? 0 : 1;
#else
    eos_s3_uart_init();
    eos_s3_uart_puts("CPU_KERNEL_HARNESS\n");
    eos_s3_uart_puts((fused == naive && naive == prepacked) ? "PASS\n" : "FAIL\n");
    return 0;
#endif
}
