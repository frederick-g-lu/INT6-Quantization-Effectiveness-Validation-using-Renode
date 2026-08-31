# ─────────────────────────────────────────────────────────────────
# EOS S3 TFLM MobileNetV1 — Makefile
# Targets:
#   all     → both ELFs
#   int8    → mobilenet_v1_int8_eos_s3_renode.elf
#             uses model_data_v1_int8.h  (-DUSE_INT8)
#             EOS_S3_CLOCK_HZ = 61,440,000 Hz
#   int6sim → mobilenet_v1_int6sim_eos_s3_renode.elf
#             uses model_data_v1_int6.h  (-DUSE_INT6)
#             EOS_S3_CLOCK_HZ = 81,715,200 Hz (1.33x)
# ─────────────────────────────────────────────────────────────────

TARGET_INT8    = mobilenet_v1_int8_eos_s3_renode
TARGET_INT6SIM = mobilenet_v1_int6sim_eos_s3_renode

CXX         = arm-none-eabi-g++
AR          = arm-none-eabi-ar
OBJDUMP     = arm-none-eabi-objdump
NM          = arm-none-eabi-nm
TFLM_LIB    = libtflm.a
STARTUP_OBJ = build/src/startup.o

CPU_FLAGS = \
    -mcpu=cortex-m4   \
    -mthumb           \
    -mfpu=fpv4-sp-d16 \
    -mfloat-abi=hard

# NO -DUSE_INT8 or -DUSE_INT6 here
# Each main object gets its own define via explicit rules below
COMMON_FLAGS = \
    $(CPU_FLAGS)        \
    -O2                 \
    -g3                 \
    -Wall               \
    -ffunction-sections \
    -fdata-sections     \
    -fno-exceptions     \
    -fno-rtti           \
    -nostartfiles

CXXFLAGS = $(COMMON_FLAGS) -std=c++17

INCLUDES = \
    -I. \
    -I./tflm \
    -I./include \
    -I./tflm/third_party/flatbuffers/include \
    -I./tflm/third_party/gemmlowp \
    -I./tflm/third_party/gemmlowp/fixedpoint \
    -I./tflm/third_party/gemmlowp/internal \
    -I./tflm/third_party/kissfft \
    -I./tflm/third_party/kissfft/tools \
    -I./tflm/third_party/ruy

# Note: no -Wl,-Map here — each link rule passes its own map file
LDFLAGS = \
    -T ld/eos_s3_renode.ld \
    -Wl,--gc-sections \
    -Wl,--allow-multiple-definition \
    -specs=nosys.specs \
    -specs=nano.specs

# ── Shared objects — no model dependency ─────────────────────────
SHARED_OBJS = \
    eos_s3_uart.o         \
    eos_s3_debug_log.o    \
    eos_s3_system_setup.o \
    eos_s3_micro_log.o

INT8_OBJS    = $(SHARED_OBJS) main_renode_v1_int8.o
INT6SIM_OBJS = $(SHARED_OBJS) main_renode_v1_int6sim.o

.PHONY: all int8 int6sim clean info

all: int8 int6sim

# ── TFLM archive ──────────────────────────────────────────────────
$(TFLM_LIB):
	@echo "[AR] Packing TFLM objects..."
	find build/tflm -name "*.o" | sort | xargs $(AR) rcs $@
	@echo "[AR] Injecting missing sources..."
	$(CXX) $(CXXFLAGS) $(INCLUDES) \
	    -c tflm/tensorflow/compiler/mlir/lite/schema/schema_utils.cc \
	    -o schema_utils.o
	$(AR) rcs $@ schema_utils.o
	$(CXX) $(CXXFLAGS) $(INCLUDES) \
	    -c tflm/tensorflow/compiler/mlir/lite/core/api/error_reporter.cc \
	    -o error_reporter.o
	$(AR) rcs $@ error_reporter.o
	@echo "[AR] Complete: $$($(AR) t $(TFLM_LIB) | wc -l) objects"

# ── Shared object compile rules (no -DUSE_xxx needed) ────────────
eos_s3_uart.o: eos_s3_uart.cc
	@echo "[CXX] $<"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -c $< -o $@

eos_s3_debug_log.o: eos_s3_debug_log.cc
	@echo "[CXX] $<"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -c $< -o $@

