#include "kernel_api.h"
#include <string.h>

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
    uint32_t raw_code = (packed_word >> shift) & 0x3fu;
    return (raw_code & 0x20u) ? (int32_t)raw_code - 64 : (int32_t)raw_code;
#endif
}

static inline int32_t smlad_pair(uint32_t weights, uint32_t activations, int32_t accumulator) {
#if defined(__arm__) || defined(__thumb__)
    __asm__ volatile("smlad %0, %1, %2, %0"
                     : "+r"(accumulator)
                     : "r"(weights), "r"(activations));
    return accumulator;
#else
    int16_t weight_low = (int16_t)(weights & 0xffffu);
    int16_t weight_high = (int16_t)(weights >> 16);
    int16_t activation_low = (int16_t)(activations & 0xffffu);
    int16_t activation_high = (int16_t)(activations >> 16);
    return accumulator + weight_low * activation_low + weight_high * activation_high;
#endif
}

static inline uint32_t load_packed_word(const uint8_t *address) {
#if defined(__arm__) || defined(__thumb__)
    uint32_t word;
    __asm__ volatile("ldr %0, [%1]" : "=r"(word) : "r"(address));
    return word & 0x00ffffffu;
#else
    uint32_t word = 0;
    memcpy(&word, address, sizeof(word));
    return word & 0x00ffffffu;
#endif
}

__attribute__((noinline)) int32_t dot_i6_pkhbt(const uint8_t *packed_weights, const int8_t *activations, size_t count) {
    int32_t accumulator = 0;
    size_t groups = count / 4;
    size_t group;
    const uint8_t *weight_ptr = packed_weights;
    const int8_t *activation_ptr = activations;
    if (((uintptr_t)activations & 3u) != 0u) __builtin_trap();
    for (group = 0; group < groups; ++group) {
        uint32_t packed_word;
    #if defined(__arm__) || defined(__thumb__)
        __asm__ volatile("ldr %0, [%1]\n\tadd %1, %1, #3" : "=r"(packed_word), "+r"(weight_ptr));
    #else
        memcpy(&packed_word, weight_ptr, sizeof(packed_word));
        packed_word &= 0x00ffffffu;
        weight_ptr += 3;
    #endif
        int32_t w0 = extract_signed_i6(packed_word, 0);
        int32_t w1 = extract_signed_i6(packed_word, 6);
        int32_t w2 = extract_signed_i6(packed_word, 12);
        int32_t w3 = extract_signed_i6(packed_word, 18);
        uint32_t weight02;
        uint32_t weight13;
        uint32_t activation_word;
        uint32_t activation02;
        uint32_t activation13;
    #if defined(__arm__) || defined(__thumb__)
        __asm__ volatile("ldr %0, [%1]\n\tadd %1, %1, #4" : "=r"(activation_word), "+r"(activation_ptr));
        __asm__ volatile("pkhbt %0, %1, %2, lsl #16" : "=r"(weight02) : "r"(w0), "r"(w2));
        __asm__ volatile("pkhbt %0, %1, %2, lsl #16" : "=r"(weight13) : "r"(w1), "r"(w3));
        __asm__ volatile("sxtb16 %0, %1" : "=r"(activation02) : "r"(activation_word));
        __asm__ volatile("sxtb16 %0, %1, ror #8" : "=r"(activation13) : "r"(activation_word));
    #else
        memcpy(&activation_word, activation_ptr, sizeof(activation_word));
        activation_ptr += 4;
        weight02 = (uint32_t)(uint16_t)w0 | ((uint32_t)(uint16_t)w2 << 16);
        weight13 = (uint32_t)(uint16_t)w1 | ((uint32_t)(uint16_t)w3 << 16);
        activation02 = (uint32_t)(uint16_t)(int8_t)(activation_word & 0xffu) | ((uint32_t)(uint16_t)(int8_t)((activation_word >> 16) & 0xffu) << 16);
        activation13 = (uint32_t)(uint16_t)(int8_t)((activation_word >> 8) & 0xffu) | ((uint32_t)(uint16_t)(int8_t)((activation_word >> 24) & 0xffu) << 16);
    #endif
        accumulator = smlad_pair(weight02, activation02, accumulator);
        accumulator = smlad_pair(weight13, activation13, accumulator);
    }
    size_t index = groups * 4;
    while (index < count) {
        size_t lane = index % 4;
        uint32_t packed_word = load_packed_word(weight_ptr);
        accumulator += extract_signed_i6(packed_word, (unsigned int)(lane * 6)) * activations[index];
        ++index;
    }
    return accumulator;
}
