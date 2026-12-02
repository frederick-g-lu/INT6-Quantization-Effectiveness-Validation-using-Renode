#include "kernel_api.h"

__attribute__((noinline)) int32_t dot_i8_prepacked(const int8_t *weights, const int8_t *activations, size_t count) {
    int32_t accumulator = 0;
    size_t index;
    for (index = 0; index < count; ++index) {
        accumulator += (int32_t)weights[index] * activations[index];
    }
    return accumulator;
}