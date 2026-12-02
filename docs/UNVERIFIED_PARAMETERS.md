# Unverified Hardware Parameters

This table tracks hardware and timing values that are not yet fully supported
by local primary-source excerpts. A parameter should be marked `SOURCED` only
when its cited document and section support the exact value being used.

| Parameter | Required document | Required section or table | Current status |
| --- | --- | --- | --- |
| C40/WB_CLK maximum 10 MHz | EOS S3 TRM, r1.01a | Chapter 36, §36.3, printed p. 341; Table 11-1 | SOURCED (clock limit only) |
| Asynchronous 32-bit AHB-to-Wishbone bridge | EOS S3 TRM, r1.01a | Chapter 27, §27.2.4, Fig. 27-14, printed pp. 275–276 | SOURCED (architecture only; latency unknown) |
| C41/PKFB maximum frequency | EOS S3 TRM, r1.01a | Table 11-1 says 20 MHz; Chapter 36, §§36.2–36.3 say 10 MHz | CONFLICTING SOURCE (use 10 MHz conservatively pending clarification) |
| SDMA payload throughput | EOS S3 datasheet/TRM or hardware benchmark | §7.8.1 gives 10 MHz SDMA AHB clock; §9.2 gives 32-bit single-master interface | THEORETICAL CEILINGS ONLY; achieved throughput unknown |
| eFPGA primitive/routing timing data | QuickLogic EOS-S3 device repository | Timing Data Files (.lib and routing-delay CSV) | SOURCED timing-analysis inputs; not bridge/SDMA transaction measurements |
| One-WB-clock register ACK | QORC RTL source | Register-interface ACK/state-machine section | UNVERIFIED |
| 2,400 logic cells | EOS S3 datasheet or TRM | eFPGA capacity/resource table | UNVERIFIED |
| 64 Kbit RAM | EOS S3 datasheet or TRM | eFPGA RAM-capacity table | UNVERIFIED |
| 512 KB SRAM | EOS S3 datasheet or TRM | MCU memory-map/SRAM-capacity section | UNVERIFIED |
| ARM Table 3-1 instruction cycles | ARM Cortex-M4 TRM | Table 3-1 instruction-cycle table | UNVERIFIED |
| M4 maximum 80 MHz | EOS S3 datasheet or TRM | M4 clock/frequency-limit section | UNVERIFIED |

The EOS S3 excerpt currently present in `docs/sources/` is not used to promote
these rows. It is retained as a pointer to the required source locations, not
as a license to infer values beyond the explicitly requested energy inputs.
