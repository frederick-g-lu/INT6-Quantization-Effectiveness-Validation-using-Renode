#include "kernel_api.h"

__attribute__((noinline)) int32_t dot_i6_naive(const uint8_t *packed_weights, const int8_t *activations, size_t count) {
    int32_t accumulator = 0;
    size_t index;
    for (index = 0; index < count; ++index) {
        size_t group_index = index / 4;
        size_t lane = index % 4;
        uint32_t packed_word = packed_weights[group_index * 3]
                             | ((uint32_t)packed_weights[group_index * 3 + 1] << 8)
                             | ((uint32_t)packed_weights[group_index * 3 + 2] << 16);
        uint32_t raw_code = (packed_word >> (lane * 6)) & 0x3Fu;
        int32_t signed_weight = (raw_code & 0x20u) ? (int32_t)raw_code - 64 : (int32_t)raw_code;
        accumulator += signed_weight * activations[index];
    }
    return accumulator;
}