#include "kernel_api.h"

static inline int8_t sign_extend_i6(uint32_t raw_code) {
    return (int8_t)((raw_code & 0x20u) ? (int32_t)(raw_code & 0x3Fu) - 64 : (int32_t)(raw_code & 0x3Fu));
}

__attribute__((noinline)) void unpack_i6_to_i8(const uint8_t *packed_weights, int8_t *weights, size_t count) {
    size_t index;
    for (index = 0; index < count; ++index) {
        size_t group_index = index / 4;
        size_t lane = index % 4;
        uint32_t packed_word = packed_weights[group_index * 3]
                             | ((uint32_t)packed_weights[group_index * 3 + 1] << 8)
                             | ((uint32_t)packed_weights[group_index * 3 + 2] << 16);
        weights[index] = sign_extend_i6(packed_word >> (lane * 6));
    }
}