#ifndef EOS_S3_UART_H
#define EOS_S3_UART_H

#include <stdint.h>

#define UART_BASE      0x40010000UL
#define UARTDR         (*(volatile uint32_t*)(UART_BASE + 0x000))
#define UARTFR         (*(volatile uint32_t*)(UART_BASE + 0x018))
#define UARTIBRD       (*(volatile uint32_t*)(UART_BASE + 0x024))
#define UARTFBRD       (*(volatile uint32_t*)(UART_BASE + 0x028))
#define UARTLCR_H      (*(volatile uint32_t*)(UART_BASE + 0x02C))
#define UARTCR         (*(volatile uint32_t*)(UART_BASE + 0x030))
#define UARTFR_TXFF    (1u << 5)
#define UARTFR_BUSY    (1u << 3)
#define UARTCR_UARTEN  (1u << 0)
#define UARTCR_TXE     (1u << 8)
#define UARTCR_RXE     (1u << 9)
#define UARTLCR_FEN    (1u << 4)
#define UARTLCR_WLEN8  (3u << 5)

#ifdef __cplusplus
extern "C" {
#endif

void eos_s3_uart_init(void);
void eos_s3_uart_putc(char c);
void eos_s3_uart_puts(const char* s);

#ifdef __cplusplus
}
#endif

#endif
