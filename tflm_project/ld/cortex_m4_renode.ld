MEMORY {
    FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 16M
    RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = 4M
}

ENTRY(Reset_Handler)

SECTIONS {
    .text : {
        KEEP(*(.isr_vector))
        *(.text*)
        *(.rodata*)
        . = ALIGN(4);
        _etext = .;
    } > FLASH

    .data : {
        _sdata = .;
        *(.data*)
        . = ALIGN(4);
        _edata = .;
    } > RAM AT > FLASH

    _sidata = LOADADDR(.data);

    .bss : {
        _sbss = .;
        *(.bss*)
        *(COMMON)
        . = ALIGN(4);
        _ebss = .;
    } > RAM

    /* end symbol required by newlib sbrk */
    .heap : {
        . = ALIGN(8);
        end = .;
        PROVIDE(end = .);
        __heap_start = .;
        . += 256K;
        __heap_end = .;
    } > RAM

    .stack : {
        . = ALIGN(8);
        . += 64K;
        __stack_top = .;
    } > RAM
}
