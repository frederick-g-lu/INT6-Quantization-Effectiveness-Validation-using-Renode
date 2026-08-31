/* Stub for Renode simulation — DWT cycle counter not available.
   Returns incrementing tick count via SysTick or just 0. */
#include "tensorflow/lite/micro/micro_time.h"

namespace tflite {

uint32_t GetCurrentTimeTicks() {
  // SysTick current value register — works in Renode cortex-m4 simulation
  // Address 0xE000E018 = SYST_CVR (SysTick Current Value Register)
  volatile uint32_t* systick_cvr = reinterpret_cast<volatile uint32_t*>(0xE000E018);
  return *systick_cvr;
}

}  // namespace tflite
