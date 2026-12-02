#include "eos_s3_uart.h"

void eos_s3_uart_init(void)
{
    UARTCR = 0x0;
    while (UARTFR & UARTFR_BUSY) {}
    UARTIBRD  = 33;
    UARTFBRD  = 21;
    UARTLCR_H = UARTLCR_WLEN8 | UARTLCR_FEN;
    UARTCR    = UARTCR_UARTEN | UARTCR_TXE | UARTCR_RXE;
}

void eos_s3_uart_putc(char c)
{
    while (UARTFR & UARTFR_TXFF) {}
    UARTDR = (uint32_t)c;
}

void eos_s3_uart_puts(const char* s)
{
    while (*s) {
        if (*s == '\n') eos_s3_uart_putc('\r');
        eos_s3_uart_putc(*s++);
    }
}
