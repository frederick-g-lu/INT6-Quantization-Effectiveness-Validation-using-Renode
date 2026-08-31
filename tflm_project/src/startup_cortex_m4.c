#include <stdint.h>
#include <string.h>

/* Symbols defined by linker script */
extern uint32_t _sidata;   /* Start of .data in FLASH */
extern uint32_t _sdata;    /* Start of .data in RAM */
extern uint32_t _edata;    /* End of .data in RAM */
extern uint32_t _sbss;     /* Start of .bss */
extern uint32_t _ebss;     /* End of .bss */
extern uint32_t __stack_top;

/* Forward declarations */
extern int main(void);
void Reset_Handler(void);
void Default_Handler(void);

/* Weak aliases — all unhandled IRQs go to Default_Handler */
void NMI_Handler(void)         __attribute__((weak, alias("Default_Handler")));
void HardFault_Handler(void)   __attribute__((weak, alias("Default_Handler")));
void MemManage_Handler(void)   __attribute__((weak, alias("Default_Handler")));
void BusFault_Handler(void)    __attribute__((weak, alias("Default_Handler")));
void UsageFault_Handler(void)  __attribute__((weak, alias("Default_Handler")));
void SVC_Handler(void)         __attribute__((weak, alias("Default_Handler")));
void DebugMon_Handler(void)    __attribute__((weak, alias("Default_Handler")));
void PendSV_Handler(void)      __attribute__((weak, alias("Default_Handler")));
void SysTick_Handler(void)     __attribute__((weak, alias("Default_Handler")));

/* Vector table — must be first in FLASH at 0x08000000 */
__attribute__((section(".isr_vector"), used))
const uint32_t vector_table[] = {
    (uint32_t)&__stack_top,       /* 0: Initial stack pointer */
    (uint32_t)&Reset_Handler,     /* 1: Reset */
    (uint32_t)&NMI_Handler,       /* 2: NMI */
    (uint32_t)&HardFault_Handler, /* 3: Hard fault */
    (uint32_t)&MemManage_Handler, /* 4: Memory management fault */
    (uint32_t)&BusFault_Handler,  /* 5: Bus fault */
    (uint32_t)&UsageFault_Handler,/* 6: Usage fault */
    0, 0, 0, 0,                   /* 7-10: Reserved */
    (uint32_t)&SVC_Handler,       /* 11: SVCall */
    (uint32_t)&DebugMon_Handler,  /* 12: Debug monitor */
    0,                            /* 13: Reserved */
    (uint32_t)&PendSV_Handler,    /* 14: PendSV */
    (uint32_t)&SysTick_Handler,   /* 15: SysTick */
};

/* Reset handler — first code that runs after power-on */
void Reset_Handler(void) {
    uint32_t *src, *dst;

    /* 1. Copy .data section from FLASH to RAM */
    src = &_sidata;
    dst = &_sdata;
    while (dst < &_edata) {
        *dst++ = *src++;
    }

    /* 2. Zero-fill .bss section */
    dst = &_sbss;
    while (dst < &_ebss) {
        *dst++ = 0;
    }

    /* 3. Enable FPU for Cortex-M4F (CP10 and CP11 full access)
          SCB->CPACR at 0xE000ED88 */
    *((volatile uint32_t*)0xE000ED88U) |= (0xFUL << 20U);
    __asm volatile ("dsb");
    __asm volatile ("isb");

    /* 4. Call main */
    main();

    /* Should never reach here */
    while (1) {}
}

/* Default handler — infinite loop so Renode/debugger catches it */
void Default_Handler(void) {
    while (1) {}
}

/* ── Minimal newlib / nosys stubs ────────────────────────────────────────── */
/* These satisfy the linker when using --specs=nosys.specs               */

void _exit(int status) {
    (void)status;
    while (1) {}
}

int _kill(int pid, int sig) {
    (void)pid;
    (void)sig;
    return -1;
}

int _getpid(void) {
    return 1;
}
