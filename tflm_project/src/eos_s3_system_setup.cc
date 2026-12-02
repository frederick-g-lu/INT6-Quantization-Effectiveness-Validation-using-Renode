/*
 * Overrides tflite::InitializeTarget() which normally probes DWT,
 * SysTick, and cache registers — several unmapped in Renode's EOS S3
 * model, causing a Bus Fault before main() produces any output.
 * This version only initialises the PL011 UART. Must link before libtflm.a.
 */
#include "tensorflow/lite/micro/system_setup.h"
#include "eos_s3_uart.h"

namespace tflite {
void InitializeTarget()
{
    eos_s3_uart_init();
}
}
