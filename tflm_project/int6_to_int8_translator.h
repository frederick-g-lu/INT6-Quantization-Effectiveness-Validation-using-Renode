#ifndef INT6_TO_INT8_TRANSLATOR_H
#define INT6_TO_INT8_TRANSLATOR_H

#include <stdint.h>

/*
 * Software INT6→INT8 translator
 *
 * INT6 packing format (AIMET standard):
 *   4 x INT6 values packed into 3 bytes (24 bits)
 *   Byte layout: [AAAAAABB|BBBBCCCC|CCDDDDDD]
 *   Range: -32 to 31 (signed 6-bit two's complement)
 *
 * This function unpacks a buffer of 6-bit packed weights into
 * 8-bit signed integers for consumption by the INT8 TFLM kernels.
 *
 * This is the SOFTWARE baseline — demonstrates the overhead that
 * the FPGA translator eliminates.
 *
 * Performance on Cortex-M4F (no SIMD):
 *   ~4 cycles per output byte
 *   4.2M weights → ~16.8M cycles → ~273ms @ 61.44MHz
 *   This overhead alone exceeds several inference layers.
 */

/*
 * Sign-extend a 6-bit value to 8-bit signed.
 * If bit 5 is set (negative in 6-bit), extend the sign.
 */
static inline int8_t int6_sign_extend(uint8_t val6)
{
    /* val6 is in range [0, 63] */
    /* Bit 5 is the sign bit in 6-bit two's complement */
    if (val6 & 0x20u) {
        /* Negative: fill upper 2 bits with 1s */
        return (int8_t)(val6 | 0xC0u);
    }
    return (int8_t)val6;
}

/*
 * Unpack n_weights INT6 values from packed_in into out_int8.
 *
 * packed_in  : buffer of (n_weights * 6 / 8) bytes, ceil-padded
 * out_int8   : output buffer of n_weights int8_t values
 * n_weights  : number of weights to unpack
 *
 * Returns number of input bytes consumed.
 *
 * IMPORTANT: n_weights must be a multiple of 4 for correct
 * alignment. Pad the weight buffer if necessary.
 */
static inline uint32_t int6_unpack_to_int8(
    const uint8_t* packed_in,
    int8_t*        out_int8,
    uint32_t       n_weights)
{
    uint32_t n_groups   = n_weights / 4u;
    uint32_t bytes_read = 0u;

    for (uint32_t g = 0u; g < n_groups; g++) {
        /* Read 3 bytes = 4 x 6-bit values */
        uint8_t b0 = packed_in[bytes_read + 0u];
        uint8_t b1 = packed_in[bytes_read + 1u];
        uint8_t b2 = packed_in[bytes_read + 2u];

        /* Extract 4 x 6-bit values */
        uint8_t v0 = (b0 >> 2u) & 0x3Fu;              /* bits [7:2] of b0 */
        uint8_t v1 = ((b0 & 0x03u) << 4u) | (b1 >> 4u); /* bits [1:0] of b0 + [7:4] of b1 */
        uint8_t v2 = ((b1 & 0x0Fu) << 2u) | (b2 >> 6u); /* bits [3:0] of b1 + [7:6] of b2 */
        uint8_t v3 = b2 & 0x3Fu;                       /* bits [5:0] of b2 */

        /* Sign-extend each to int8 and write */
        out_int8[g * 4u + 0u] = int6_sign_extend(v0);
        out_int8[g * 4u + 1u] = int6_sign_extend(v1);
        out_int8[g * 4u + 2u] = int6_sign_extend(v2);
        out_int8[g * 4u + 3u] = int6_sign_extend(v3);

        bytes_read += 3u;
    }

    return bytes_read;
}

/*
 * Measure software translation overhead using DWT.
 * Call this before inference to establish the baseline cost.
 * Returns cycles consumed by the translation.
 */
#define DWT_CYCCNT (*(volatile uint32_t*)0xE0001004)

static inline uint32_t measure_translation_overhead(
    const uint8_t* packed_int6,
    int8_t*        unpacked_int8,
    uint32_t       n_weights)
{
    uint32_t t_start = DWT_CYCCNT;
    int6_unpack_to_int8(packed_int6, unpacked_int8, n_weights);
    uint32_t t_end   = DWT_CYCCNT;
    return t_end - t_start;
}

#endif /* INT6_TO_INT8_TRANSLATOR_H */
