#ifndef FPGA_DRIVER_H
#define FPGA_DRIVER_H

#include <stdint.h>

/*
 * FPGA Accelerator Driver
 *
 * Memory-mapped interface to the FPGA peripheral at 0x40040000.
 * Maps to FFE_DM0 region in eos-s3.repl (Tagged but accessible).
 *
 * Usage:
 *   1. Write operand addresses and count
 *   2. Write op type
 *   3. Write CTRL=1 to start
 *   4. Poll STATUS until 2 (done)
 *   5. Read CYCLES for FPGA cycle count
 */

#define FPGA_BASE        0x40040000UL

#define FPGA_CTRL        (*(volatile uint32_t*)(FPGA_BASE + 0x00))
#define FPGA_OP_TYPE     (*(volatile uint32_t*)(FPGA_BASE + 0x04))
#define FPGA_SRC_ADDR    (*(volatile uint32_t*)(FPGA_BASE + 0x08))
#define FPGA_DST_ADDR    (*(volatile uint32_t*)(FPGA_BASE + 0x0C))
#define FPGA_N_ELEM      (*(volatile uint32_t*)(FPGA_BASE + 0x10))
#define FPGA_CYCLES      (*(volatile uint32_t*)(FPGA_BASE + 0x14))
#define FPGA_STATUS      (*(volatile uint32_t*)(FPGA_BASE + 0x18))

#define FPGA_OP_INT6_TO_INT8  0u
#define FPGA_OP_MATMUL_INT8   1u
#define FPGA_OP_ADD_INT8      2u

#define FPGA_STATUS_IDLE   0u
#define FPGA_STATUS_BUSY   1u
#define FPGA_STATUS_DONE   2u
#define FPGA_STATUS_ERROR  3u

#define DWT_CYCCNT (*(volatile uint32_t*)0xE0001004)

/*
 * Dispatch operation to FPGA and wait for completion.
 * Returns FPGA cycle count reported by the peripheral.
 */
static inline uint32_t fpga_dispatch(
    uint32_t op_type,
    uint32_t src_addr,
    uint32_t dst_addr,
    uint32_t n_elem)
{
    FPGA_OP_TYPE  = op_type;
    FPGA_SRC_ADDR = src_addr;
    FPGA_DST_ADDR = dst_addr;
    FPGA_N_ELEM   = n_elem;
    FPGA_CTRL     = 1u;  /* start */

    /* Poll until done */
    while (FPGA_STATUS == FPGA_STATUS_BUSY) {}

    return FPGA_CYCLES;
}

/*
 * Translate INT6 packed buffer to INT8 using FPGA fabric.
 * Returns FPGA cycles consumed.
 */
static inline uint32_t fpga_int6_to_int8(
    const uint8_t* src_packed,
    int8_t*        dst_int8,
    uint32_t       n_weights)
{
    return fpga_dispatch(
        FPGA_OP_INT6_TO_INT8,
        (uint32_t)(uintptr_t)src_packed,
        (uint32_t)(uintptr_t)dst_int8,
        n_weights);
}

/*
 * Matrix multiply on FPGA.
 * src layout: [A (n_elem bytes)] [B (n_elem bytes)]
 * dst layout: [result (n_elem bytes)]
 */
static inline uint32_t fpga_matmul(
    const int8_t* src_ab,
    int8_t*       dst,
    uint32_t      n_elem)
{
    return fpga_dispatch(
        FPGA_OP_MATMUL_INT8,
        (uint32_t)(uintptr_t)src_ab,
        (uint32_t)(uintptr_t)dst,
        n_elem);
}

/*
 * Vector add on FPGA.
 * src layout: [A (n_elem bytes)] [B (n_elem bytes)]
 */
static inline uint32_t fpga_add(
    const int8_t* src_ab,
    int8_t*       dst,
    uint32_t      n_elem)
{
    return fpga_dispatch(
        FPGA_OP_ADD_INT8,
        (uint32_t)(uintptr_t)src_ab,
        (uint32_t)(uintptr_t)dst,
        n_elem);
}

#endif /* FPGA_DRIVER_H */
