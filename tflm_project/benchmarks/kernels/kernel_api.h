#ifndef INT6_KERNEL_API_H
#define INT6_KERNEL_API_H

#include <stddef.h>
#include <stdint.h>

int32_t dot_i8(const int8_t *weights, const int8_t *activations, size_t count);
int32_t dot_i6(const uint8_t *packed_weights, const int8_t *activations, size_t count);
int32_t dot_i6_pkhbt(const uint8_t *packed_weights, const int8_t *activations, size_t count);
int32_t dot_i6_naive(const uint8_t *packed_weights, const int8_t *activations, size_t count);
void unpack_i6_to_i8(const uint8_t *packed_weights, int8_t *weights, size_t count);
int32_t dot_i8_prepacked(const int8_t *weights, const int8_t *activations, size_t count);

#endif