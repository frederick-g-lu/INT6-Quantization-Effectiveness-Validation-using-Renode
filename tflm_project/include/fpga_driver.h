#ifndef FPGA_DRIVER_H
#define FPGA_DRIVER_H

#include <stdint.h>

/*
 * FPGA Accelerator Driver
 *
 * Memory-mapped interface to the eFPGA fabric aperture at 0x40020000.
 * This must match mobilenet_inference/eos-s3-fpga.repl.
 *
 * Usage:
 *   1. Write operand addresses and count
 *   2. Write op type
 *   3. Write CTRL=1 to start
 *   4. Poll STATUS until 2 (done)
 *   5. Read CYCLES for the model-reported operation count
 */

#define FPGA_BASE        0x40020000UL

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
#define FPGA_OP_DOT_PRODUCT   3u

#define FPGA_STATUS_IDLE   0u
#define FPGA_STATUS_BUSY   1u
#define FPGA_STATUS_DONE   2u
#define FPGA_STATUS_ERROR  3u

#define FPGA_DOT_WEIGHT_ADDR      (*(volatile uint32_t*)(FPGA_BASE + 0x20))
#define FPGA_DOT_ACTIVATION_ADDR  (*(volatile uint32_t*)(FPGA_BASE + 0x24))
#define FPGA_DOT_GROUP_COUNT      (*(volatile uint32_t*)(FPGA_BASE + 0x28))
#define FPGA_DOT_ACC_IN           (*(volatile uint32_t*)(FPGA_BASE + 0x2C))
#define FPGA_DOT_RESULT           (*(volatile int32_t*)(FPGA_BASE + 0x30))

#define DWT_CYCCNT (*(volatile uint32_t*)0xE0001004)

typedef struct {
    uint32_t register_writes;
    uint32_t buffer_word_writes;
    uint32_t status_reads;
    uint32_t result_reads;
} fpga_bus_operation_counts_t;

static volatile fpga_bus_operation_counts_t fpga_bus_operations;

static inline void fpga_bus_write(volatile uint32_t* reg, uint32_t value) {
    *reg = value;
    fpga_bus_operations.register_writes++;
}

static inline uint32_t fpga_bus_read(volatile uint32_t* reg, volatile uint32_t* counter) {
    (*counter)++;
    return *reg;
}

static inline void fpga_bus_reset_operation_counts(void) {
    fpga_bus_operations = (fpga_bus_operation_counts_t){0, 0, 0, 0};
}

static inline fpga_bus_operation_counts_t fpga_bus_get_operation_counts(void) {
    return fpga_bus_operations;
}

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
    fpga_bus_write(&FPGA_OP_TYPE, op_type);
    fpga_bus_write(&FPGA_SRC_ADDR, src_addr);
    fpga_bus_write(&FPGA_DST_ADDR, dst_addr);
    fpga_bus_write(&FPGA_N_ELEM, n_elem);
    fpga_bus_write(&FPGA_CTRL, 1u);  /* start */

    /* Poll until done */
    while (fpga_bus_read(&FPGA_STATUS, &fpga_bus_operations.status_reads) == FPGA_STATUS_BUSY) {}

    return fpga_bus_read(&FPGA_CYCLES, &fpga_bus_operations.result_reads);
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

/*
 * Four-lane INT6-by-INT8 dot product.
 * weight_packed has three bytes per group; activations has four signed bytes.
 */
static inline int32_t fpga_dot_product(
    const uint8_t* weight_packed,
    const int8_t* activations,
    uint32_t group_count,
    int32_t acc_in)
{
    fpga_bus_write(&FPGA_OP_TYPE, FPGA_OP_DOT_PRODUCT);
    fpga_bus_write(&FPGA_DOT_WEIGHT_ADDR, (uint32_t)(uintptr_t)weight_packed);
    fpga_bus_write(&FPGA_DOT_ACTIVATION_ADDR, (uint32_t)(uintptr_t)activations);
    fpga_bus_write(&FPGA_DOT_GROUP_COUNT, group_count);
    fpga_bus_write(&FPGA_DOT_ACC_IN, (uint32_t)acc_in);
    fpga_bus_write(&FPGA_CTRL, 1u);

    while (fpga_bus_read(&FPGA_STATUS, &fpga_bus_operations.status_reads) == FPGA_STATUS_BUSY) {}
    return (int32_t)fpga_bus_read((volatile uint32_t*)&FPGA_DOT_RESULT, &fpga_bus_operations.result_reads);
}

#endif /* FPGA_DRIVER_H */
