/*
 * EOS S3 Renode — Complete MicroPrintf + DebugLog override
 *
 * TFLM's internal MicroVsnprintf does not support %u, causing
 * format strings to pass through literally to DebugLog unformatted.
 *
 * This file overrides both MicroPrintf and DebugLog using standard
 * vsnprintf from newlib-nano (-specs=nano.specs), which supports
 * all standard format specifiers including %u, %d, %x, %s.
 *
 * Linked before libtflm.a so the linker resolves both symbols here.
 * --allow-multiple-definition handles any duplicate in the archive.
 */

#include "tensorflow/lite/micro/micro_log.h"
#include "eos_s3_uart.h"
#include <cstdarg>
#include <cstdio>

/* Maximum formatted message length — covers all TFLM internal messages */
static constexpr int kLogBufSize = 512;

extern "C" void DebugLog(const char* s)
{
    eos_s3_uart_puts(s);
}

void MicroPrintf(const char* fmt, ...)
{
    char buf[kLogBufSize];
    va_list args;
    va_start(args, fmt);
    vsnprintf(buf, sizeof(buf), fmt, args);
    va_end(args);
    eos_s3_uart_puts(buf);
}
