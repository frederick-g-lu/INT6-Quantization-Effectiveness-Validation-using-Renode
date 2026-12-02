#ifndef INT6_TO_INT8_TRANSLATOR_H
#define INT6_TO_INT8_TRANSLATOR_H

#include <stdint.h>

/*
 * Software INT6→INT8 translator
 *
 * Canonical storage (same as int6_packing.py / weights.hex / RTL):
 *   24-bit little-endian word: w0[5:0], w1[11:6], w2[17:12], w3[23:18]
 *   Byte 0 is the least-significant byte of that word.
 *   A hex line in weights.hex is byte2 byte1 byte0 (six digits).
 *
 * Sign-extension maps a raw code 0..63 to signed INT6 -32..31.
 * That is the hardware integer, not AIMET's affine integer
 * (unsigned_code + per-channel offset). Most channels are asymmetric.
 *
 * This is a naive C baseline. A fair Cortex-M4 comparison is a
 * CMSIS-NN-style kernel using SBFX/UBFX and SMLAD/SXTB16, measured
 * with DWT CYCCNT on a board. The cycle comment below is not a
 * measured result.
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

        /* Little-endian 24-bit word: w0 in bits 5:0 of the word. */
        uint8_t v0 = b0 & 0x3Fu;
        uint8_t v1 = (uint8_t)(((b0 >> 6u) & 0x03u) | ((b1 & 0x0Fu) << 2u));
        uint8_t v2 = (uint8_t)(((b1 >> 4u) & 0x0Fu) | ((b2 & 0x03u) << 4u));
        uint8_t v3 = (uint8_t)((b2 >> 2u) & 0x3Fu);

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
