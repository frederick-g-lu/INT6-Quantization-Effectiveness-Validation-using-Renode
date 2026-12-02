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
TARGET_INT8_FPGA = mobilenet_v1_int8_fpga_eos_s3_renode
TARGET_INT6_FPGA = mobilenet_v1_int6_fpga_eos_s3_renode

CXX         = arm-none-eabi-g++
AR          = arm-none-eabi-ar
OBJDUMP     = arm-none-eabi-objdump
NM          = arm-none-eabi-nm
BUILD_DIR   = build/firmware
OBJ_DIR     = $(BUILD_DIR)/obj
LIB_DIR     = $(BUILD_DIR)/lib
ELF_DIR     = $(BUILD_DIR)/elf
MAP_DIR     = $(BUILD_DIR)/maps
EXTRACT_DIR = $(BUILD_DIR)/.fpga_tflm_extract
TFLM_LIB    = $(LIB_DIR)/libtflm.a
FPGA_TFLM_LIB = $(LIB_DIR)/libtflm_fpga.a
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
    -Isrc \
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
    $(OBJ_DIR)/eos_s3_uart.o         \
    $(OBJ_DIR)/eos_s3_debug_log.o    \
    $(OBJ_DIR)/eos_s3_system_setup.o \
    $(OBJ_DIR)/eos_s3_micro_log.o

INT8_OBJS    = $(SHARED_OBJS) $(OBJ_DIR)/main_renode_v1_int8.o
INT6SIM_OBJS = $(SHARED_OBJS) $(OBJ_DIR)/main_renode_v1_int6sim.o
INT8_FPGA_OBJS = $(SHARED_OBJS) $(OBJ_DIR)/main_renode_v1_int8_fpga.o
INT6_FPGA_OBJS = $(SHARED_OBJS) $(OBJ_DIR)/main_renode_v1_int6_fpga.o
FPGA_KERNEL_OBJS = \
	$(OBJ_DIR)/conv_fpga.o \
	$(OBJ_DIR)/conv_common_fpga.o \
	$(OBJ_DIR)/depthwise_conv_fpga.o \
	$(OBJ_DIR)/depthwise_conv_common_fpga.o

INT8_ELF = $(ELF_DIR)/$(TARGET_INT8).elf
INT6SIM_ELF = $(ELF_DIR)/$(TARGET_INT6SIM).elf
INT8_FPGA_ELF = $(ELF_DIR)/$(TARGET_INT8_FPGA).elf
INT6_FPGA_ELF = $(ELF_DIR)/$(TARGET_INT6_FPGA).elf

.PHONY: all int8 int6sim int8fpga int6fpga clean info

all: int8 int6sim int8fpga int6fpga

$(OBJ_DIR) $(LIB_DIR) $(ELF_DIR) $(MAP_DIR):
	mkdir -p $@

# ── TFLM archive ──────────────────────────────────────────────────
$(TFLM_LIB): | $(LIB_DIR) $(OBJ_DIR)
	@echo "[AR] Packing TFLM objects..."
	find build/tflm -name "*.o" | sort | xargs $(AR) rcs $@
	@echo "[AR] Injecting missing sources..."
	$(CXX) $(CXXFLAGS) $(INCLUDES) \
	    -c tflm/tensorflow/compiler/mlir/lite/schema/schema_utils.cc \
	    -o $(OBJ_DIR)/schema_utils.o
	$(AR) rcs $@ $(OBJ_DIR)/schema_utils.o
	$(CXX) $(CXXFLAGS) $(INCLUDES) \
	    -c tflm/tensorflow/compiler/mlir/lite/core/api/error_reporter.cc \
	    -o $(OBJ_DIR)/error_reporter.o
	$(AR) rcs $@ $(OBJ_DIR)/error_reporter.o
	@echo "[AR] Complete: $$($(AR) t $(TFLM_LIB) | wc -l) objects"

# ── Shared object compile rules (no -DUSE_xxx needed) ────────────
$(OBJ_DIR)/eos_s3_uart.o: src/eos_s3_uart.cc | $(OBJ_DIR)
	@echo "[CXX] $<"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -c $< -o $@

$(OBJ_DIR)/eos_s3_debug_log.o: src/eos_s3_debug_log.cc | $(OBJ_DIR)
	@echo "[CXX] $<"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -c $< -o $@

$(OBJ_DIR)/eos_s3_system_setup.o: src/eos_s3_system_setup.cc | $(OBJ_DIR)
	@echo "[CXX] $<"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -c $< -o $@

$(OBJ_DIR)/eos_s3_micro_log.o: src/eos_s3_micro_log.cc | $(OBJ_DIR)
	@echo "[CXX] $<"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -c $< -o $@

# ── INT8 main object ──────────────────────────────────────────────
# Source: main_renode_v1.cpp
# Define: -DUSE_INT8 → preprocessor selects model_data_v1_int8.h
$(OBJ_DIR)/main_renode_v1_int8.o: src/main_renode_v1.cpp | $(OBJ_DIR)
	@echo "[CXX] $< -DUSE_INT8"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_INT8 -c $< -o $@

# ── INT6sim main object ───────────────────────────────────────────
# Source: main_renode_v1_int6sim.cpp (EOS_S3_CLOCK_HZ = 81715200)
# Define: -DUSE_INT6 → preprocessor selects model_data_v1_int6.h
$(OBJ_DIR)/main_renode_v1_int6sim.o: src/main_renode_v1_int6sim.cpp | $(OBJ_DIR)
	@echo "[CXX] $< -DUSE_INT6"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_INT6 -c $< -o $@