eos_s3_system_setup.o: eos_s3_system_setup.cc
	@echo "[CXX] $<"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -c $< -o $@

eos_s3_micro_log.o: eos_s3_micro_log.cc
	@echo "[CXX] $<"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -c $< -o $@

# ── INT8 main object ──────────────────────────────────────────────
# Source: main_renode_v1.cpp
# Define: -DUSE_INT8 → preprocessor selects model_data_v1_int8.h
main_renode_v1_int8.o: main_renode_v1.cpp
	@echo "[CXX] $< -DUSE_INT8"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_INT8 -c $< -o $@

# ── INT6sim main object ───────────────────────────────────────────
# Source: main_renode_v1_int6sim.cpp (EOS_S3_CLOCK_HZ = 81715200)
# Define: -DUSE_INT6 → preprocessor selects model_data_v1_int6.h
main_renode_v1_int6sim.o: main_renode_v1_int6sim.cpp
	@echo "[CXX] $< -DUSE_INT6"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_INT6 -c $< -o $@

# ── INT8 ELF ──────────────────────────────────────────────────────
int8: $(TARGET_INT8).elf

$(TARGET_INT8).elf: $(INT8_OBJS) $(TFLM_LIB)
	@echo "[LD] Linking $(TARGET_INT8).elf..."
	$(CXX) $(COMMON_FLAGS) $(LDFLAGS) \
	    -Wl,-Map=$(TARGET_INT8).map \
	    $(STARTUP_OBJ) \
	    $(INT8_OBJS) \
	    $(TFLM_LIB) \
	    -o $@
	@echo ""
	@echo "=== INT8 Symbol verification ==="
	$(NM) --numeric-sort $@ | \
	    grep -E " DebugLog| InitializeTarget| tensor_arena| Reset_Handler| __stack_top"
	@echo "=== INT8 Vector table ==="
	$(OBJDUMP) -s \
	    --start-address=0x60000000 \
	    --stop-address=0x60000008 $@

# ── INT6sim ELF ───────────────────────────────────────────────────
int6sim: $(TARGET_INT6SIM).elf

$(TARGET_INT6SIM).elf: $(INT6SIM_OBJS) $(TFLM_LIB)
	@echo "[LD] Linking $(TARGET_INT6SIM).elf..."
	$(CXX) $(COMMON_FLAGS) $(LDFLAGS) \
	    -Wl,-Map=$(TARGET_INT6SIM).map \
	    $(STARTUP_OBJ) \
	    $(INT6SIM_OBJS) \
	    $(TFLM_LIB) \
	    -o $@
	@echo ""
	@echo "=== INT6sim Symbol verification ==="
	$(NM) --numeric-sort $@ | \
	    grep -E " DebugLog| InitializeTarget| tensor_arena| Reset_Handler| __stack_top"
	@echo "=== INT6sim Vector table ==="
	$(OBJDUMP) -s \
	    --start-address=0x60000000 \
	    --stop-address=0x60000008 $@

# ── Clean ─────────────────────────────────────────────────────────
clean:
	rm -f $(SHARED_OBJS) \
	      main_renode_v1_int8.o \
	      main_renode_v1_int6sim.o \
	      schema_utils.o \
	      error_reporter.o \
	      $(TARGET_INT8).elf    $(TARGET_INT8).map \
	      $(TARGET_INT6SIM).elf $(TARGET_INT6SIM).map \
	      $(TFLM_LIB)

# ── Verify correct models are embedded ───────────────────────────
info: $(TARGET_INT8).elf $(TARGET_INT6SIM).elf
	@echo "=== INT8 model symbol (must be int8w) ==="
	@$(NM) $(TARGET_INT8).elf | grep "mobilenet_v1_int" || \
	    echo "  ERROR: symbol not found"
	@echo "=== INT6sim model symbol (must be int6w) ==="
	@$(NM) $(TARGET_INT6SIM).elf | grep "mobilenet_v1_int" || \
	    echo "  ERROR: symbol not found"
	@echo "=== INT8 __stack_top ==="
	@$(NM) $(TARGET_INT8).elf | grep __stack_top
	@echo "=== INT6sim __stack_top ==="
	@$(NM) $(TARGET_INT6SIM).elf | grep __stack_top
