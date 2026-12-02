#include <stdint.h>
#include "eos_s3_uart.h"

static uint32_t test_sxtb16(void) {
    uint32_t result;
    /* Input bytes: low=0x7f and byte2=0x80; sign extension gives 0xff80007f. */
    __asm__ volatile("sxtb16 %0, %1" : "=r"(result) : "r"(0x0080ff7fu));
    return result;
}

static uint32_t test_sxtb16_ror8(void) {
    uint32_t result;
    /* ROR8(0x00007f00)=0x0000007f; sign-extending low/byte2 gives 0x0000007f. */
    __asm__ volatile("sxtb16 %0, %1, ror #8" : "=r"(result) : "r"(0x00007f00u));
    return result;
}

static uint32_t test_pkhbt(void) {
    uint32_t result;
    /* PKHBT keeps Rn[15:0]=0x1234 and takes Rm[15:0]=0xbeef into bits[31:16]. */
    __asm__ volatile("pkhbt %0, %1, %2, lsl #16"
                     : "=r"(result)
                     : "r"(0xaaaa1234u), "r"(0x5678beefu));
    return result;
}

static int32_t test_smlad(void) {
    int32_t result;
    /* Signed halfwords are (-2, 3) and (-3, 4): (-2*-3)+(3*4)+5 = 23. */
    __asm__ volatile("smlad %0, %1, %2, %3"
                     : "=r"(result)
                     : "r"(0x0003fffeu), "r"(0x0004fffdu), "r"(5));
    return result;
}

static void put_hex32(uint32_t value) {
    static const char digits[] = "0123456789abcdef";
    unsigned int shift;
    for (shift = 28; shift > 0; shift -= 4) eos_s3_uart_putc(digits[(value >> shift) & 0xfu]);
    eos_s3_uart_putc(digits[value & 0xfu]);
    eos_s3_uart_putc('\n');
}

int main(void) {
    uint32_t sxtb16_result = test_sxtb16();
    uint32_t sxtb16_ror8_result = test_sxtb16_ror8();
    uint32_t pkhbt_result = test_pkhbt();
    uint32_t sxtb16_pass = sxtb16_result == 0xff80007fu;
    uint32_t sxtb16_ror8_pass = sxtb16_ror8_result == 0x0000007fu;
    uint32_t pkhbt_pass = pkhbt_result == 0xbeef1234u;
    uint32_t smlad_pass = test_smlad() == 23;
    uint32_t pass = sxtb16_pass && sxtb16_ror8_pass && pkhbt_pass && smlad_pass;
    eos_s3_uart_init();
    if (!sxtb16_ror8_pass) { eos_s3_uart_puts("SXTB16_ROR8_VALUE="); put_hex32(sxtb16_ror8_result); }
    if (!pkhbt_pass) { eos_s3_uart_puts("PKHBT_VALUE="); put_hex32(pkhbt_result); }
    if (!sxtb16_pass) eos_s3_uart_puts("INTRINSIC_SXTB16_FAIL\n");
    if (!sxtb16_ror8_pass) eos_s3_uart_puts("INTRINSIC_SXTB16_ROR8_FAIL\n");
    if (!pkhbt_pass) eos_s3_uart_puts("INTRINSIC_PKHBT_FAIL\n");
    if (!smlad_pass) eos_s3_uart_puts("INTRINSIC_SMLAD_FAIL\n");
    eos_s3_uart_puts(pass ? "INTRINSIC_KNOWN_ANSWER_PASS\n" : "INTRINSIC_KNOWN_ANSWER_FAIL\n");
    while (1) {}
}
