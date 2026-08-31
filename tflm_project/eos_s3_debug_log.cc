/*
 * DebugLog override with format string support.
 * TFLM passes pre-formatted strings to DebugLog, but some internal
 * paths pass raw format strings with arguments already substituted
 * by MicroVsnprintf. We add vsnprintf support here to handle both.
 */
#include "eos_s3_uart.h"
#include <cstdarg>
#include <cstdio>

extern "C" void DebugLog(const char* s)
{
    eos_s3_uart_puts(s);
}

/*
 * DebugLogf is called by some TFLM builds that pass format + args
 * directly rather than pre-formatting. Provide it as a safety net.
 */
extern "C" void DebugLogf(const char* fmt, ...)
{
    char buf[256];
    va_list args;
    va_start(args, fmt);
    vsnprintf(buf, sizeof(buf), fmt, args);
    va_end(args);
    eos_s3_uart_puts(buf);
}