$(OBJ_DIR)/main_renode_v1_int8_fpga.o: src/main_renode_v1.cpp | $(OBJ_DIR)
	@echo "[CXX] $< -DUSE_INT8 -DUSE_FPGA"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_INT8 -DUSE_FPGA -c $< -o $@

$(OBJ_DIR)/main_renode_v1_int6_fpga.o: src/main_renode_v1_int6sim.cpp | $(OBJ_DIR)
	@echo "[CXX] $< -DUSE_INT6 -DUSE_FPGA"
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_INT6 -DUSE_FPGA -c $< -o $@

$(OBJ_DIR)/conv_fpga.o: tflm/tensorflow/lite/micro/kernels/conv.cc | $(OBJ_DIR)
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_FPGA -c $< -o $@

$(OBJ_DIR)/conv_common_fpga.o: tflm/tensorflow/lite/micro/kernels/conv_common.cc | $(OBJ_DIR)
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_FPGA -c $< -o $@

$(OBJ_DIR)/depthwise_conv_fpga.o: tflm/tensorflow/lite/micro/kernels/depthwise_conv.cc | $(OBJ_DIR)
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_FPGA -c $< -o $@

$(OBJ_DIR)/depthwise_conv_common_fpga.o: tflm/tensorflow/lite/micro/kernels/depthwise_conv_common.cc | $(OBJ_DIR)
	$(CXX) $(CXXFLAGS) $(INCLUDES) -DUSE_FPGA -c $< -o $@

# ── INT8 ELF ──────────────────────────────────────────────────────
int8: $(INT8_ELF)

$(INT8_ELF): $(INT8_OBJS) $(TFLM_LIB) | $(ELF_DIR) $(MAP_DIR)
	@echo "[LD] Linking $@..."
	$(CXX) $(COMMON_FLAGS) $(LDFLAGS) \
	    -Wl,-Map=$(MAP_DIR)/$(TARGET_INT8).map \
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
int6sim: $(INT6SIM_ELF)

$(INT6SIM_ELF): $(INT6SIM_OBJS) $(TFLM_LIB) | $(ELF_DIR) $(MAP_DIR)
	@echo "[LD] Linking $@..."
	$(CXX) $(COMMON_FLAGS) $(LDFLAGS) \
	    -Wl,-Map=$(MAP_DIR)/$(TARGET_INT6SIM).map \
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

$(FPGA_TFLM_LIB): $(TFLM_LIB) $(FPGA_KERNEL_OBJS)
	@echo "[AR] Replacing Conv2D and DepthwiseConv2D with FPGA-enabled objects..."
	rm -rf $(EXTRACT_DIR)
	mkdir -p $(EXTRACT_DIR)
	(cd $(EXTRACT_DIR) && $(AR) x $(abspath $(TFLM_LIB)))
	rm -f $(EXTRACT_DIR)/conv.o \
	      $(EXTRACT_DIR)/conv_common.o \
	      $(EXTRACT_DIR)/depthwise_conv.o \
	      $(EXTRACT_DIR)/depthwise_conv_common.o
	$(AR) rcs $@ $$(find $(EXTRACT_DIR) -name '*.o' -print) $(FPGA_KERNEL_OBJS)

int8fpga: $(INT8_FPGA_ELF)

$(INT8_FPGA_ELF): $(INT8_FPGA_OBJS) $(FPGA_TFLM_LIB) $(TFLM_LIB) | $(ELF_DIR) $(MAP_DIR)
	$(CXX) $(COMMON_FLAGS) $(LDFLAGS) -Wl,-Map=$(MAP_DIR)/$(TARGET_INT8_FPGA).map \
	    $(STARTUP_OBJ) $(INT8_FPGA_OBJS) \
	    -Wl,--start-group $(FPGA_TFLM_LIB) $(TFLM_LIB) -Wl,--end-group -o $@

int6fpga: $(INT6_FPGA_ELF)

$(INT6_FPGA_ELF): $(INT6_FPGA_OBJS) $(FPGA_TFLM_LIB) $(TFLM_LIB) | $(ELF_DIR) $(MAP_DIR)
	$(CXX) $(COMMON_FLAGS) $(LDFLAGS) -Wl,-Map=$(MAP_DIR)/$(TARGET_INT6_FPGA).map \
	    $(STARTUP_OBJ) $(INT6_FPGA_OBJS) \
	    -Wl,--start-group $(FPGA_TFLM_LIB) $(TFLM_LIB) -Wl,--end-group -o $@

# ── Clean ─────────────────────────────────────────────────────────
clean:
	rm -rf $(OBJ_DIR) $(LIB_DIR) $(ELF_DIR) $(MAP_DIR) $(EXTRACT_DIR)

# ── Verify correct models are embedded ───────────────────────────
info: $(INT8_ELF) $(INT6SIM_ELF)
	@echo "=== INT8 model symbol (must be int8w) ==="
	@$(NM) $(INT8_ELF) | grep "mobilenet_v1_int" || \
	    echo "  ERROR: symbol not found"
	@echo "=== INT6sim model symbol (must be int6w) ==="
	@$(NM) $(INT6SIM_ELF) | grep "mobilenet_v1_int" || \
	    echo "  ERROR: symbol not found"
	@echo "=== INT8 __stack_top ==="
	@$(NM) $(INT8_ELF) | grep __stack_top
	@echo "=== INT6sim __stack_top ==="
	@$(NM) $(INT6SIM_ELF) | grep __stack_top
