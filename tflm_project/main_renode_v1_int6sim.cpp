#include <cstdio>
#include <cstring>

#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/micro_log.h"
#include "tensorflow/lite/micro/micro_profiler_interface.h" // UPDATED: Correct header for custom profilers
#include "tensorflow/lite/micro/system_setup.h"
#include "tensorflow/lite/schema/schema_generated.h"

#if defined(USE_INT6)
    #include "model_data_v1_int6.h"
    #define MODEL_ARRAY     mobilenet_v1_int6w_int8a_float32_tflite
    #define MODEL_ARRAY_LEN mobilenet_v1_int6w_int8a_float32_tflite_len
    #define MODEL_LABEL     "V1_INT6W_INT8A"
#elif defined(USE_INT8)
    #include "model_data_v1_int8.h"
    #define MODEL_ARRAY     mobilenet_v1_int8w_int8a_float32_tflite
    #define MODEL_ARRAY_LEN mobilenet_v1_int8w_int8a_float32_tflite_len
    #define MODEL_LABEL     "V1_INT8W_INT8A"
#else
    #error "Define USE_INT6 or USE_INT8 (-DUSE_INT6 or -DUSE_INT8)"
#endif

/* DWT direct register access */
#define DEMCR           (*(volatile uint32_t*)0xE000EDFC)
#define DWT_CTRL        (*(volatile uint32_t*)0xE0001000)
#define DWT_CYCCNT      (*(volatile uint32_t*)0xE0001004)
#define DEMCR_TRCENA    (1u << 24)
#define DWT_CYCCNTENA   (1u <<  0)
#define EOS_S3_CLOCK_HZ 81715200u

constexpr int kTensorArenaSize = 512 * 1024;
alignas(16) static uint8_t tensor_arena[kTensorArenaSize];

using OpResolver = tflite::MicroMutableOpResolver<9>;

static TfLiteStatus RegisterOps(OpResolver& resolver) {
    TF_LITE_ENSURE_STATUS(resolver.AddAdd());              // Added
    TF_LITE_ENSURE_STATUS(resolver.AddConv2D());
    TF_LITE_ENSURE_STATUS(resolver.AddDepthwiseConv2D());
    TF_LITE_ENSURE_STATUS(resolver.AddFullyConnected());    // Added
    TF_LITE_ENSURE_STATUS(resolver.AddMean());
    TF_LITE_ENSURE_STATUS(resolver.AddMul());
    TF_LITE_ENSURE_STATUS(resolver.AddPad());
    TF_LITE_ENSURE_STATUS(resolver.AddReshape());
    TF_LITE_ENSURE_STATUS(resolver.AddTranspose());
    return kTfLiteOk;
}

/*
 * DYNAMIC PROFILER: Inherits from MicroProfilerInterface for modern TFLM compatibility.
 */
class DWTProfiler : public tflite::MicroProfilerInterface {
public:
    uint32_t BeginEvent(const char* tag) override {
        uint32_t handle = current_handle_++;
        // Use modulo to prevent buffer overflows if max handles are exceeded
        uint32_t index = handle % kMaxEvents; 
        tags_[index] = tag;
        starts_[index] = DWT_CYCCNT;
        return handle;
    }
    
    void EndEvent(uint32_t event_handle) override {
        uint32_t end_time = DWT_CYCCNT;
        uint32_t index = event_handle % kMaxEvents;
        uint32_t start_time = starts_[index];
        uint32_t cycles = end_time - start_time;
        uint32_t us = cycles / (EOS_S3_CLOCK_HZ / 1000000u);
        
        MicroPrintf("TIME | Layer [%lu] %s: %lu cycles (%lu us)", 
                    event_handle, tags_[index], cycles, us);
    }
private:
    static constexpr int kMaxEvents = 256; // Increased capacity for safety
    const char* tags_[kMaxEvents];
    uint32_t starts_[kMaxEvents];
    uint32_t current_handle_ = 0;
};

/*
 * STATIC ANALYZER: Calculates precise Math (Adds/Mults) and flags memory stalls.
 */
