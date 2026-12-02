#include "kernel_api.h"

static inline void assert_word_alignment(const void *pointer) {
    if (((uintptr_t)pointer & 3u) != 0u) __builtin_trap();
}

__attribute__((noinline)) int32_t dot_i8(const int8_t *weights, const int8_t *activations, size_t count) {
    int32_t accumulator = 0;
    size_t index = 0;
    assert_word_alignment(weights);
    assert_word_alignment(activations);
#if defined(__arm__) || defined(__thumb__)
    for (; index + 4 <= count; index += 4) {
        uint32_t weight_word;
        uint32_t activation_word;
        uint32_t weight_pair02;
        uint32_t weight_pair13;
        uint32_t activation_pair02;
        uint32_t activation_pair13;
        __asm__ volatile("ldr %0, [%1]" : "=r"(weight_word) : "r"(weights + index));
        __asm__ volatile("ldr %0, [%1]" : "=r"(activation_word) : "r"(activations + index));
        __asm__ volatile("sxtb16 %0, %1" : "=r"(weight_pair02) : "r"(weight_word));
        __asm__ volatile("sxtb16 %0, %1, ror #8" : "=r"(weight_pair13) : "r"(weight_word));
        __asm__ volatile("sxtb16 %0, %1" : "=r"(activation_pair02) : "r"(activation_word));
        __asm__ volatile("sxtb16 %0, %1, ror #8" : "=r"(activation_pair13) : "r"(activation_word));
        __asm__ volatile("smlad %0, %1, %2, %0" : "+r"(accumulator) : "r"(weight_pair02), "r"(activation_pair02));
        __asm__ volatile("smlad %0, %1, %2, %0" : "+r"(accumulator) : "r"(weight_pair13), "r"(activation_pair13));
    }
#else
    for (; index + 4 <= count; index += 4) {
        for (size_t lane = 0; lane < 4; ++lane) accumulator += (int32_t)weights[index + lane] * activations[index + lane];
    }
#endif
    for (; index < count; ++index) accumulator += (int32_t)weights[index] * activations[index];
    return accumulator;
}