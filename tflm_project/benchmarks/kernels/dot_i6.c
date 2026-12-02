/* DISCARDED: superseded by dot_i6_pkhbt.c; retained only for historical comparison. */
#include "kernel_api.h"

static inline int32_t extract_signed_i6(uint32_t packed_word, unsigned int shift) {
#if defined(__arm__) || defined(__thumb__)
    int32_t value;
    switch (shift) {
        case 0: __asm__ volatile("sbfx %0, %1, #0, #6" : "=r"(value) : "r"(packed_word)); break;
        case 6: __asm__ volatile("sbfx %0, %1, #6, #6" : "=r"(value) : "r"(packed_word)); break;
        case 12: __asm__ volatile("sbfx %0, %1, #12, #6" : "=r"(value) : "r"(packed_word)); break;
        default: __asm__ volatile("sbfx %0, %1, #18, #6" : "=r"(value) : "r"(packed_word)); break;
    }
    return value;
#else
    uint32_t raw_code = (packed_word >> shift) & 0x3Fu;
    return (raw_code & 0x20u) ? (int32_t)raw_code - 64 : (int32_t)raw_code;
#endif
}

#if defined(__arm__) || defined(__thumb__)
static inline int32_t smlad_signed_byte_pair(const int8_t *weights, const int8_t *activations, int32_t accumulator) {
    uint32_t weight_bytes = (uint8_t)weights[0] | ((uint32_t)(uint8_t)weights[1] << 16);
    uint32_t activation_bytes = (uint8_t)activations[0] | ((uint32_t)(uint8_t)activations[1] << 16);
    uint32_t signed_weights;
    uint32_t signed_activations;
    __asm__ volatile("sxtb16 %0, %1" : "=r"(signed_weights) : "r"(weight_bytes));
    __asm__ volatile("sxtb16 %0, %1" : "=r"(signed_activations) : "r"(activation_bytes));
    __asm__ volatile("smlad %0, %1, %2, %0"
                     : "+r"(accumulator)
                     : "r"(signed_weights), "r"(signed_activations));
    return accumulator;
}
#endif

__attribute__((noinline)) int32_t dot_i6(const uint8_t *packed_weights, const int8_t *activations, size_t count) {
    int32_t accumulator = 0;
    size_t index = 0;
    while (index < count) {
        size_t group_index = index / 4;
        uint32_t packed_word = packed_weights[group_index * 3]
                             | ((uint32_t)packed_weights[group_index * 3 + 1] << 8)
                             | ((uint32_t)packed_weights[group_index * 3 + 2] << 16);
        int8_t unpacked[4];
        size_t lane;
        for (lane = 0; lane < 4 && index + lane < count; ++lane) {
            unpacked[lane] = (int8_t)extract_signed_i6(packed_word, (unsigned int)(lane * 6));
        }
        if (lane > 1) {
#if defined(__arm__) || defined(__thumb__)
            accumulator = smlad_signed_byte_pair(unpacked, activations + index, accumulator);
#else
            accumulator += (int32_t)unpacked[0] * activations[index];
            accumulator += (int32_t)unpacked[1] * activations[index + 1];
#endif
        } else if (lane == 1) {
            accumulator += (int32_t)unpacked[0] * activations[index];
        }
        if (lane > 2) {
#if defined(__arm__) || defined(__thumb__)
            accumulator = smlad_signed_byte_pair(unpacked + 2, activations + index + 2, accumulator);
#else
            accumulator += (int32_t)unpacked[2] * activations[index + 2];
            if (lane == 4) accumulator += (int32_t)unpacked[3] * activations[index + 3];
#endif
        }
        index += lane;
    }
    return accumulator;
}