void AnalyzeModelMathAndMemory(const tflite::Model* model) {
    const auto* subgraph = model->subgraphs()->Get(0);
    const auto* tensors = subgraph->tensors();
    const auto* operators = subgraph->operators();
    const auto* opcodes = model->operator_codes();

    uint64_t total_macs = 0;
    uint64_t total_mem_io = 0;

    MicroPrintf("==================================================");
    MicroPrintf("--- LAYER-BY-LAYER MATH & MEMORY STALL CHECK ---");
    
    for (size_t i = 0; i < operators->size(); ++i) {
        const auto* op = operators->Get(i);
        const auto* opcode = opcodes->Get(op->opcode_index());
        int code = opcode->builtin_code();

        uint32_t layer_macs = 0;
        uint32_t layer_mem_bytes = 0;

        // Tally Memory I/O bytes for Inputs
        if (op->inputs()) {
            for (size_t j = 0; j < op->inputs()->size(); ++j) {
                int t_idx = op->inputs()->Get(j);
                if (t_idx >= 0) {
                    const auto* t = tensors->Get(t_idx);
                    uint32_t elements = 1;
                    if (t->shape()) {
                        for (size_t k = 0; k < t->shape()->size(); ++k) elements *= t->shape()->Get(k);
                    }
                    layer_mem_bytes += elements; 
                }
            }
        }
        
        // Tally Memory I/O bytes for Outputs
        if (op->outputs()) {
            for (size_t j = 0; j < op->outputs()->size(); ++j) {
                int t_idx = op->outputs()->Get(j);
                if (t_idx >= 0) {
                    const auto* t = tensors->Get(t_idx);
                    uint32_t elements = 1;
                    if (t->shape()) {
                        for (size_t k = 0; k < t->shape()->size(); ++k) elements *= t->shape()->Get(k);
                    }
                    layer_mem_bytes += elements;
                }
            }
        }

        // Calculate MACs
        if (code == tflite::BuiltinOperator_CONV_2D || code == tflite::BuiltinOperator_DEPTHWISE_CONV_2D) {
            const auto* output = tensors->Get(op->outputs()->Get(0));
            const auto* filter = tensors->Get(op->inputs()->Get(1));

            if (output->shape() && filter->shape() && output->shape()->size() == 4) {
                uint32_t out_h = output->shape()->Get(1);
                uint32_t out_w = output->shape()->Get(2);
                uint32_t out_c = output->shape()->Get(3);
                uint32_t k_h = filter->shape()->Get(1);
                uint32_t k_w = filter->shape()->Get(2);

                if (code == tflite::BuiltinOperator_CONV_2D) {
                    uint32_t in_c = filter->shape()->Get(3);
                    layer_macs = out_h * out_w * out_c * k_h * k_w * in_c;
                } else {
                    layer_macs = out_h * out_w * out_c * k_h * k_w;
                }
            }
        } else if (code == tflite::BuiltinOperator_FULLY_CONNECTED) {
             const auto* filter = tensors->Get(op->inputs()->Get(1));
             if (filter->shape() && filter->shape()->size() == 2) {
                 layer_macs = filter->shape()->Get(0) * filter->shape()->Get(1);
             }
        }

        total_macs += layer_macs;
        total_mem_io += layer_mem_bytes;

        // Arithmetic Intensity = (MACs * 2 ops) / Memory Bytes
        uint32_t ops = layer_macs * 2;
        uint32_t arith_int_x10 = (layer_mem_bytes > 0) ? (ops * 10 / layer_mem_bytes) : 0;

        bool is_memory_bound = (arith_int_x10 < 10 && layer_mem_bytes > 500);

        MicroPrintf("MATH | L[%2d] Code %2d | MACs: %7u | Mem I/O: %6u B | Ops/Byte: %d.%d %s",
            (int)i, code, layer_macs, layer_mem_bytes,
            arith_int_x10 / 10, arith_int_x10 % 10,
            is_memory_bound ? "<-- WAITING FOR MEMORY (Mem Bound)" : "");
    }

    MicroPrintf("--------------------------------------------------");
    MicroPrintf("Total Network MACs   : %u", (uint32_t)total_macs);
    MicroPrintf("Total Mem I/O bytes  : %u", (uint32_t)total_mem_io);
    MicroPrintf("==================================================");
}

int main(void) {
    tflite::InitializeTarget();

    MicroPrintf("==========================");
    MicroPrintf("EOS S3 MobileNetV1 Profiling");
    MicroPrintf("==========================");

    const tflite::Model* model = tflite::GetModel(MODEL_ARRAY);
    if (model->version() != TFLITE_SCHEMA_VERSION) {
        MicroPrintf("ERROR: Schema mismatch");
        return -1;
    }

    OpResolver resolver;
    if (RegisterOps(resolver) != kTfLiteOk) return -1;

    // Initialize custom hardware profiler
    DWTProfiler profiler;
    
    // Pass the profiler reference safely to the interpreter
    tflite::MicroInterpreter interpreter(
        model, resolver, tensor_arena, kTensorArenaSize, nullptr, &profiler);

    if (interpreter.AllocateTensors() != kTfLiteOk) return -1;

    TfLiteTensor* input = interpreter.input(0);
    memset(input->data.int8, 0, input->bytes);

    // Call corrected function name
    AnalyzeModelMathAndMemory(model);

    // Init DWT Counter for execution
    DEMCR     |= DEMCR_TRCENA;
    DWT_CYCCNT = 0;
    DWT_CTRL  |= DWT_CYCCNTENA;

    MicroPrintf("Starting inference (Layer timing follows)...");
    uint32_t start_cycles = DWT_CYCCNT;

    if (interpreter.Invoke() != kTfLiteOk) return -1;
    
    uint32_t end_cycles = DWT_CYCCNT;
    uint32_t cycle_delta = end_cycles - start_cycles;
    uint32_t time_ms = cycle_delta / (EOS_S3_CLOCK_HZ / 1000u);

    MicroPrintf("==========================");
    MicroPrintf("Total Execution Cycles : %u", cycle_delta);
    MicroPrintf("Total Inference Time   : %u ms", time_ms);
    MicroPrintf("DONE");

    while (1) { __asm volatile("wfi"); }
}
